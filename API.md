# Qoshiqer Voice API

Base URL: your deployed API URL.

## POST /v1/audio/speech

Converts Uzbek text into speech and returns WAV audio bytes.

```json
{
  "input": "Assalomu alaykum!",
  "voice": "f1",
  "role": "assistant",
  "manner": "warm",
  "pace": "normal"
}
```

Voices: `f1` (female), `m1` (male). Output: WAV, 24 kHz mono.

## GET /v1/models

Lists the available Gapiring model.

## GET /health

Returns service health and model load state.

No API key, account, database, or payment configuration is required. Public hosting limits still apply.

Model: https://huggingface.co/islomov/gapi-uz-gapiring-v2  
License: CC-BY-4.0. Preserve attribution.
