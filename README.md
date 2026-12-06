---
title: Qoshiqer Voice API
emoji: 🗣️
colorFrom: green
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
---

# Qoshiqer Voice API

Uzbek text-to-speech powered by Gapiring v2, with a developer console for API keys and usage analytics.

## Production

- API: https://qoshiqer-production.up.railway.app
- Dashboard: https://qoshiqer-production.up.railway.app/dashboard
- Swagger: https://qoshiqer-production.up.railway.app/docs
- Health: https://qoshiqer-production.up.railway.app/health

## Railway setup for the developer dashboard

Add a Railway PostgreSQL service and set these variables in the Qoshiqer service:

- `DATABASE_URL`: Railway PostgreSQL connection URL
- `QOSHIQER_ADMIN_PASSWORD`: strong administrator password
- `QOSHIQER_SESSION_SECRET`: random secret with at least 32 characters
- `API_KEYS_ENFORCED=false`: keep existing no-key clients working while creating keys

After deployment, open `/dashboard`, sign in, and create a separate key for each application. Store keys only on application servers. Once every client has been migrated, set `API_KEYS_ENFORCED=true` and redeploy. Missing or invalid keys will then receive HTTP 401.

The app automatically creates its PostgreSQL tables on startup. Usage records persist across Railway restarts. If DATABASE_URL is not configured, the TTS endpoint still runs in backward-compatible public mode, but persistent keys and analytics are unavailable.

## API request

`POST /v1/audio/speech`

```json
{
  "input": "Assalomu alaykum! Bu Qoshiqer ovoz API.",
  "voice": "f1",
  "role": "assistant",
  "manner": "warm",
  "pace": "normal"
}
```

Returns WAV audio (24 kHz mono). Voices: `f1` (female), `m1` (male).

## Usage metrics

The dashboard measures API requests, errors, input characters, generated audio seconds/minutes, processing time, voice, model, and per-key usage. It does not count LLM tokens because this is a speech synthesis API. Submitted text is not stored in request logs.

Model: https://huggingface.co/islomov/gapi-uz-gapiring-v2  
License: CC-BY-4.0. Preserve model attribution.
