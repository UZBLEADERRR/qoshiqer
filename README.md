# Qoshiqer

Qoshiqer is an AI songwriting platform and developer API. OpenRouter is used only for LLM-based lyrics generation. Uzbek singing/audio generation will run as a separate Hugging Face-hosted model service after a singing-capable checkpoint is validated.

## Stack

- React + Vite
- Express / Node.js 20+
- OpenRouter Chat Completions API (lyrics only)
- Railway + PostgreSQL
- Hugging Face model service (singing engine; integration pending)

## Local development

1. Install dependencies: `npm install`
2. Copy `.env.example` to `.env`
3. Set `OPENROUTER_API_KEY` and optionally `OPENROUTER_MODEL`
4. Run `npm run dev`
5. Open the Vite URL shown in the terminal.

## Railway deployment

Attach a Railway PostgreSQL database to the service. Set:

- `OPENROUTER_API_KEY` — required for lyrics
- `OPENROUTER_MODEL` — optional, defaults to `openai/gpt-4o-mini`
- `DATABASE_URL` — Railway PostgreSQL connection string; required for developer API keys
- `ADMIN_API_SECRET` — long random secret used to create/list/revoke developer keys
- `NODE_ENV=production`
- `APP_URL` — public application URL

Build command: `npm run build`

Start command: `npm start`

The service listens on Railway's `PORT`. API-key tables are created automatically at startup.

## First-party endpoints

- `GET /api/health`
- `POST /api/generate-lyrics`

## Public developer API

All public API calls use a bearer key:

```http
Authorization: Bearer qsk_live_...
```

- `GET /v1/models` — list available generation capabilities
- `POST /v1/lyrics` — generate lyrics; requires a developer API key
- `POST /v1/songs` — reserved for singing generation; returns `501` until a singing model is deployed

Example:

```bash
curl https://YOUR_DOMAIN/v1/lyrics \
  -H "Authorization: Bearer qsk_live_YOUR_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "topic": "Orzulari katta yigitning hayot kurashi",
    "genre": "Rap",
    "mood": "Sad",
    "language": "Uzbek",
    "structure": "Verse, Chorus, Verse, Bridge, Final Chorus"
  }'
```

### Admin key management

Create a key (the plaintext key is returned only once):

```bash
curl -X POST https://YOUR_DOMAIN/api/admin/keys \
  -H "x-admin-secret: YOUR_ADMIN_API_SECRET" \
  -H "Content-Type: application/json" \
  -d '{"name":"My application","monthlyLimit":1000}'
```

List keys:

```bash
curl https://YOUR_DOMAIN/api/admin/keys \
  -H "x-admin-secret: YOUR_ADMIN_API_SECRET"
```

Revoke a key:

```bash
curl -X DELETE https://YOUR_DOMAIN/api/admin/keys/KEY_ID \
  -H "x-admin-secret: YOUR_ADMIN_API_SECRET"
```

Only SHA-256 hashes of developer API keys are stored. Keys are shown in plaintext once at creation. Monthly request limits are enforced in PostgreSQL.

## Singing engine

Do not treat ordinary TTS as singing synthesis. The voice service must support singing voice synthesis or singing voice conversion and be evaluated specifically on Uzbek lyrics. Keep it as a separate service so GPU/runtime requirements can be scaled independently. Verify model license and commercial redistribution rights before production use.


## Run the local AI Model Lab on your Mac

Railway can host the Qoshiqer web UI while the local engine runs on the same Mac that opens the UI. No GPU server is required for the local dataset workflow.

```bash
cd local_engine
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install torch torchvision torchaudio
uvicorn main:app --host 127.0.0.1 --port 8765
```

Open Qoshiqer in a browser on that Mac, choose **AI Model Lab**, and connect to `http://127.0.0.1:8765`. The local engine detects Apple MPS and stores uploaded audio/lyrics pairs on the Mac.

**Current scope:** local API health check and dataset storage are implemented. Actual music generation and LoRA training are not connected yet; ACE-Step compatibility and memory use must be benchmarked on the M1 16 GB before enabling them. See [local_engine/README.md](local_engine/README.md).
