import hashlib
import hmac
import os
import secrets
from typing import Optional

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import FileResponse
from itsdangerous import BadSignature, URLSafeTimedSerializer
from pydantic import BaseModel, Field

router = APIRouter()
_pool: Optional[asyncpg.Pool] = None


async def init_platform():
    global _pool
    dsn = os.getenv("DATABASE_URL")
    if not dsn:
        return
    if dsn.startswith("postgres://"):
        dsn = dsn.replace("postgres://", "postgresql://", 1)
    _pool = await asyncpg.create_pool(dsn, min_size=1, max_size=5, command_timeout=15)
    async with _pool.acquire() as conn:
        await conn.execute("""
        CREATE TABLE IF NOT EXISTS qoshiqer_api_keys (
          id BIGSERIAL PRIMARY KEY, name VARCHAR(100) NOT NULL, prefix VARCHAR(32) NOT NULL,
          key_hash CHAR(64) UNIQUE NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
          last_used_at TIMESTAMPTZ, revoked_at TIMESTAMPTZ,
          daily_request_limit INTEGER, daily_character_limit BIGINT
        );
        CREATE TABLE IF NOT EXISTS qoshiqer_usage_logs (
          id BIGSERIAL PRIMARY KEY, api_key_id BIGINT REFERENCES qoshiqer_api_keys(id) ON DELETE SET NULL,
          status INTEGER NOT NULL, input_characters INTEGER NOT NULL DEFAULT 0,
          audio_seconds DOUBLE PRECISION NOT NULL DEFAULT 0, processing_ms INTEGER NOT NULL DEFAULT 0,
          voice VARCHAR(8), model VARCHAR(80), error TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        CREATE INDEX IF NOT EXISTS qoshiqer_usage_created_idx ON qoshiqer_usage_logs(created_at DESC);
        CREATE INDEX IF NOT EXISTS qoshiqer_usage_key_idx ON qoshiqer_usage_logs(api_key_id, created_at DESC);
        """)


async def close_platform():
    global _pool
    if _pool:
        await _pool.close()
        _pool = None


def pool():
    if _pool is None:
        raise HTTPException(503, "Dashboard database is not configured. Set DATABASE_URL to Railway PostgreSQL.")
    return _pool


def serializer():
    secret = os.getenv("QOSHIQER_SESSION_SECRET", "")
    if len(secret) < 32:
        raise HTTPException(503, "Set QOSHIQER_SESSION_SECRET to a random value of at least 32 characters.")
    return URLSafeTimedSerializer(secret, salt="qoshiqer-admin-session")


def require_admin(request: Request):
    token = request.cookies.get("qoshiqer_admin")
    if not token:
        raise HTTPException(401, "Admin login required.")
    try:
        serializer().loads(token, max_age=43200)
    except BadSignature:
        raise HTTPException(401, "Admin session expired. Sign in again.")
    return True


class LoginBody(BaseModel):
    password: str = Field(min_length=1, max_length=256)


