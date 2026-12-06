import io
import json
import os
import threading
from pathlib import Path

import numpy as np
import onnxruntime as ort
import soundfile as sf
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from huggingface_hub import hf_hub_download
from scipy.signal import resample_poly

os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")
MODEL_THREADS = max(1, int(os.getenv("MODEL_THREADS", "2")))
TTS_SIZE = os.getenv("TTS_SIZE", "large")
HF_STT_REPO = "ali10x/ovoz-stt-v1-220m"
CACHE = Path(os.getenv("HF_HOME", "/data/huggingface"))
CACHE.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Qoshiqer Speech Engine", version="1.0.0")
_tts = None
_stt_sessions = None
_tts_lock = threading.Lock()
_stt_lock = threading.Lock()

def _tts_engine():
    global _tts
    if _tts is None:
        with _tts_lock:
            if _tts is None:
                from gapiring import Gapiring
                # Large is the higher-quality 336M model; its int8 runtime is selected by the package.
                _tts = Gapiring("large" if TTS_SIZE == "large" else "edge")
    return _tts

def _stt_engine():
    global _stt_sessions
    if _stt_sessions is None:
        with _stt_lock:
            if _stt_sessions is None:
                features_path = hf_hub_download(
                    HF_STT_REPO, "onnx/features.onnx", cache_dir=str(CACHE)
                )
                ctc_path = hf_hub_download(
                    HF_STT_REPO, "onnx/ctc.int8.onnx", cache_dir=str(CACHE)
                )
                tokens_path = hf_hub_download(
                    HF_STT_REPO, "onnx/tokens.json", cache_dir=str(CACHE)
                )
                options = ort.SessionOptions()
                options.intra_op_num_threads = MODEL_THREADS
                options.inter_op_num_threads = 1
                options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
                features = ort.InferenceSession(features_path, sess_options=options, providers=["CPUExecutionProvider"])
                ctc = ort.InferenceSession(ctc_path, sess_options=options, providers=["CPUExecutionProvider"])
                tokens_data = json.loads(Path(tokens_path).read_text(encoding="utf-8"))
                if isinstance(tokens_data, list):
                    tokens = tokens_data
                elif isinstance(tokens_data, dict):
                    tokens = tokens_data.get("tokens") or tokens_data.get("id_to_token") or tokens_data
                    if isinstance(tokens, dict):
                        tokens = [tokens.get(str(i), tokens.get(i, "")) for i in range(60)]
                else:
                    raise RuntimeError("Unsupported Ovoz STT token vocabulary format")
                _stt_sessions = (features, ctc, tokens)
    return _stt_sessions

@app.get("/health")
def health():
    return {
        "ok": True,
        "service": "qoshiqer-speech",
        "tts": {"model": f"gapiring-{TTS_SIZE}-v2", "loaded": _tts is not None},
        "stt": {"model": "ovoz-stt-v1-220m-int8", "loaded": _stt_sessions is not None},
    }

@app.get("/models")
def models():
    return {
        "data": [
            {
                "id": "gapiring-large-v2",
                "type": "text-to-speech",
                "language": "uz",
                "voices": ["f1", "m1"],
                "roles": ["operator", "assistant", "assistant_formal", "narrator", "emotional"],
                "streaming": True,
                "license": "CC-BY-4.0",
            },
            {
                "id": "ovoz-stt-v1-220m",
                "type": "speech-to-text",
                "language": "uz",
                "license": "Apache-2.0",
            },
        ]
    }

@app.post("/tts")
def tts(
    text: str = Form(...),
    voice: str = Form("f1"),
    role: str = Form("assistant"),
    manner: str = Form("warm"),
    pace: str = Form("normal"),
):
    text = text.strip()
    if not text or len(text) > 12000:
        raise HTTPException(400, "text must contain 1–12000 characters")
    if voice not in ("f1", "m1"):
        raise HTTPException(400, "voice must be f1 or m1")
    if role not in ("operator", "assistant", "assistant_formal", "narrator", "emotional"):
        raise HTTPException(400, "Unsupported role")
    if pace not in ("normal", "slow", "fast"):
        raise HTTPException(400, "pace must be normal, slow or fast")
    try:
        engine = _tts_engine()
        kwargs = {"voice": voice, "role": role, "manner": manner}
        if pace != "normal":
            kwargs["pace"] = pace
        chunks = list(engine.stream(text, **kwargs))
        if not chunks:
            raise RuntimeError("TTS returned no audio")
        audio = np.concatenate([np.asarray(chunk, dtype=np.float32).reshape(-1) for chunk in chunks])
        out = io.BytesIO()
        sf.write(out, audio, 24000, format="WAV", subtype="PCM_16")
        return Response(out.getvalue(), media_type="audio/wav", headers={"Content-Disposition": 'attachment; filename="qoshiqer-speech.wav"'})
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(500, f"TTS generation failed: {str(exc)[:300]}")

@app.post("/stt")
async def stt(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(400, "Audio file is required")
    raw = await file.read()
    if not raw or len(raw) > 25 * 1024 * 1024:
        raise HTTPException(400, "Audio file must be between 1 byte and 25 MB")
    try:
        audio, sample_rate = sf.read(io.BytesIO(raw), dtype="float32", always_2d=False)
        if audio.ndim == 2:
            audio = audio.mean(axis=1)
        if sample_rate != 16000:
            from math import gcd
            factor = gcd(int(sample_rate), 16000)
            audio = resample_poly(audio, 16000 // factor, int(sample_rate) // factor).astype(np.float32)
        duration = len(audio) / 16000
        if duration <= 0 or duration > 25:
            raise HTTPException(400, "For this model, submit audio clips up to 25 seconds")
        features_session, ctc_session, tokens = _stt_engine()
        audio_input = features_session.get_inputs()[0].name
        feature_outputs = features_session.run(None, {audio_input: audio[np.newaxis, :]})
        features, feature_lengths = feature_outputs[0], feature_outputs[1]
        ctc_outputs = ctc_session.run(
            None,
            {
                "features": features.astype(np.float32),
                "feature_lengths": np.asarray(feature_lengths, dtype=np.int64),
            },
        )
        log_probs, encoded_lengths = ctc_outputs[0], ctc_outputs[1]
        valid_steps = int(np.asarray(encoded_lengths).reshape(-1)[0])
        best = np.argmax(log_probs[0, :valid_steps], axis=-1).tolist()
        blank_id = 59
        decoded = []
        previous = None
        for token_id in best:
            if token_id != previous and token_id != blank_id:
                token = tokens[token_id] if token_id < len(tokens) else ""
                if isinstance(token, dict):
                    token = token.get("text", token.get("token", ""))
                if token:
                    decoded.append(str(token))
            previous = token_id
        transcript = "".join(decoded).replace("|", " ").strip()
        return {"text": transcript, "language": "uz", "duration_seconds": round(duration, 3), "model": "ovoz-stt-v1-220m"}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(500, f"STT transcription failed: {str(exc)[:300]}")
