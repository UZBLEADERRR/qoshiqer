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

### Goldfinch conversational English voice

The same endpoint also supports the lightweight CPU-based Goldfinch English TTS model.
Select it with `"model": "goldfinch"`. It speaks US English with one fixed voice and supports inline sound tags such as `[breath]`, `[inhale]`, `[exhale]`, and `[laugh]`.

```json
{
  "input": "Hey! [breath] I was waiting for you. [laugh]",
  "model": "goldfinch"
}
```

Goldfinch returns WAV audio (24 kHz mono). It is English-only; it does not replace the Uzbek Gapiring voices. The model is loaded lazily on the first Goldfinch request. Goldfinch weights are Apache-2.0 and its Vocos vocoder is MIT; review the separately installed GPL-3.0 phonemizer/runtime dependency before distributing a combined service commercially.

Available models are listed at `GET /v1/models`. Usage logs record the selected model and voice without storing submitted text.

## Usage metrics

The dashboard measures API requests, errors, input characters, generated audio seconds/minutes, processing time, voice, model, and per-key usage. It does not count LLM tokens because this is a speech synthesis API. Submitted text is not stored in request logs.

Model: https://huggingface.co/islomov/gapi-uz-gapiring-v2  
License: CC-BY-4.0. Preserve model attribution.

### Gradium Phonon 31M English voices

`"model": "phonon"` uses Gradium Phonon 31M (Apache-2.0, `ptts` runtime, no PyTorch). It speaks English only and has
~100 preset voices from `gradium/phonon-voices`; `GET /v1/models` lists the English ones (`voices`, and
`voice_details` with `name`, `voice_id`, `language`, `description`). Pass a voice name as `"voice"` (empty, `f1` or
`m1` = the default voice). Speaking rate: `"duration_delta"` from -0.5 to 0.5 (positive = slower), or `pace`
`slow`/`fast`.

```json
{
  "input": "Good morning. Could you tell me your full name, please?",
  "model": "phonon",
  "voice": "Zoey",
  "duration_delta": 0.1
}
```

Weights (~64 MB) and the used voices are downloaded from Hugging Face on first use and cached in `HF_HOME`
(`/data/huggingface`). The service warms Phonon up in the background at startup (`PHONON_WARMUP=0` turns it off);
`/health` shows `phonon_loaded` and `phonon_error`. `PHONON_MODEL` / `PHONON_QUANT` override the pinned model.
