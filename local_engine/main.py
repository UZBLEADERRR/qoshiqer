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
YOUTUBE_DIR = ROOT / "data" / "youtube_queue"
DATA_DIR.mkdir(parents=True, exist_ok=True)
GENERATED_DIR.mkdir(parents=True, exist_ok=True)
YOUTUBE_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED = {".wav", ".mp3", ".flac", ".m4a", ".ogg"}
SUBTITLE_ALLOWED = {".srt", ".vtt", ".txt"}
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

def youtube_video_id(url: str) -> str | None:
    from urllib.parse import parse_qs, urlparse
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").lower()
    if host in {"youtu.be"}:
        candidate = parsed.path.strip("/").split("/")[0]
    elif host == "youtube.com" or host.endswith(".youtube.com") or host == "www.youtube-nocookie.com":
        if parsed.path == "/watch":
            candidate = parse_qs(parsed.query).get("v", [""])[0]
        else:
            parts = [part for part in parsed.path.split("/") if part]
            candidate = parts[1] if len(parts) > 1 and parts[0] in {"shorts", "embed", "live"} else ""
    else:
        return None
    return candidate if len(candidate) == 11 and candidate.replace("-", "").replace("_", "").isalnum() else None


def read_subtitle_text(content: str, suffix: str) -> str:
    import re
    text = content.replace("\r\n", "\n").replace("\r", "\n")
    if suffix == ".vtt":
        text = re.sub(r"^WEBVTT.*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*\d+\s*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*(?:\d{2}:)?\d{2}:\d{2}[,.]\d{3}\s+-->.*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\{\\an\d+\}", "", text)
    lines = [line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith(("NOTE", "STYLE", "Kind:", "Language:"))]
    return "\n".join(lines).strip()


