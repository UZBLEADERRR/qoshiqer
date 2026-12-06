import io
import os
import threading

import numpy as np
import soundfile as sf
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field
from gapiring import Gapiring

os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")

MODEL_SIZE = os.getenv("TTS_SIZE", "large").lower()
if MODEL_SIZE not in {"large", "edge"}:
    MODEL_SIZE = "large"

app = FastAPI(
    title="Qoshiqer Voice API",
    description="Public Uzbek text-to-speech API powered by Gapiring v2.",
    version="1.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

_engine = None
_engine_lock = threading.Lock()


class SpeechRequest(BaseModel):
    input: str = Field(..., min_length=1, max_length=12000)
    voice: str = Field(default="f1", description="f1 (female) or m1 (male)")
    role: str = Field(default="assistant")
    manner: str = Field(default="warm")
    pace: str = Field(default="normal")


def get_engine():
    global _engine
    if _engine is None:
        with _engine_lock:
            if _engine is None:
                # Gapiring downloads the public model on first initialization
                # and caches it in the container's Hugging Face cache.
                _engine = Gapiring(MODEL_SIZE)
    return _engine


@app.get("/")
def root():
    return {
        "name": "Qoshiqer Voice API",
        "status": "online",
        "docs": "/docs",
        "speech_endpoint": "POST /v1/audio/speech",
    }


@app.get("/health")
@app.get("/v1/health")
def health():
    return {
        "ok": True,
        "service": "qoshiqer-voice-api",
        "model": f"gapiring-{MODEL_SIZE}-v2",
        "loaded": _engine is not None,
    }


@app.get("/v1/models")
def models():
    return {
        "data": [
            {
                "id": f"gapiring-{MODEL_SIZE}-v2",
                "object": "model",
                "type": "text-to-speech",
                "language": "uz",
                "voices": ["f1", "m1"],
                "output_format": ["wav"],
                "sample_rate": 24000,
                "license": "CC-BY-4.0",
            }
        ]
    }


@app.post("/v1/audio/speech")
@app.post("/tts")
def create_speech(payload: SpeechRequest):
    text = payload.input.strip()
    if not text:
        raise HTTPException(status_code=400, detail="input cannot be empty")
    if payload.voice not in {"f1", "m1"}:
        raise HTTPException(status_code=400, detail="voice must be f1 or m1")
    if payload.pace not in {"normal", "slow", "fast"}:
        raise HTTPException(status_code=400, detail="pace must be normal, slow or fast")

    try:
        engine = get_engine()
        options = {
            "voice": payload.voice,
            "role": payload.role,
            "manner": payload.manner,
        }
        if payload.pace != "normal":
            options["pace"] = payload.pace

        chunks = [
            np.asarray(chunk, dtype=np.float32).reshape(-1)
            for chunk in engine.stream(text, **options)
        ]
        if not chunks:
            raise RuntimeError("Gapiring returned no audio")

        audio = np.concatenate(chunks)
        output = io.BytesIO()
        sf.write(output, audio, 24000, format="WAV", subtype="PCM_16")
        return Response(
            content=output.getvalue(),
            media_type="audio/wav",
            headers={
                "Content-Disposition": 'inline; filename="qoshiqer.wav"',
                "Cache-Control": "no-store",
                "X-Audio-Sample-Rate": "24000",
                "X-Audio-Format": "wav",
            },
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Speech generation failed: {str(exc)[:250]}",
        ) from exc
