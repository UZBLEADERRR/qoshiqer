import io
import os
import threading
import time

import numpy as np
import soundfile as sf
from fastapi import FastAPI, HTTPException, Request, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

from qoshiqer_platform import router as platform_router, init_platform, close_platform, authorize_api_key, record_usage
from stt import get_stt_engine

os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")

MODEL_SIZE = os.getenv("TTS_SIZE", "edge").lower()
if MODEL_SIZE not in {"large", "edge"}:
    MODEL_SIZE = "edge"

app = FastAPI(
    title="Qoshiqer Voice API",
    description="Uzbek TTS powered by Gapiring v2 and Uzbek STT powered by Ovoz STT v1 220M ONNX.",
    version="1.1.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(platform_router)

_engine = None
_engine_lock = threading.Lock()
_goldfinch_engine = None
_goldfinch_lock = threading.Lock()

# Gradium Phonon 31M (English, Apache-2.0). The runtime is the `ptts` Rust wheel (no PyTorch).
# Weights (~64 MB q8) and voice embeddings are fetched from Hugging Face on first use and cached in HF_HOME.
PHONON_MODEL = os.getenv("PHONON_MODEL", "hf://gradium/phonon-31m-en@0a1604157a6c659480e779361a61f809451d0d49")
PHONON_QUANT = os.getenv("PHONON_QUANT", "q8")
_phonon_engine = None
_phonon_lock = threading.Lock()      # load + synth: one request at a time (conditions are per engine)
_phonon_conditions = None
_phonon_voices = None                # catalog cache (English voices only)
_phonon_voices_at = 0.0
_phonon_error = None


@app.on_event("startup")
async def startup():
    await init_platform()
    if os.getenv("PHONON_WARMUP", "1") != "0":
        # Load Phonon in the background so the first English request does not wait for the download.
        threading.Thread(target=_warm_phonon, daemon=True).start()


@app.on_event("shutdown")
async def shutdown():
    await close_platform()


class SpeechRequest(BaseModel):
    input: str = Field(..., min_length=1, max_length=12000)
    voice: str = Field(default="f1", description="f1 (female) or m1 (male)")
    role: str = Field(default="assistant")
    manner: str = Field(default="warm")
    pace: str = Field(default="normal")
    model: str = Field(default="gapiring", description="gapiring (Uzbek), goldfinch or phonon (English TTS)")
    duration_delta: float | None = Field(default=None, ge=-0.5, le=0.5, description="Phonon only: speaking rate, positive = slower")


def get_stt_engine_loaded():
    from stt import is_stt_loaded
    return is_stt_loaded()


def get_engine():
    global _engine
    if _engine is None:
        with _engine_lock:
            if _engine is None:
                _engine = __import__("gapiring").Gapiring(MODEL_SIZE)
    return _engine


def get_goldfinch_engine():
    """Load the lightweight English conversational TTS engine on first use."""
    global _goldfinch_engine
    if _goldfinch_engine is None:
        with _goldfinch_lock:
            if _goldfinch_engine is None:
                from flockspeech import Goldfinch
                _goldfinch_engine = Goldfinch()
    return _goldfinch_engine


def get_phonon_engine():
    """Load Gradium Phonon 31M on first use."""
    global _phonon_engine, _phonon_error
    if _phonon_engine is None:
        with _phonon_lock:
            if _phonon_engine is None:
                import ptts
                try:
                    _phonon_engine = ptts.TTS(PHONON_MODEL, quant=PHONON_QUANT, lang="en")
                    _phonon_error = None
                except Exception as exc:
                    _phonon_error = str(exc)[:300]
                    raise
    return _phonon_engine


def phonon_voices():
    """English voices of the Phonon catalog: name, voice_id, language, description (cached for 6 hours)."""
    global _phonon_voices, _phonon_voices_at
    if _phonon_voices is not None and time.time() - _phonon_voices_at < 6 * 3600:
        return _phonon_voices
    try:
        import ptts
        rows = ptts.catalog_voices()
        eng = [
            {k: (v if v is None else str(v)) for k, v in dict(r).items()}
            for r in rows
            if str(dict(r).get("language") or "en").lower().startswith("en")
        ]
        _phonon_voices = eng or [{"name": "default", "voice_id": None, "language": "en", "description": None}]
        _phonon_voices_at = time.time()
    except Exception:
        if _phonon_voices is None:
            return [{"name": "default", "voice_id": None, "language": "en", "description": None}]
    return _phonon_voices


def _warm_phonon():
    try:
        phonon_voices()
        get_phonon_engine()
    except Exception as exc:  # the request path retries and reports the error
        print(f"[phonon] warmup failed: {exc}", flush=True)


def phonon_synth(text: str, voice: str | None, delta: float | None):
    global _phonon_conditions
    engine = get_phonon_engine()
    conditions = {"duration_delta": float(delta)} if delta else {}
    with _phonon_lock:
        if conditions != _phonon_conditions:
            engine.set_conditions(conditions)
            _phonon_conditions = conditions
        audio = engine.synth(text, voice=voice or None)
    return np.asarray(audio, dtype=np.float32).reshape(-1), int(engine.sample_rate)


@app.get("/")
def root():
    return {
        "name": "Qoshiqer Voice API",
        "status": "online",
        "docs": "/docs",
        "dashboard": "/dashboard",
        "speech_endpoint": "POST /v1/audio/speech",
        "transcription_endpoint": "POST /v1/audio/transcriptions",
    }


@app.get("/health")
@app.get("/v1/health")
def health():
    return {
        "ok": True,
        "service": "qoshiqer-voice-api",
        "model": f"gapiring-{MODEL_SIZE}-v2",
        "tts_loaded": _engine is not None,
        "goldfinch_loaded": _goldfinch_engine is not None,
        "phonon_loaded": _phonon_engine is not None,
        "phonon_error": _phonon_error,
        "stt_model": "ovoz-stt-v1-220m",
        "stt_loaded": get_stt_engine_loaded(),
        "database_configured": bool(os.getenv("DATABASE_URL")),
        "api_key_enforcement": os.getenv("API_KEYS_ENFORCED", "false").lower() == "true",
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
            },
            {
                "id": "ovoz-stt-v1-220m",
                "object": "model",
                "type": "speech-to-text",
                "language": "uz",
                "input_format": ["wav"],
                "max_audio_seconds": 25,
                "license": "Apache-2.0",
            },
            {
                "id": "goldfinch-v0.1",
                "object": "model",
                "type": "text-to-speech",
                "language": "en-US",
                "voices": ["goldfinch"],
                "output_format": ["wav"],
                "sample_rate": 24000,
                "license": "Apache-2.0 weights; review GPL-3.0 phonemizer runtime dependency",
                "features": ["conversational", "laugh", "breath", "sigh", "lipsmack", "throat-clear"],
            },
            {
                "id": "phonon-31m-en",
                "object": "model",
                "type": "text-to-speech",
                "language": "en",
                "voices": [v["name"] for v in phonon_voices()],
                "voice_details": phonon_voices(),
                "output_format": ["wav"],
                "sample_rate": 24000,
                "license": "Apache-2.0",
                "features": ["voices", "duration_delta"],
            },
        ]
    }