class CreateKeyBody(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    daily_request_limit: Optional[int] = Field(default=None, ge=1, le=1000000)
    daily_character_limit: Optional[int] = Field(default=None, ge=1, le=100000000)


def key_hash(raw: str):
    return hashlib.sha256(raw.encode()).hexdigest()


async def authorize_api_key(request: Request):
    enforced = os.getenv("API_KEYS_ENFORCED", "false").lower() == "true"
    header = request.headers.get("authorization", "")
    raw = header[7:].strip() if header.lower().startswith("bearer ") else ""
    if not raw:
        if enforced:
            raise HTTPException(401, "Missing Bearer API key.")
        return None
    row = await pool().fetchrow(
        "SELECT id,daily_request_limit,daily_character_limit FROM qoshiqer_api_keys WHERE key_hash=$1 AND revoked_at IS NULL",
        key_hash(raw),
    )
    if not row:
        raise HTTPException(401, "Invalid or revoked API key.")
    usage = await pool().fetchrow("""
      SELECT COUNT(*)::int AS requests, COALESCE(SUM(input_characters),0)::bigint AS characters
      FROM qoshiqer_usage_logs WHERE api_key_id=$1 AND created_at >= date_trunc('day', NOW())
    """, row["id"])
    if row["daily_request_limit"] and usage["requests"] >= row["daily_request_limit"]:
        raise HTTPException(429, "Daily request limit reached.")
    return {"id": row["id"], "daily_character_limit": row["daily_character_limit"], "used_characters": usage["characters"]}


async def record_usage(key_id, status, chars, audio_seconds, processing_ms, voice, model, error=None):
    if _pool is None:
        return
    try:
        await _pool.execute("""
          INSERT INTO qoshiqer_usage_logs(api_key_id,status,input_characters,audio_seconds,processing_ms,voice,model,error)
          VALUES($1,$2,$3,$4,$5,$6,$7,$8)
        """, key_id, int(status), int(chars), float(audio_seconds), int(processing_ms), voice, model,
             str(error)[:500] if error else None)
        if key_id:
            await _pool.execute("UPDATE qoshiqer_api_keys SET last_used_at=NOW() WHERE id=$1", key_id)
    except Exception:
        # Usage analytics must not interrupt audio generation.
        pass


@router.get("/dashboard")
async def dashboard_page():
    return FileResponse(os.path.join(os.path.dirname(__file__), "dashboard.html"))


@router.post("/dashboard/api/login")
async def login(payload: LoginBody, response: Response):
    expected = os.getenv("QOSHIQER_ADMIN_PASSWORD")
    if not expected:
        raise HTTPException(503, "Set QOSHIQER_ADMIN_PASSWORD in Railway variables.")
    if not hmac.compare_digest(payload.password, expected):
        raise HTTPException(401, "Incorrect password.")
    token = serializer().dumps({"admin": True})
    response.set_cookie("qoshiqer_admin", token, httponly=True, secure=True, samesite="strict", max_age=43200, path="/")
    return {"ok": True}


@router.post("/dashboard/api/logout")
async def logout(response: Response):
    response.delete_cookie("qoshiqer_admin", path="/")
    return {"ok": True}


@router.get("/dashboard/api/session")
async def session(_=Depends(require_admin)):
    return {"authenticated": True}


@router.get("/dashboard/api/overview")
async def overview(_=Depends(require_admin)):
    p = pool()
    total = await p.fetchrow("""
      SELECT COUNT(*)::bigint requests, COUNT(*) FILTER(WHERE status>=400)::bigint errors,
      COALESCE(SUM(input_characters),0)::bigint characters,
      COALESCE(SUM(audio_seconds),0)::double precision audio_seconds,
      COALESCE(AVG(processing_ms),0)::double precision avg_processing_ms FROM qoshiqer_usage_logs
    """)
    today = await p.fetchrow("""
      SELECT COUNT(*)::bigint requests,COALESCE(SUM(input_characters),0)::bigint characters,
      COALESCE(SUM(audio_seconds),0)::double precision audio_seconds
      FROM qoshiqer_usage_logs WHERE created_at>=date_trunc('day',NOW())
    """)
    return {"total": dict(total), "today": dict(today)}


@router.get("/dashboard/api/keys")
async def list_keys(_=Depends(require_admin)):
    rows = await pool().fetch("""
      SELECT k.id,k.name,k.prefix,k.created_at,k.last_used_at,k.revoked_at,
      k.daily_request_limit,k.daily_character_limit,COUNT(u.id)::bigint total_requests,
      COALESCE(SUM(u.input_characters),0)::bigint total_characters,
      COALESCE(SUM(u.audio_seconds),0)::double precision audio_seconds
      FROM qoshiqer_api_keys k LEFT JOIN qoshiqer_usage_logs u ON u.api_key_id=k.id
      GROUP BY k.id ORDER BY k.created_at DESC
    """)
    return {"data": [dict(r) for r in rows]}


@router.post("/dashboard/api/keys")
async def create_key(payload: CreateKeyBody, _=Depends(require_admin)):
    raw = "qsk_live_" + secrets.token_urlsafe(32)
    row = await pool().fetchrow("""
      INSERT INTO qoshiqer_api_keys(name,prefix,key_hash,daily_request_limit,daily_character_limit)
      VALUES($1,$2,$3,$4,$5) RETURNING id,name,prefix,created_at,daily_request_limit,daily_character_limit
    """, payload.name.strip(), raw[:16], key_hash(raw), payload.daily_request_limit, payload.daily_character_limit)
    return {"key": raw, "data": dict(row), "warning": "Copy this key now. It will not be shown again."}


@router.delete("/dashboard/api/keys/{key_id}")
async def revoke_key(key_id: int, _=Depends(require_admin)):
    result = await pool().execute(
        "UPDATE qoshiqer_api_keys SET revoked_at=NOW() WHERE id=$1 AND revoked_at IS NULL", key_id)
    if result.endswith("0"):
        raise HTTPException(404, "Active API key not found.")
    return {"ok": True}


@router.get("/dashboard/api/logs")
async def logs(limit: int = 100, _=Depends(require_admin)):
    rows = await pool().fetch("""
      SELECT u.id,k.name key_name,u.status,u.input_characters,u.audio_seconds,u.processing_ms,
      u.voice,u.model,u.error,u.created_at FROM qoshiqer_usage_logs u
      LEFT JOIN qoshiqer_api_keys k ON k.id=u.api_key_id ORDER BY u.created_at DESC LIMIT $1
    """, max(1, min(limit, 500)))
    return {"data": [dict(r) for r in rows]}
