import "dotenv/config";
import express from "express";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createHash, randomBytes, randomUUID, timingSafeEqual } from "node:crypto";
import pg from "pg";

const { Pool } = pg;
const app = express();
const PORT = process.env.PORT || 3001;
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const pool = process.env.DATABASE_URL
  ? new Pool({ connectionString: process.env.DATABASE_URL, max: 10 })
  : null;

app.use(express.json({ limit: "1mb" }));

const hashKey = (key) => createHash("sha256").update(key).digest("hex");
const safeEqual = (a, b) => {
  const left = Buffer.from(String(a));
  const right = Buffer.from(String(b));
  return left.length === right.length && timingSafeEqual(left, right);
};

async function initializeDatabase() {
  if (!pool) return;
  await pool.query(`
    CREATE TABLE IF NOT EXISTS api_keys (
      id BIGSERIAL PRIMARY KEY,
      name VARCHAR(100) NOT NULL,
      key_prefix VARCHAR(32) NOT NULL UNIQUE,
      key_hash CHAR(64) NOT NULL UNIQUE,
      monthly_limit INTEGER NOT NULL DEFAULT 1000 CHECK (monthly_limit > 0),
      created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
      last_used_at TIMESTAMPTZ,
      revoked_at TIMESTAMPTZ
    );
    CREATE TABLE IF NOT EXISTS api_key_usage (
      id BIGSERIAL PRIMARY KEY,
      api_key_id BIGINT NOT NULL REFERENCES api_keys(id),
      period_start DATE NOT NULL,
      request_count INTEGER NOT NULL DEFAULT 0,
      UNIQUE(api_key_id, period_start)
    );
    CREATE INDEX IF NOT EXISTS api_keys_active_prefix_idx
      ON api_keys(key_prefix) WHERE revoked_at IS NULL;
  `);
}

function requireDatabase(_req, res, next) {
  if (!pool) return res.status(503).json({ error: "Public API uchun Railway PostgreSQL DATABASE_URL sozlanishi kerak." });
  next();
}

function requireAdmin(req, res, next) {
  const secret = process.env.ADMIN_API_SECRET;
  const header = req.get("x-admin-secret") || "";
  if (!secret || !safeEqual(header, secret)) {
    return res.status(401).json({ error: "Admin authentication failed." });
  }
  next();
}

async function requireApiKey(req, res, next) {
  try {
    const raw = req.get("authorization") || "";
    const match = raw.match(/^Bearer (qsk_live_[a-f0-9]{48})$/);
    if (!match) return res.status(401).json({ error: "Valid Qoshiqer API key required." });

    const key = match[1];
    const prefix = key.slice(0, 20);
    const result = await pool.query(
      "SELECT id, name, monthly_limit FROM api_keys WHERE key_prefix = $1 AND key_hash = $2 AND revoked_at IS NULL",
      [prefix, hashKey(key)]
    );
    if (!result.rowCount) return res.status(401).json({ error: "Invalid or revoked API key." });

    const apiKey = result.rows[0];
    const period = new Date();
    period.setUTCDate(1);
    const periodStart = period.toISOString().slice(0, 10);

    const usage = await pool.query(
      `INSERT INTO api_key_usage (api_key_id, period_start, request_count)
       VALUES ($1, $2, 1)
       ON CONFLICT (api_key_id, period_start)
       DO UPDATE SET request_count = api_key_usage.request_count + 1
       WHERE api_key_usage.request_count < $3
       RETURNING request_count`,
      [apiKey.id, periodStart, apiKey.monthly_limit]
    );
    if (!usage.rowCount) {
      return res.status(429).json({ error: "Monthly API request limit reached.", monthlyLimit: apiKey.monthly_limit });
    }

    await pool.query("UPDATE api_keys SET last_used_at = NOW() WHERE id = $1", [apiKey.id]);
    req.apiKey = { ...apiKey, usage: usage.rows[0].request_count, periodStart };
    next();
  } catch (error) {
    next(error);
  }
}

