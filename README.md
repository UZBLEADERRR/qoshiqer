# Qoshiqer

Minimal AI songwriter. The first MVP generates original song lyrics through OpenRouter. Singing voice generation is designed as a separate engine integration and is not active until a singing model/API is selected.

## Stack

- React + Vite
- Express / Node.js 20+
- OpenRouter Chat Completions API
- Railway deployment

## Local development

1. Install dependencies: `npm install`
2. Copy `.env.example` to `.env`
3. Set `OPENROUTER_API_KEY` and optionally `OPENROUTER_MODEL`
4. Run `npm run dev`
5. Open the Vite URL shown in the terminal.

## Railway

Deploy this repository as a Node.js service. Railway will run `npm install`, `npm run build`, then `npm start` (configure the build command as `npm run build` if Railway does not detect it automatically).

Set these variables in Railway:

- `OPENROUTER_API_KEY` — required
- `OPENROUTER_MODEL` — optional; defaults to `openai/gpt-4o-mini`
- `NODE_ENV=production`
- `APP_URL` — public app URL

The server listens on Railway's `PORT`.

## API

- `GET /api/health`
- `POST /api/generate-lyrics`
- `POST /api/generate-song` — reserved for the future singing engine; currently returns a clear not-configured response.

## Singing engine architecture

Do not use ordinary TTS for singing. The future engine should expose a stable HTTP API for singing voice synthesis or voice conversion. Keep model inference separate from the web app so GPU/runtime requirements can be scaled independently. Only integrate a model after confirming its license, GPU requirements, inference API, and whether it can sing Uzbek lyrics intelligibly.