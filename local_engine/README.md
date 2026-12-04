# Qoshiqer Local Engine (Apple Silicon)

This service runs on the user's Mac. Railway hosts the web UI only. Dataset files stay in `local_engine/data/datasets` on this computer.

## Requirements

- macOS on Apple Silicon (M1 or newer)
- Python 3.11 recommended
- Xcode Command Line Tools

## Run

From the repository root:

```bash
cd local_engine
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install torch torchvision torchaudio
uvicorn main:app --host 127.0.0.1 --port 8765
```

Open the Railway-hosted Qoshiqer UI on this same Mac, open **AI Model Lab**, and connect to:

```
http://127.0.0.1:8765
```

The browser accesses localhost on the computer running the browser. No public tunnel is required for this same-device workflow.

## Current capabilities

- Local health check and Apple MPS detection
- Upload and persist audio + matching lyrics pairs
- List locally stored dataset entries
- Report model and training integration status

## Not implemented yet

Actual ACE-Step inference and LoRA training are deliberately not represented as working features. The current M1 16 GB machine must be benchmarked with the selected model first. This service currently stores dataset pairs only; it does not train a model or generate music yet.

## Data and security

The service binds to `127.0.0.1` only. It is intended for use from the same Mac and should not be exposed publicly. Dataset audio and lyrics are stored locally under `local_engine/data/datasets`.
