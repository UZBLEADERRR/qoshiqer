# Qoshiqer Speech Engine

Separate Railway service for Uzbek TTS and STT. Deploy this directory as a Railway service using its Dockerfile, attach a persistent volume at `/data`, and set `TTS_SIZE=large` or `edge`.

## Models

- TTS: `islomov/gapi-uz-gapiring-v2`, Large v2 int8 (336M, two speaker identities: female `f1`, male `m1`); roles and manners provide delivery styles, not additional unique speakers. Model license: CC-BY-4.0; retain attribution.
- STT: `ali10x/ovoz-stt-v1-220m`, ONNX int8 (Apache-2.0). WAV input, mono conversion and 16 kHz resampling are handled by the service. Limit audio to 25 seconds per request.

Models download lazily on first use. Attach persistent storage at `/data` so the STT model cache survives redeploys.

## Endpoints

- `GET /health`
- `GET /models`
- `POST /tts` multipart form: text, voice, role, manner, pace. Returns WAV.
- `POST /stt` multipart file field: file. Returns JSON transcript.

## Resource note

Large v2 int8 has a documented peak memory around 0.7–0.75 GB on the author's desktop benchmark. TTS and STT should be load-tested on the selected Railway replica before enabling public traffic. Railway Hobby includes $5 monthly usage, not a hard $5 compute cap. Consider `TTS_SIZE=edge` if memory/usage is too high. Do not promise unlimited use on the $5 plan.
