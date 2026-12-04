from __future__ import annotations

import json
import os
import platform
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data" / "datasets"
GENERATED_DIR = ROOT / "data" / "generated"
DATA_DIR.mkdir(parents=True, exist_ok=True)
GENERATED_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED = {".wav", ".mp3", ".flac", ".m4a", ".ogg"}
MAX_AUDIO_BYTES = 100 * 1024 * 1024
ACE_STEP_URL = os.getenv("ACESTEP_API_URL", "http://127.0.0.1:8001").rstrip("/")
ACE_STEP_KEY = os.getenv("ACESTEP_API_KEY", "")
TASKS: dict[str, dict] = {}

app = FastAPI(title="Qoshiqer Local Engine", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def allow_private_network_preflight(request, call_next):
    response = await call_next(request)
    if request.headers.get("access-control-request-private-network") == "true":
        response.headers["Access-Control-Allow-Private-Network"] = "true"
    return response


class GenerateRequest(BaseModel):
    prompt: str = Field(min_length=3, max_length=2000)
    lyrics: str = Field(min_length=1, max_length=12000)
    vocal_language: str = "uz"
    audio_duration: float = Field(default=60, ge=10, le=180)
    audio_format: str = "mp3"
    model: str | None = None
    inference_steps: int = Field(default=8, ge=1, le=20)
    thinking: bool = False


def device_info() -> tuple[str, bool]:
    try:
        import torch
        mps = bool(hasattr(torch.backends, "mps") and torch.backends.mps.is_available())
    except Exception:
        mps = False
    return ("Apple MPS" if mps else "CPU", mps)


def ace_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {ACE_STEP_KEY}"} if ACE_STEP_KEY else {}


async def ace_get(path: str):
    async with httpx.AsyncClient(timeout=12, headers=ace_headers()) as client:
        response = await client.get(f"{ACE_STEP_URL}{path}")
        response.raise_for_status()
        return response.json()


def unwrap(payload: dict):
    if payload.get("error"):
        raise HTTPException(502, f"ACE-Step: {payload['error']}")
    return payload.get("data", payload)


@app.get("/api/health")
def health():
    device, mps = device_info()
    return {
        "ok": True,
        "service": "qoshiqer-local-engine",
        "platform": f"{platform.system()} {platform.machine()}",
        "device": device,
        "mps_available": mps,
        "training_jobs": 0,
        "local_only": True,
        "music_engine": "ACE-Step 1.5 (separate local service)",
    }


@app.get("/api/datasets")
def list_datasets():
    items = []
    for manifest in sorted(DATA_DIR.glob("*/manifest.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            items.append(json.loads(manifest.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue
    return {"items": items}


@app.post("/api/datasets")
async def create_dataset(
    name: str = Form(...),
    lyrics: str = Form(...),
    audio: UploadFile = File(...),
):
    suffix = Path(audio.filename or "").suffix.lower()
    if suffix not in ALLOWED:
        raise HTTPException(400, "Audio formati WAV, MP3, FLAC, M4A yoki OGG bo‘lishi kerak.")
    if not lyrics.strip():
        raise HTTPException(400, "Lyrics bo‘sh bo‘lishi mumkin emas.")

    content = await audio.read(MAX_AUDIO_BYTES + 1)
    if not content or len(content) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "Audio fayl bo‘sh yoki 100 MB limitdan katta.")

    item_id = uuid.uuid4().hex
    folder = DATA_DIR / item_id
    folder.mkdir(parents=True, exist_ok=False)
    audio_name = f"audio{suffix}"
    (folder / audio_name).write_bytes(content)
    (folder / "lyrics.txt").write_text(lyrics.strip(), encoding="utf-8")

    item = {
        "id": item_id,
        "name": name.strip()[:120] or Path(audio.filename or "audio").stem,
        "audio_filename": audio.filename,
        "audio_path": audio_name,
        "lyrics_path": "lyrics.txt",
        "bytes": len(content),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    (folder / "manifest.json").write_text(json.dumps(item, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"item": item}


@app.get("/api/models")
async def models():
    try:
        health_payload = unwrap(await ace_get("/health"))
        models_payload = unwrap(await ace_get("/v1/models"))
        # ACE-Step versions may return either a list or an object from /v1/models.
        model_items = models_payload if isinstance(models_payload, list) else models_payload.get("models", [])
        return {
            "installed": True,
            "online": health_payload.get("status") == "ok",
            "items": model_items,
            "default_model": health_payload.get("loaded_model") or (
                models_payload.get("default_model") if isinstance(models_payload, dict) else None
            ),
            "models_initialized": bool(health_payload.get("models_initialized")),
            "llm_initialized": bool(health_payload.get("llm_initialized")),
            "engine": health_payload.get("service", "ACE-Step API"),
            "note": "Model weights lazy-load on the first generation request." if not health_payload.get("models_initialized") else None,
        }
    except (httpx.HTTPError, ValueError, HTTPException) as exc:
        return {
            "installed": False,
            "online": False,
            "items": [],
            "default_model": None,
            "models_initialized": False,
            "llm_initialized": False,
            "note": "ACE-Step API 127.0.0.1:8001 manzilida ishga tushmagan.",
            "detail": str(exc),
        }

@app.post("/api/music/generate")
async def generate_music(body: GenerateRequest):
    if not body.lyrics.strip():
        raise HTTPException(400, "Lyrics bo‘sh bo‘lishi mumkin emas.")
    if body.audio_format not in {"mp3", "wav", "flac"}:
        raise HTTPException(400, "Audio format mp3, wav yoki flac bo‘lishi kerak.")

    payload = {
        "prompt": body.prompt,
        "lyrics": body.lyrics,
        "vocal_language": body.vocal_language,
        "audio_duration": body.audio_duration,
        "audio_format": body.audio_format,
        "inference_steps": body.inference_steps,
        "thinking": body.thinking,
        "batch_size": 1,
    }
    if body.model:
        payload["model"] = body.model

    try:
        async with httpx.AsyncClient(timeout=60, headers=ace_headers()) as client:
            response = await client.post(f"{ACE_STEP_URL}/release_task", json=payload)
            response.raise_for_status()
            data = unwrap(response.json())
    except httpx.ConnectError:
        raise HTTPException(503, "ACE-Step ishlamayapti. Avval MacBook'da ACE-Step API serverini ishga tushiring.")
    except httpx.HTTPStatusError as exc:
        raise HTTPException(502, f"ACE-Step xatosi: {exc.response.text[:500]}")
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"ACE-Step bilan aloqa xatosi: {exc}")

    task_id = data.get("task_id")
    if not task_id:
        raise HTTPException(502, "ACE-Step task_id qaytarmadi.")
    TASKS[task_id] = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "audio_path": None,
        "format": body.audio_format,
    }
    return {"task_id": task_id, "status": data.get("status", "queued"), "queue_position": data.get("queue_position")}


@app.get("/api/music/tasks/{task_id}")
async def music_task_status(task_id: str):
    task = TASKS.get(task_id)
    if not task:
        raise HTTPException(404, "Task topilmadi yoki local engine qayta ishga tushgan.")
    if task.get("audio_path"):
        return {"task_id": task_id, "status": "succeeded", "audio_url": f"/api/music/audio/{Path(task['audio_path']).name}"}

    try:
        async with httpx.AsyncClient(timeout=20, headers=ace_headers()) as client:
            response = await client.post(f"{ACE_STEP_URL}/query_result", json={"task_id_list": [task_id]})
            response.raise_for_status()
            payload = unwrap(response.json())
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"Task holatini tekshirib bo‘lmadi: {exc}")

    rows = payload if isinstance(payload, list) else payload.get("items", [])
    if not rows:
        return {"task_id": task_id, "status": "running"}
    row = rows[0]
    status = row.get("status", 0)
    if status == 0:
        return {"task_id": task_id, "status": "running"}
    if status == 2:
        return {"task_id": task_id, "status": "failed", "error": row.get("error") or row.get("result") or "ACE-Step generation failed."}

    raw_result = row.get("result", "[]")
    try:
        results = json.loads(raw_result) if isinstance(raw_result, str) else raw_result
    except json.JSONDecodeError:
        results = []
    if not results or not results[0].get("file"):
        raise HTTPException(502, "ACE-Step muvaffaqiyatli task uchun audio fayl qaytarmadi.")

    file_url = results[0]["file"]
    parsed = urlsplit(file_url)
    if parsed.path != "/v1/audio" or not parsed.query:
        raise HTTPException(502, "ACE-Step audio manzili kutilgan formatda emas.")
    try:
        async with httpx.AsyncClient(timeout=180, headers=ace_headers()) as client:
            audio_response = await client.get(f"{ACE_STEP_URL}{file_url}")
            audio_response.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"Audio faylni yuklab bo‘lmadi: {exc}")

    suffix = task.get("format", "mp3")
    filename = f"{uuid.uuid4().hex}.{suffix}"
    output_path = GENERATED_DIR / filename
    output_path.write_bytes(audio_response.content)
    task["audio_path"] = str(output_path)
    return {
        "task_id": task_id,
        "status": "succeeded",
        "audio_url": f"/api/music/audio/{filename}",
        "filename": filename,
        "bytes": len(audio_response.content),
    }


@app.get("/api/music/audio/{filename}")
def get_generated_audio(filename: str):
    if Path(filename).name != filename:
        raise HTTPException(400, "Noto‘g‘ri fayl nomi.")
    path = GENERATED_DIR / filename
    if not path.is_file():
        raise HTTPException(404, "Audio fayl topilmadi.")
    media = {"mp3": "audio/mpeg", "wav": "audio/wav", "flac": "audio/flac"}.get(path.suffix.lstrip("."), "application/octet-stream")
    return FileResponse(path, media_type=media, filename=filename)


@app.get("/api/training/status")
def training_status():
    return {
        "available": False,
        "jobs": [],
        "reason": "ACE-Step inference ulanishi alohida. LoRA training uchun rasmiy trainer, dataset converter va M1 xotira testi keyingi bosqichda ulanadi.",
    }
