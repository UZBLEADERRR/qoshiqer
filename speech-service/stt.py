import json
import os
import threading
from math import gcd

import numpy as np
import onnxruntime as ort
from huggingface_hub import hf_hub_download
from scipy.signal import resample_poly

MODEL_ID = os.getenv("STT_MODEL_ID", "ali10x/ovoz-stt-v1-220m")
CACHE_DIR = os.getenv("STT_CACHE_DIR", "/data/ovoz-stt-v1-220m")
THREADS = max(1, int(os.getenv("STT_THREADS", os.getenv("MODEL_THREADS", "2"))))
_engine = None
_lock = threading.Lock()


def _load_tokens(path):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        return [str(x) for x in data]
    if isinstance(data, dict):
        if isinstance(data.get("tokens"), list):
            return [str(x) for x in data["tokens"]]
        pairs = sorted(((int(k), str(v)) for k, v in data.items() if str(k).isdigit()), key=lambda x: x[0])
        if pairs:
            return [v for _, v in pairs]
    raise RuntimeError("Unexpected Ovoz tokens.json format")


class OvozSTT:
    def __init__(self):
        os.makedirs(CACHE_DIR, exist_ok=True)
        features_path = hf_hub_download(MODEL_ID, "onnx/features.onnx", cache_dir=CACHE_DIR)
        ctc_path = hf_hub_download(MODEL_ID, "onnx/ctc.int8.onnx", cache_dir=CACHE_DIR)
        tokens_path = hf_hub_download(MODEL_ID, "onnx/tokens.json", cache_dir=CACHE_DIR)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = THREADS
        opts.inter_op_num_threads = 1
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        self.features = ort.InferenceSession(features_path, sess_options=opts, providers=["CPUExecutionProvider"])
        self.ctc = ort.InferenceSession(ctc_path, sess_options=opts, providers=["CPUExecutionProvider"])
        self.tokens = _load_tokens(tokens_path)

    def transcribe(self, audio, sample_rate):
        audio = np.asarray(audio, dtype=np.float32).reshape(-1)
        if sample_rate != 16000:
            g = gcd(int(sample_rate), 16000)
            audio = resample_poly(audio, 16000 // g, int(sample_rate) // g).astype(np.float32)
        if len(audio) > 25 * 16000:
            raise ValueError("Audio must be 25 seconds or shorter.")
        audio = np.clip(audio, -1.0, 1.0)
        feature_outputs = self.features.run(None, {self.features.get_inputs()[0].name: audio[None, :]})
        features, feature_lengths = feature_outputs[0], feature_outputs[1]
        ctc_inputs = {
            self.ctc.get_inputs()[0].name: features,
            self.ctc.get_inputs()[1].name: np.asarray(feature_lengths, dtype=np.int64),
        }
        outputs = self.ctc.run(None, ctc_inputs)
        log_probs = outputs[0][0]
        encoded_length = int(np.asarray(outputs[1]).reshape(-1)[0])
        ids = np.argmax(log_probs[:encoded_length], axis=-1).tolist()
        collapsed, previous = [], None
        for token_id in ids:
            if token_id != previous and token_id != 59:
                if token_id < len(self.tokens):
                    collapsed.append(self.tokens[token_id])
            previous = token_id
        return "".join(collapsed).strip()


def is_stt_loaded():
    return _engine is not None


def get_stt_engine():
    global _engine
    if _engine is None:
        with _lock:
            if _engine is None:
                _engine = OvozSTT()
    return _engine
