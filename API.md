# Qoshiqer Voice API

Production base URL: https://qoshiqer-production.up.railway.app

## Text-to-Speech

`POST /v1/audio/speech`

Returns WAV audio (24 kHz mono).

Example request:

```json
{
  "input": "Assalomu alaykum! Bu Qoshiqer ovoz API.",
  "voice": "f1",
  "role": "assistant",
  "manner": "warm",
  "pace": "normal"
}
```

Voices: `f1` (female), `m1` (male). Pace: `normal`, `slow`, `fast`.

## API keys

Developer dashboard: [https://qoshiqer-production.up.railway.app/dashboard](https://qoshiqer-production.up.railway.app/dashboard)

Sign in with the administrator password configured as `QOSHIQER_ADMIN_PASSWORD` in Railway Variables.

Generate one API key per application (for example Ilmudy, Sociant, ChontakPOS). The raw key is displayed only once. Only a SHA-256 hash is stored in PostgreSQL.

When key enforcement is enabled, send:

```http
Authorization: Bearer qsk_live_YOUR_KEY
Content-Type: application/json
```

To avoid breaking existing public integrations, enforcement is controlled by the Railway variable `API_KEYS_ENFORCED`. It defaults to `false`. Recommended migration:

1. Add Railway PostgreSQL and set `DATABASE_URL`.
2. Set `QOSHIQER_ADMIN_PASSWORD` and `QOSHIQER_SESSION_SECRET` (at least 32 random characters).
3. Open `/dashboard`, sign in, and generate keys for each app.
4. Add the relevant key to each app's server-side environment as `QOSHIQER_API_KEY`.
5. Set `API_KEYS_ENFORCED=true` and redeploy. Requests without a valid key will then receive HTTP 401.

Do not put secret API keys in browser JavaScript or public mobile app bundles. Use your backend as a proxy.

## Usage analytics

With PostgreSQL configured, the dashboard records request count, HTTP status, input character count, generated audio duration, processing time, voice, model, and timestamp. Request logs do not store the submitted text.

Audio duration is measured from the generated waveform. Processing time is measured by the API server. This is not LLM token usage.

Per-key daily request and character limits are supported by the API backend. PostgreSQL is required for persistent keys and analytics. Without `DATABASE_URL`, the TTS endpoint remains compatible but dashboard data and key management are unavailable.

## Dashboard endpoints

- `GET /dashboard` — developer console
- `POST /dashboard/api/login` — administrator login
- `GET /dashboard/api/overview` — aggregate usage
- `GET /dashboard/api/keys` — list API keys and per-key usage
- `POST /dashboard/api/keys` — generate a key
- `DELETE /dashboard/api/keys/{id}` — revoke a key
- `GET /dashboard/api/logs` — recent request logs

Dashboard API endpoints require an administrator session cookie.

## Other endpoints

- `GET /health` — service health and configuration flags
- `GET /v1/models` — available model
- `GET /docs` — Swagger UI

Model: https://huggingface.co/islomov/gapi-uz-gapiring-v2  
License: CC-BY-4.0. Preserve attribution.
