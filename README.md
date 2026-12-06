# Qoshiqer Voice API

Qoshiqer is a simple public Uzbek text-to-speech API powered by the open-source Gapiring v2 model.

## Deploy the API

The standalone API lives in `speech-service/`.

**Recommended deployment: Hugging Face Spaces (Docker)**

1. Create a new Hugging Face Space and select Docker.
2. Copy the contents of `speech-service/` into the Space repository root.
3. Keep the default `TTS_SIZE=edge` for the smaller, faster model. Set `TTS_SIZE=large` only if the host has enough memory and you prefer the higher-capacity model.
4. The service listens on port 7860.
5. Open `/docs` on the Space URL to test the API.

No Hugging Face token, API key, database, payment integration, or user account is required to run the public model.

## Main endpoint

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

Returns WAV audio (24 kHz mono).

- `f1`: female voice
- `m1`: male voice
- `GET /v1/models`: available model
- `GET /health`: health check
- `GET /docs`: interactive Swagger documentation

See [speech-service/README.md](speech-service/README.md) for full API examples and deployment details.

## Model and license

Gapiring v2: https://huggingface.co/islomov/gapi-uz-gapiring-v2  
License: CC-BY-4.0. Preserve model attribution in products and redistributions.

**Hosting note:** The model is free/open source, but public compute is not automatically unlimited or permanently free. Hugging Face Spaces may sleep or impose resource limits on free hardware.