@app.post("/v1/audio/speech")
@app.post("/tts")
async def create_speech(payload: SpeechRequest, request: Request):
    text = payload.input.strip()
    if not text:
        raise HTTPException(status_code=400, detail="input cannot be empty")
    if payload.model not in {"gapiring", "goldfinch", "phonon"}:
        raise HTTPException(status_code=400, detail="model must be gapiring, goldfinch or phonon")
    if payload.model == "gapiring" and payload.voice not in {"f1", "m1"}:
        raise HTTPException(status_code=400, detail="voice must be f1 or m1 for Gapiring")
    if payload.pace not in {"normal", "slow", "fast"}:
        raise HTTPException(status_code=400, detail="pace must be normal, slow or fast")
    if payload.model == "phonon" and payload.duration_delta is None and payload.pace != "normal":
        payload.duration_delta = 0.15 if payload.pace == "slow" else -0.15
    if payload.model == "goldfinch" and payload.pace != "normal":
        raise HTTPException(status_code=400, detail="Goldfinch currently uses its default speaking pace; pace must be normal.")

    key_info = await authorize_api_key(request)
    key_id = key_info["id"] if key_info else None
    if key_info and key_info["daily_character_limit"]:
        if key_info["used_characters"] + len(text) > key_info["daily_character_limit"]:
            raise HTTPException(status_code=429, detail="Daily character limit reached.")

    started = time.perf_counter()
    model_id = {"goldfinch": "goldfinch-v0.1", "phonon": "phonon-31m-en"}.get(payload.model, f"gapiring-{MODEL_SIZE}-v2")
    voice_id = "goldfinch" if payload.model == "goldfinch" else payload.voice
    if payload.model == "phonon" and payload.voice in {"f1", "m1", ""}:
        voice_id = "default"
    sample_rate = 24000
    try:
        if payload.model == "phonon":
            # English only; unknown names are looked up in the voice catalog and downloaded once.
            audio, sample_rate = phonon_synth(text, None if voice_id == "default" else voice_id, payload.duration_delta)
            chunks = [audio]
        elif payload.model == "goldfinch":
            # Goldfinch is English-only and supports inline tags such as [breath] and [laugh].
            engine = get_goldfinch_engine()
            chunks = [
                np.asarray(chunk, dtype=np.float32).reshape(-1)
                for chunk in engine.stream(text)
            ]
        else:
            engine = get_engine()
            options = {"voice": payload.voice, "role": payload.role, "manner": payload.manner}
            if payload.pace != "normal":
                options["pace"] = payload.pace
            chunks = [
                np.asarray(chunk, dtype=np.float32).reshape(-1)
                for chunk in engine.stream(text, **options)
            ]

        if not chunks:
            raise RuntimeError("TTS model returned no audio")

        audio = np.concatenate(chunks)
        audio_seconds = len(audio) / float(sample_rate)
        output = io.BytesIO()
        sf.write(output, audio, sample_rate, format="WAV", subtype="PCM_16")
        processing_ms = int((time.perf_counter() - started) * 1000)
        await record_usage(
            key_id, 200, len(text), audio_seconds, processing_ms,
            voice_id, model_id
        )
        return Response(
            content=output.getvalue(),
            media_type="audio/wav",
            headers={
                "Content-Disposition": 'inline; filename="qoshiqer.wav"',
                "Cache-Control": "no-store",
                "X-Audio-Sample-Rate": str(sample_rate),
                "X-Audio-Format": "wav",
                "X-Audio-Duration-Seconds": f"{audio_seconds:.3f}",
                "X-Processing-Time-Ms": str(processing_ms),
                "X-TTS-Model": model_id,
                "X-TTS-Voice": voice_id,
            },
        )
    except HTTPException:
        raise
    except Exception as exc:
        processing_ms = int((time.perf_counter() - started) * 1000)
        await record_usage(
            key_id, 500, len(text), 0, processing_ms,
            voice_id, model_id, str(exc)
        )
        raise HTTPException(
            status_code=500,
            detail=f"Speech generation failed: {str(exc)[:250]}",
        ) from exc

