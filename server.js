import "dotenv/config";
import express from "express";

const app = express();
const PORT = Number(process.env.PORT || 3001);
const SPEECH_SERVICE_URL = (process.env.SPEECH_SERVICE_URL || "").replace(/\/$/, "");

app.use(express.json({ limit: "1mb" }));

async function forward(req, res, path, method = req.method) {
  if (!SPEECH_SERVICE_URL) {
    return res.status(503).json({
      error: "Voice engine is not connected. Deploy speech-service and set SPEECH_SERVICE_URL."
    });
  }

  try {
    const upstream = await fetch(`${SPEECH_SERVICE_URL}${path}`, {
      method,
      headers: method === "POST" ? { "Content-Type": "application/json" } : undefined,
      body: method === "POST" ? JSON.stringify(req.body || {}) : undefined,
    });

    const contentType = upstream.headers.get("content-type") || "application/json";
    const payload = Buffer.from(await upstream.arrayBuffer());
    res.status(upstream.status);
    res.set("Content-Type", contentType);
    const disposition = upstream.headers.get("content-disposition");
    if (disposition) res.set("Content-Disposition", disposition);
    return res.send(payload);
  } catch (error) {
    console.error("Voice service request failed:", error);
    return res.status(502).json({ error: "Voice engine is unavailable." });
  }
}

app.get("/", (_req, res) => {
  res.json({
    name: "Qoshiqer Voice API",
    status: "online",
    endpoints: {
      speech: "POST /v1/audio/speech",
      models: "GET /v1/models",
      health: "GET /health",
    },
  });
});

app.get("/health", (req, res) => forward(req, res, "/health", "GET"));
app.get("/v1/models", (req, res) => forward(req, res, "/v1/models", "GET"));
app.post("/v1/audio/speech", (req, res) => forward(req, res, "/v1/audio/speech", "POST"));

app.listen(PORT, "0.0.0.0", () => {
  console.log(`Qoshiqer Voice API gateway listening on port ${PORT}`);
});
