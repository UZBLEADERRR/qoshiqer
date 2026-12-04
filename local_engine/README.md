# Qoshiqer Local Engine (Apple Silicon)

Railway hosts the web UI. Dataset files and generated music stay on the user's Mac.

## 1. Start Qoshiqer Local Engine

From the repository root:

```bash
cd local_engine
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install torch
uvicorn main:app --host 127.0.0.1 --port 8765
```

Keep this terminal open.

## 2. Install ACE-Step 1.5 for Apple Silicon

Open a second Terminal window, return to the repository root, then run:

```bash
cd local_engine
bash setup_acestep_macos.sh
```

This clones the official ACE-Step 1.5 repository into `local_engine/vendor/ACE-Step-1.5` and installs its dependencies with `uv`. Install `uv` first if needed:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

## 3. Start the music engine

```bash
cd local_engine
bash run_acestep_macos.sh
```

The API listens on `http://127.0.0.1:8001`. The first launch may download several GB of model weights. Keep this terminal open too.

The launcher selects the MLX backend and the smaller `acestep-5Hz-lm-0.6B` language model as a conservative first test on an M1 Mac with 16 GB unified memory. This is a starting configuration, not a performance guarantee. If model initialization fails or memory pressure becomes high, stop the process and use the DiT-only / LM-disabled configuration documented by ACE-Step.

Official docs:
- https://github.com/ACE-Step/ACE-Step-1.5
- https://github.com/ace-step/ace-step-skills/blob/main/skills/acestep-docs/api/API.md

## 4. Connect the web UI

Open the Railway-hosted Qoshiqer site on this same Mac, open **AI Model Lab**, and connect to:

```
http://127.0.0.1:8765
```

Use **Tekshirish**. The Model Lab checks the local engine and the ACE-Step API separately. Once ACE-Step reports online, choose a model, enter a music prompt and lyrics, and start with 30–60 seconds.

## Current capabilities

- Local health check and Apple MPS detection
- Upload and persist audio + matching lyrics pairs
- Check ACE-Step API health and list loaded models
- Submit music generation tasks, poll status, and save generated audio locally
- Play and download generated MP3 files from the local engine

## Not implemented yet

LoRA fine-tuning is not enabled. Dataset upload currently stores audio and lyrics pairs; it does not yet convert them into a validated ACE-Step training dataset or launch training. A separate trainer integration and a real M1 memory/performance test are required before enabling it.

## Data and security

Both local services bind to `127.0.0.1` and are intended for use from the same Mac. Do not expose either API publicly or through an unauthenticated tunnel. Dataset audio, lyrics, and generated files are stored under `local_engine/data`.


## 5. Bulk YouTube link queue (rights-cleared content only)

Open AI Model Lab and paste up to 500 YouTube URLs, one per line. Confirm that you own the videos or have explicit rights to download/use their audio and lyrics for model training. The local engine stores each video ID in a queue.

**Important:** A YouTube URL alone does not grant permission to download its audio or captions. This implementation does not scrape or download YouTube media. For videos you own or are authorized to use, obtain the audio and subtitle files through an authorized route (for example, your own YouTube Studio/Google Takeout export), then select the queued video and attach its audio plus SRT, VTT, or TXT subtitle. The engine strips subtitle timestamps and saves the paired audio/lyrics as a local dataset item.

The batch link queue and authorized asset pairing are implemented. Automatic YouTube media/caption downloading, transcription (STT), dataset tensor preprocessing, and LoRA training are not implemented by this importer.


## 4. LoRA training and model export

The Model Lab can submit a LoRA job to the ACE-Step training API and request a stop.
Training requires a **preprocessed tensor directory** containing ACE-Step `.pt` tensor
files. A folder containing only MP3/WAV files is not a valid training input.

1. Prepare and preprocess the dataset using the ACE-Step 1.5 LoRA dataset workflow.
2. Keep the tensor directory on the same Mac that runs ACE-Step API.
3. In Model Lab, enter its absolute path, choose an adapter name, and start training.
4. When the trainer has written a `.safetensors` adapter, use **ZIP eksport** in Model Lab.

The export contains the adapter files and `qoshiqer_model_manifest.json`. It is an
adapter package, **not a standalone music model**: a compatible ACE-Step 1.5 base
checkpoint is still required for inference.

Training endpoints exposed by Qoshiqer Local Engine:
- `POST /api/training/start`
- `GET /api/training/status`
- `POST /api/training/stop`
- `GET /api/training/models`
- `GET /api/training/export/{adapter_name}`

Training uses the official ACE-Step API `POST /v1/training/start`, status and stop
routes. This integration does not yet automate ACE-Step's dataset scan, auto-label,
tensor preprocessing, model evaluation, or adapter loading. Those steps must not be
represented as completed until separately implemented and tested.

## Hardware note

The MacBook's Apple M-series MPS support is useful for some inference workloads, but
it does not guarantee that ACE-Step LoRA preprocessing/training will fit or run
reliably on a 16 GB unified-memory machine. Training may require a supported GPU
worker with sufficient memory. Do not expose the local engine publicly without
authentication and a secure tunnel.
