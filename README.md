# Qoshiqer

Qoshiqer is an AI songwriting platform and developer API. OpenRouter is used only for LLM-based lyrics generation. Uzbek singing/audio generation will run as a separate Hugging Face-hosted model service after a singing-capable checkpoint is validated.

## Stack

- React + Vite
- Express / Node.js 20+
- OpenRouter Chat Completions API (lyrics only)
- Railway + PostgreSQL
- Separate FastAPI speech service: Gapiring Uzbek TTS + OvozAI Uzbek STT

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
- `SPEECH_SERVICE_URL` — private Railway URL of the separately deployed `speech-service`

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
- `POST /v1/audio/speech` — Uzbek text-to-speech; requires a developer API key; returns WAV
- `POST /v1/audio/transcriptions` — Uzbek speech-to-text; requires a developer API key; multipart WAV upload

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

## Speech engine deployment

Deploy `speech-service/` as a second Railway service using its Dockerfile. Attach a persistent volume at `/data`, then set `SPEECH_SERVICE_URL` on the Node API service to the speech service's private Railway URL.

- TTS: Gapiring Large v2 int8. Two speaker identities (`f1`, `m1`) plus role/manner/pace controls. The role and manner combinations are delivery styles, not extra unique speakers. Model license is CC-BY-4.0; preserve attribution.
- STT: Ovoz STT v1 220M int8 ONNX. Apache-2.0. WAV input, up to 25 seconds per request.
- Both model weights are downloaded lazily on first use and cached in the persistent volume.
- If memory usage is too high, set `TTS_SIZE=edge` in the speech service. Edge is smaller and faster, but less capable than Large.

The speech service and API proxy are implemented, but a public self-service developer portal, payment checkout, wallet, and per-unit billing are not yet enabled. The existing key creation endpoint is admin-only. Configure payment provider and pricing before opening paid API access to everyone.

Do not confuse speech synthesis with singing synthesis: these endpoints speak text; they do not generate a sung vocal track.