async function generateLyrics(input) {
  const {
    topic,
    genre = "Pop",
    mood = "Emotional",
    language = "Uzbek",
    structure = "Verse, Chorus, Verse, Chorus, Bridge, Final Chorus",
    extra = ""
  } = input ?? {};

  if (typeof topic !== "string" || topic.trim().length < 3) {
    const error = new Error("Qo‘shiq mavzusini kamida 3 ta belgi bilan kiriting.");
    error.status = 400;
    throw error;
  }
  if (topic.length > 700 || String(extra).length > 700) {
    const error = new Error("Matn juda uzun. Qisqaroq prompt kiriting.");
    error.status = 400;
    throw error;
  }
  if (!process.env.OPENROUTER_API_KEY) {
    const error = new Error("OPENROUTER_API_KEY sozlanmagan.");
    error.status = 503;
    throw error;
  }

  const model = process.env.OPENROUTER_MODEL || "openai/gpt-4o-mini";
  const systemPrompt = [
    "You are Qoshiqer, a professional songwriter and lyricist.",
    "Write original, coherent, singable song lyrics. Do not imitate a living artist or reproduce existing lyrics.",
    "Respect the requested language. Use natural, idiomatic wording and consistent rhyme where it improves the song.",
    "Avoid filler, meaningless rhymes, awkward word choices, and explanations.",
    "Return only the song, with clear section labels. Do not add an introduction or analysis."
  ].join(" ");

  const userPrompt = [
    `Topic: ${topic.trim()}`,
    `Genre: ${genre}`,
    `Mood: ${mood}`,
    `Language: ${language}`,
    `Structure: ${structure}`,
    typeof extra === "string" && extra.trim() ? `Additional direction: ${extra.trim()}` : ""
  ].filter(Boolean).join("\n");

  const response = await fetch("https://openrouter.ai/api/v1/chat/completions", {
    method: "POST",
    headers: {
      Authorization: `Bearer ${process.env.OPENROUTER_API_KEY}`,
      "Content-Type": "application/json",
      "HTTP-Referer": process.env.APP_URL || "https://qoshiqer.up.railway.app",
      "X-Title": "Qoshiqer"
    },
    body: JSON.stringify({
      model,
      messages: [
        { role: "system", content: systemPrompt },
        { role: "user", content: userPrompt }
      ],
      temperature: 0.85,
      max_tokens: 1800
    })
  });

  const data = await response.json();
  if (!response.ok) {
    const error = new Error(data?.error?.message || "OpenRouter so‘rovi bajarilmadi.");
    error.status = response.status;
    throw error;
  }
  const lyrics = data?.choices?.[0]?.message?.content;
  if (!lyrics || typeof lyrics !== "string") {
    const error = new Error("AI bo‘sh javob qaytardi.");
    error.status = 502;
    throw error;
  }
  return { lyrics: lyrics.trim(), model: data.model || model, usage: data.usage || null };
}

app.get("/api/health", (_req, res) => {
  res.json({
    ok: true,
    service: "qoshiqer-api",
    lyricsProviderConfigured: Boolean(process.env.OPENROUTER_API_KEY),
    publicApiConfigured: Boolean(pool),
    speechServiceConfigured: Boolean(process.env.SPEECH_SERVICE_URL)
  });
});

// First-party web app endpoint.
app.post("/api/generate-lyrics", async (req, res) => {
  try {
    res.json(await generateLyrics(req.body));
  } catch (error) {
    console.error("Lyrics generation failed:", error);
    res.status(error.status || 500).json({ error: error.message || "Serverda xatolik yuz berdi." });
  }
});

// Public developer API.
app.get("/v1/models", (_req, res) => {
  res.json({
    data: [
      { id: "qoshiqer-lyrics", type: "lyrics", provider: "openrouter", available: Boolean(process.env.OPENROUTER_API_KEY) },
      { id: "gapiring-large-v2", type: "text-to-speech", language: "uz", voices: ["f1", "m1"], available: Boolean(process.env.SPEECH_SERVICE_URL) },
      { id: "ovoz-stt-v1-220m", type: "speech-to-text", language: "uz", available: Boolean(process.env.SPEECH_SERVICE_URL) }
    ]
  });
});

// Uzbek TTS: JSON input, WAV output. Model execution lives in the separate speech service.
app.post("/v1/audio/speech", requireDatabase, requireApiKey, async (req, res) => {
  const serviceUrl = process.env.SPEECH_SERVICE_URL;
  if (!serviceUrl) return res.status(503).json({ error: "Speech engine is not configured. Set SPEECH_SERVICE_URL." });
  const { input, voice = "f1", role = "assistant", manner = "warm", pace = "normal" } = req.body || {};
  if (typeof input !== "string" || !input.trim() || input.length > 12000) {
    return res.status(400).json({ error: "input must contain 1–12000 characters." });
  }
  try {
    const form = new FormData();
    form.set("text", input);
    form.set("voice", voice);
    form.set("role", role);
    form.set("manner", manner);
    form.set("pace", pace);
    const upstream = await fetch(`${serviceUrl.replace(/\/$/, "")}/tts`, { method: "POST", body: form });
    const body = Buffer.from(await upstream.arrayBuffer());
    if (!upstream.ok) return res.status(upstream.status).json({ error: body.toString("utf8") });
    res.set("Content-Type", upstream.headers.get("content-type") || "audio/wav");
    res.set("Content-Disposition", 'attachment; filename="qoshiqer-speech.wav"');
    res.send(body);
  } catch (error) {
    console.error("TTS proxy failed:", error);
    res.status(502).json({ error: "Speech engine unavailable." });
  }
});

