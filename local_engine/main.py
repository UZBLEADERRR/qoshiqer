from __future__ import annotations

import json
import platform
import uuid
from datetime import datetime, timezone
from pathlib import Path

import torch
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data" / "datasets"
DATA_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED = {".wav", ".mp3", ".flac", ".m4a", ".ogg"}
MAX_AUDIO_BYTES = 100 * 1024 * 1024

app = FastAPI(title="Qoshiqer Local Engine", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def device_info() -> tuple[str, bool]:
    mps = bool(hasattr(torch.backends, "mps") and torch.backends.mps.is_available())
    return ("Apple MPS" if mps else "CPU", mps)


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
def models():
    return {
        "items": [
            {
                "id": "ace-step",
                "name": "ACE-Step",
                "status": "not_installed",
                "note": "Base model va M1 mosligi alohida o‘rnatish/test bosqichida tekshiriladi.",
            }
        ]
    }


@app.get("/api/training/status")
def training_status():
    return {
        "available": False,
        "jobs": [],
        "reason": "Training backend hali ulanmagan. Avval ACE-Step va MPS bilan inference/training mosligini tekshirish kerak.",
    }