@app.post("/v1/audio/transcriptions")
@app.post("/stt")
async def transcribe_audio(request: Request, file: UploadFile = File(...)):
    key_info = await authorize_api_key(request)
    key_id = key_info["id"] if key_info else None
    started = time.perf_counter()
    try:
        raw = await file.read()
        if not raw:
            raise HTTPException(status_code=400, detail="Audio file is empty.")
        try:
            audio, sample_rate = sf.read(io.BytesIO(raw), dtype="float32", always_2d=False)
        except Exception as exc:
            raise HTTPException(status_code=415, detail="Unsupported audio. Upload a WAV file.") from exc
        if audio.ndim == 2:
            audio = audio.mean(axis=1)
        if audio.ndim != 1 or len(audio) == 0:
            raise HTTPException(status_code=400, detail="Audio must contain a valid mono or stereo signal.")
        duration = len(audio) / float(sample_rate)
        if duration > 25.0:
            raise HTTPException(status_code=413, detail="Audio must be 25 seconds or shorter. Split longer audio at pauses.")
        text = get_stt_engine().transcribe(audio, int(sample_rate))
        processing_ms = int((time.perf_counter() - started) * 1000)
        await record_usage(key_id, 200, len(text), duration, processing_ms, None, "ovoz-stt-v1-220m")
        return {"text": text, "language": "uz", "duration_seconds": round(duration, 3), "model": "ovoz-stt-v1-220m", "processing_time_ms": processing_ms}
    except HTTPException:
        raise
    except Exception as exc:
        processing_ms = int((time.perf_counter() - started) * 1000)
        await record_usage(key_id, 500, 0, 0, processing_ms, None, "ovoz-stt-v1-220m", str(exc))
        raise HTTPException(status_code=500, detail=f"Transcription failed: {str(exc)[:250]}") from exc