// Uzbek STT: forwards multipart audio to the isolated speech service.
app.post("/v1/audio/transcriptions", requireDatabase, requireApiKey, async (req, res) => {
  const serviceUrl = process.env.SPEECH_SERVICE_URL;
  if (!serviceUrl) return res.status(503).json({ error: "Speech engine is not configured. Set SPEECH_SERVICE_URL." });
  try {
    const upstream = await fetch(`${serviceUrl.replace(/\/$/, "")}/stt`, {
      method: "POST",
      headers: { "Content-Type": req.headers["content-type"] },
      body: req,
      duplex: "half"
    });
    const body = await upstream.text();
    res.status(upstream.status).type(upstream.headers.get("content-type") || "application/json").send(body);
  } catch (error) {
    console.error("STT proxy failed:", error);
    res.status(502).json({ error: "Speech engine unavailable." });
  }
});

app.post("/v1/lyrics", requireDatabase, requireApiKey, async (req, res) => {
  const requestId = randomUUID();
  try {
    const result = await generateLyrics(req.body);
    res.json({
      id: requestId,
      object: "lyrics",
      created: Math.floor(Date.now() / 1000),
      data: result,
      api: { monthlyLimit: req.apiKey.monthly_limit, requestsUsed: req.apiKey.usage }
    });
  } catch (error) {
    res.status(error.status || 500).json({ id: requestId, error: { message: error.message || "Generation failed." } });
  }
});

// Create an API key. The plaintext key is returned only once.
app.post("/api/admin/keys", requireDatabase, requireAdmin, async (req, res) => {
  try {
    const name = typeof req.body?.name === "string" ? req.body.name.trim().slice(0, 100) : "";
    const monthlyLimit = Number(req.body?.monthlyLimit ?? 1000);
    if (!name) return res.status(400).json({ error: "Key name is required." });
    if (!Number.isInteger(monthlyLimit) || monthlyLimit < 1 || monthlyLimit > 1000000) {
      return res.status(400).json({ error: "monthlyLimit must be an integer from 1 to 1000000." });
    }

    const key = `qsk_live_${randomBytes(24).toString("hex")}`;
    const prefix = key.slice(0, 20);
    const result = await pool.query(
      "INSERT INTO api_keys (name, key_prefix, key_hash, monthly_limit) VALUES ($1, $2, $3, $4) RETURNING id, name, monthly_limit, created_at",
      [name, prefix, hashKey(key), monthlyLimit]
    );
    res.status(201).json({ ...result.rows[0], apiKey: key, warning: "Copy this key now. It cannot be retrieved again." });
  } catch (error) {
    console.error("API key creation failed:", error);
    res.status(500).json({ error: "Could not create API key." });
  }
});

app.get("/api/admin/keys", requireDatabase, requireAdmin, async (_req, res) => {
  const result = await pool.query(
    `SELECT k.id, k.name, k.key_prefix, k.monthly_limit, k.created_at, k.last_used_at, k.revoked_at,
      COALESCE(u.request_count, 0)::int AS requests_this_month
     FROM api_keys k
     LEFT JOIN api_key_usage u ON u.api_key_id = k.id
       AND u.period_start = date_trunc('month', CURRENT_DATE)::date
     ORDER BY k.created_at DESC LIMIT 200`
  );
  res.json({ data: result.rows });
});

app.delete("/api/admin/keys/:id", requireDatabase, requireAdmin, async (req, res) => {
  const id = Number(req.params.id);
  if (!Number.isSafeInteger(id) || id < 1) return res.status(400).json({ error: "Invalid key id." });
  const result = await pool.query(
    "UPDATE api_keys SET revoked_at = NOW() WHERE id = $1 AND revoked_at IS NULL RETURNING id",
    [id]
  );
  if (!result.rowCount) return res.status(404).json({ error: "Active API key not found." });
  res.json({ revoked: true, id });
});

// Singing is intentionally unavailable until a verified Uzbek singing model is selected.
app.post("/v1/songs", requireDatabase, requireApiKey, async (_req, res) => {
  res.status(501).json({
    error: {
      code: "singing_model_not_configured",
      message: "Uzbek singing model is not connected yet. Lyrics generation is available."
    }
  });
});

if (process.env.NODE_ENV === "production") {
  const distPath = path.join(__dirname, "dist");
  app.use(express.static(distPath));
  app.get(/.*/, (_req, res) => res.sendFile(path.join(distPath, "index.html")));
}

app.use((error, _req, res, _next) => {
  console.error("Unhandled API error:", error);
  res.status(500).json({ error: "Internal server error." });
});

async function start() {
  try {
    await initializeDatabase();
    app.listen(PORT, "0.0.0.0", () => {
      console.log(`Qoshiqer server listening on port ${PORT}`);
    });
  } catch (error) {
    console.error("Database initialization failed:", error);
    process.exit(1);
  }
}

start();
