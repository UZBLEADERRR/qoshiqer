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

A simple public Uzbek Text-to-Speech API powered by the open-source **Gapiring v2** model from Hugging Face.

This service does one job: turn Uzbek text into speech audio. No database, API keys, user accounts, payment system, OpenRouter, STT, or ElevenLabs dependency.

## Model

- Model: `islomov/gapi-uz-gapiring-v2`
- Runtime: `pip install gapiring`
- Voices: `f1` (female), `m1` (male)
- Output: WAV, 24 kHz, mono
- Model sizes: `large` (higher quality) or `edge` (smaller/faster)
- License: CC-BY-4.0. Keep model attribution when using or redistributing it.

The model is downloaded from Hugging Face the first time it is used and cached. Set `TTS_SIZE=edge` for a smaller deployment. The Large int8 model uses substantially more memory than Edge.

## API

Base URL: your deployed service URL.

### Generate speech

`POST /v1/audio/speech`

Content-Type: `application/json`

Request:

```json
{
  "input": "Assalomu alaykum! Bu Qoshiqer ovoz API.",
  "voice": "f1",
  "role": "assistant",
  "manner": "warm",
  "pace": "normal"
}
```

Response: raw `audio/wav` bytes.

Parameters:
- `input`: required text, 1–12000 characters
- `voice`: `f1` or `m1`
- `role`: `operator`, `assistant`, `assistant_formal`, `narrator`, or `emotional`
- `manner`: supported manner for the selected role (see the Gapiring model card)
- `pace`: `normal`, `slow`, or `fast` where supported by the selected role/manner

### List models

`GET /v1/models`

### Health

`GET /health`

Interactive API documentation: `/docs`.

## cURL example

```bash
curl -X POST "https://YOUR-API-URL/v1/audio/speech" \
  -H "Content-Type: application/json" \
  -d '{
    "input": "Assalomu alaykum. Qoshiqer ovoz API ishlayapti.",
    "voice": "m1",
    "role": "assistant",
    "manner": "warm"
  }' \
  --output speech.wav
```

## JavaScript example

```js
const response = await fetch("https://YOUR-API-URL/v1/audio/speech", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    input: "Assalomu alaykum!",
    voice: "f1",
    role: "assistant",
    manner: "warm"
  })
});

if (!response.ok) throw new Error(await response.text());

const audioBlob = await response.blob();
const audioUrl = URL.createObjectURL(audioBlob);
const audio = new Audio(audioUrl);
await audio.play();
```

## Deploy on Hugging Face Spaces

1. Create a new Space and select **Docker**.
2. Upload the contents of this `speech-service` directory to the Space repository root.
3. Choose CPU Basic to start. For lower memory usage, set Space variable `TTS_SIZE=edge`.
4. The API listens on port 7860. Hugging Face Spaces provides the public URL.
5. Test `/health`, then `/docs` and `POST /v1/audio/speech`.

The model is public and does not require a Hugging Face token. The API itself has no authentication. Public hosting still has provider resource limits, sleep/availability behavior, and usage costs depending on the host. Free hosting does not mean unlimited compute or guaranteed uptime.

## Attribution

Powered by Gapiring v2 by Gapi: https://huggingface.co/islomov/gapi-uz-gapiring-v2  
Model license: CC-BY-4.0. Include appropriate attribution when using the model.


## Uzbek speech-to-text (STT)

The same service also exposes **Ovoz STT v1 220M** using the CPU-friendly INT8 ONNX weights from `ali10x/ovoz-stt-v1-220m` (Apache-2.0).

- Endpoint: `POST /v1/audio/transcriptions` (alias: `POST /stt`)
- Multipart upload field: `file`
- Supported input: WAV (mono or stereo); the service converts to mono and resamples to 16 kHz.
- Maximum duration: 25 seconds per request. Split longer recordings at pauses.
- Response JSON: `text`, `language`, `duration_seconds`, `model`, and `processing_time_ms`.
- Model files download lazily from Hugging Face and are cached under `/data/ovoz-stt-v1-220m`. Attach a persistent Railway volume at `/data`.
- CPU inference uses ONNX Runtime; set `STT_THREADS` to tune CPU threads.

Example:

```bash
curl -X POST "https://YOUR-API-URL/v1/audio/transcriptions" \
  -F "file=@sample.wav"
```

The API key behavior follows the existing `API_KEYS_ENFORCED` setting. When enforcement is enabled, send `Authorization: Bearer YOUR_API_KEY`.
