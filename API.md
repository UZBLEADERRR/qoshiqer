# Qoshiqer Developer API

Base URL: `https://YOUR_DOMAIN`

All public generation endpoints require an API key:

```http
Authorization: Bearer qsk_live_...
```

## Models

`GET /v1/models`

## Text to speech

`POST /v1/audio/speech`

JSON body:

```json
{
  "model": "gapiring-large-v2",
  "input": "Assalomu alaykum!",
  "voice": "f1",
  "role": "assistant",
  "manner": "warm",
  "pace": "normal"
}
```

Returns `audio/wav`.

Supported speaker identities: `f1` (female), `m1` (male). Roles: `operator`, `assistant`, `assistant_formal`, `narrator`, `emotional`. Manner names are model-specific; see the Gapiring v2 model card.

## Speech to text

`POST /v1/audio/transcriptions`

Multipart form with audio file field `file`. WAV is currently supported. Audio must be at most 25 seconds per request.

Returns:

```json
{
  "text": "Tanishuv uchun matn",
  "language": "uz",
  "duration_seconds": 4.2,
  "model": "ovoz-stt-v1-220m"
}
```

## Authentication and billing

Existing admin-created keys are supported. Public self-service developer accounts, checkout, wallet top-ups, and per-character/per-second billing still require authentication and payment-provider configuration before public launch. Never publish provider secrets in frontend code or commit them to Git.