@app.get("/api/youtube/queue")
def youtube_queue():
    items = []
    for manifest in sorted(YOUTUBE_DIR.glob("*/manifest.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            items.append(json.loads(manifest.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue
    return {"items": items}


@app.post("/api/youtube/queue")
async def create_youtube_queue(payload: dict):
    urls = payload.get("urls", [])
    if not isinstance(urls, list) or not urls:
        raise HTTPException(400, "YouTube linklar ro‘yxati bo‘sh.")
    if len(urls) > 500:
        raise HTTPException(400, "Bir batch uchun eng ko‘pi 500 ta link yuboring.")
    if payload.get("rights_confirmed") is not True:
        raise HTTPException(400, "Faqat o‘zingizga tegishli yoki yuklash va model treningida ishlatishga ruxsatingiz bor kontentni qo‘shing.")
    items, seen = [], set()
    for raw in urls:
        if not isinstance(raw, str):
            continue
        video_id = youtube_video_id(raw)
        if not video_id or video_id in seen:
            continue
        seen.add(video_id)
        folder = YOUTUBE_DIR / video_id
        folder.mkdir(parents=True, exist_ok=True)
        manifest_path = folder / "manifest.json"
        if manifest_path.exists():
            item = json.loads(manifest_path.read_text(encoding="utf-8"))
        else:
            item = {
                "video_id": video_id,
                "url": f"https://www.youtube.com/watch?v={video_id}",
                "status": "awaiting_authorized_audio_and_subtitles",
                "audio_attached": False,
                "lyrics_attached": False,
                "dataset_id": None,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            manifest_path.write_text(json.dumps(item, ensure_ascii=False, indent=2), encoding="utf-8")
        items.append(item)
    if not items:
        raise HTTPException(400, "Yaroqli YouTube link topilmadi. YouTube video URL kiriting.")
    return {"items": items, "count": len(items), "note": "Linklar navbatga qo‘shildi. YouTube’dan audio/subtitle avtomatik ko‘chirilmadi; o‘zingizga tegishli yoki foydalanishga ruxsatli audio va subtitle fayllarini biriktiring."}


@app.post("/api/youtube/items/{video_id}/assets")
async def attach_youtube_assets(
    video_id: str,
    audio: UploadFile = File(...),
    subtitle: UploadFile = File(...),
):
    folder = YOUTUBE_DIR / video_id
    manifest_path = folder / "manifest.json"
    if not manifest_path.is_file():
        raise HTTPException(404, "Bu video navbatda topilmadi.")
    audio_suffix = Path(audio.filename or "").suffix.lower()
    subtitle_suffix = Path(subtitle.filename or "").suffix.lower()
    if audio_suffix not in ALLOWED:
        raise HTTPException(400, "Audio WAV, MP3, FLAC, M4A yoki OGG bo‘lishi kerak.")
    if subtitle_suffix not in SUBTITLE_ALLOWED:
        raise HTTPException(400, "Subtitle SRT, VTT yoki TXT bo‘lishi kerak.")
    audio_bytes = await audio.read(MAX_AUDIO_BYTES + 1)
    subtitle_bytes = await subtitle.read(2 * 1024 * 1024 + 1)
    if not audio_bytes or len(audio_bytes) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "Audio bo‘sh yoki 100 MB limitdan katta.")
    if not subtitle_bytes or len(subtitle_bytes) > 2 * 1024 * 1024:
        raise HTTPException(413, "Subtitle bo‘sh yoki 2 MB limitdan katta.")
    try:
        subtitle_text = read_subtitle_text(subtitle_bytes.decode("utf-8-sig"), subtitle_suffix)
    except UnicodeDecodeError:
        raise HTTPException(400, "Subtitle UTF-8 formatida bo‘lishi kerak.")
    if len(subtitle_text) < 10:
        raise HTTPException(400, "Subtitle ichidan yetarli lyrics matni topilmadi.")
    item = json.loads(manifest_path.read_text(encoding="utf-8"))
    audio_name = f"audio{audio_suffix}"
    (folder / audio_name).write_bytes(audio_bytes)
    (folder / "lyrics.txt").write_text(subtitle_text, encoding="utf-8")
    item.update({
        "status": "dataset_ready",
        "audio_attached": True,
        "lyrics_attached": True,
        "audio_filename": audio.filename,
        "subtitle_filename": subtitle.filename,
        "audio_bytes": len(audio_bytes),
        "lyrics_characters": len(subtitle_text),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    })
    dataset_id = video_id
    dataset_folder = DATA_DIR / dataset_id
    dataset_folder.mkdir(parents=True, exist_ok=True)
    (dataset_folder / audio_name).write_bytes(audio_bytes)
    (dataset_folder / "lyrics.txt").write_text(subtitle_text, encoding="utf-8")
    dataset = {
        "id": dataset_id,
        "name": f"YouTube {video_id}",
        "source_url": item["url"],
        "audio_filename": audio.filename,
        "audio_path": audio_name,
        "lyrics_path": "lyrics.txt",
        "bytes": len(audio_bytes),
        "created_at": item["created_at"],
        "import_method": "authorized_youtube_assets",
    }
    (dataset_folder / "manifest.json").write_text(json.dumps(dataset, ensure_ascii=False, indent=2), encoding="utf-8")
    item["dataset_id"] = dataset_id
    manifest_path.write_text(json.dumps(item, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"item": item, "dataset": dataset, "lyrics_preview": subtitle_text[:500]}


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


TRAINING_OUTPUT_DIR = ROOT / "data" / "models"
TRAINING_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
ACTIVE_TRAINING: dict[str, dict] = {}


class TrainingRequest(BaseModel):
    tensor_dir: str = Field(min_length=1, max_length=2000)
    adapter_name: str = Field(default="qoshiqer-style", min_length=1, max_length=80, pattern=r"^[a-zA-Z0-9_-]+$")
    epochs: int = Field(default=100, ge=1, le=2000)
    rank: int = Field(default=64, ge=1, le=256)
    alpha: int = Field(default=128, ge=1, le=512)
    learning_rate: float = Field(default=0.0001, gt=0, le=0.01)
    batch_size: int = Field(default=1, ge=1, le=8)
    gradient_accumulation: int = Field(default=4, ge=1, le=32)
    save_every_n_epochs: int = Field(default=5, ge=1, le=100)


def safe_training_path(raw: str) -> Path:
    path = Path(raw).expanduser().resolve()
    # ACE-Step and this engine must share the same local filesystem.
    if not path.is_dir():
        raise HTTPException(400, "Tensor papkasi ACE-Step ishlayotgan MacBook'da mavjud bo‘lishi kerak.")
    if not any(path.glob("*.pt")):
        raise HTTPException(400, "Tensor papkasida .pt fayllar topilmadi. Raw audio papkasi trening uchun yetarli emas.")
    return path


@app.post("/api/training/start")
async def start_training(body: TrainingRequest):
    if ACTIVE_TRAINING.get("running"):
        raise HTTPException(409, "Boshqa training jarayoni allaqachon ishlayapti.")
    tensor_dir = safe_training_path(body.tensor_dir)
    output_dir = (TRAINING_OUTPUT_DIR / body.adapter_name).resolve()
    if TRAINING_OUTPUT_DIR.resolve() not in output_dir.parents:
        raise HTTPException(400, "Noto‘g‘ri model nomi.")
    output_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "tensor_dir": str(tensor_dir),
        "lora_output_dir": str(output_dir),
        "lora_rank": body.rank,
        "lora_alpha": body.alpha,
        "learning_rate": body.learning_rate,
        "train_epochs": body.epochs,
        "train_batch_size": body.batch_size,
        "gradient_accumulation": body.gradient_accumulation,
        "save_every_n_epochs": body.save_every_n_epochs,
        "gradient_checkpointing": True,
        "training_seed": 42,
    }
    try:
        async with httpx.AsyncClient(timeout=60, headers=ace_headers()) as client:
            response = await client.post(f"{ACE_STEP_URL}/v1/training/start", json=payload)
            response.raise_for_status()
            data = unwrap(response.json())
    except httpx.HTTPStatusError as exc:
        raise HTTPException(502, f"ACE-Step training API: {exc.response.text[:700]}")
    except httpx.HTTPError as exc:
        raise HTTPException(503, f"ACE-Step training API bilan aloqa yo‘q: {exc}")
    ACTIVE_TRAINING.update({
        "running": True,
        "adapter_name": body.adapter_name,
        "tensor_dir": str(tensor_dir),
        "output_dir": str(output_dir),
        "started_at": datetime.now(timezone.utc).isoformat(),
        "request": body.model_dump(),
        "start_response": data,
    })
    return {"started": True, "adapter_name": body.adapter_name, "output_dir": str(output_dir), "engine": data}


@app.get("/api/training/status")
async def training_status():
    try:
        payload = unwrap(await ace_get("/v1/training/status"))
        if isinstance(payload, dict) and payload.get("is_training") is False:
            ACTIVE_TRAINING["running"] = False
            ACTIVE_TRAINING["last_status"] = payload
        return {"available": True, "engine": payload, "local": ACTIVE_TRAINING}
    except (httpx.HTTPError, ValueError, HTTPException) as exc:
        return {"available": False, "engine": None, "local": ACTIVE_TRAINING, "reason": str(exc)}


@app.post("/api/training/stop")
async def stop_training():
    try:
        async with httpx.AsyncClient(timeout=30, headers=ace_headers()) as client:
            response = await client.post(f"{ACE_STEP_URL}/v1/training/stop")
            response.raise_for_status()
            data = unwrap(response.json())
        ACTIVE_TRAINING["running"] = False
        return {"stopped": True, "engine": data}
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"Trainingni to‘xtatib bo‘lmadi: {exc}")


@app.get("/api/training/models")
def list_trained_models():
    models = []
    for folder in sorted(TRAINING_OUTPUT_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if folder.is_dir():
            files = [p.name for p in folder.rglob("*") if p.is_file()]
            if files:
                models.append({"name": folder.name, "path": str(folder), "files": files})
    return {"items": models}


@app.get("/api/training/export/{adapter_name}")
def export_trained_model(adapter_name: str):
    import zipfile
    if not adapter_name or not all(c.isalnum() or c in "_-" for c in adapter_name):
        raise HTTPException(400, "Noto‘g‘ri adapter nomi.")
    folder = (TRAINING_OUTPUT_DIR / adapter_name).resolve()
    if TRAINING_OUTPUT_DIR.resolve() not in folder.parents or not folder.is_dir():
        raise HTTPException(404, "Model topilmadi.")
    weights = list(folder.rglob("*.safetensors"))
    if not weights:
        raise HTTPException(409, "Model adapter .safetensors fayli hali yaratilmagan.")
    archive = GENERATED_DIR / f"{adapter_name}-adapter.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in folder.rglob("*"):
            if path.is_file():
                zf.write(path, path.relative_to(folder))
        manifest = {
            "name": adapter_name,
            "adapter_type": "LoRA",
            "base_model": "ACE-Step 1.5",
            "requires_matching_base_model": True,
            "exported_at": datetime.now(timezone.utc).isoformat(),
        }
        zf.writestr("qoshiqer_model_manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
    return FileResponse(archive, media_type="application/zip", filename=archive.name)
