import "dotenv/config";
import express from "express";
import path from "node:path";
import { fileURLToPath } from "node:url";

const app = express();
const PORT = process.env.PORT || 3001;
const __dirname = path.dirname(fileURLToPath(import.meta.url));

app.use(express.json({ limit: "1mb" }));

app.get("/api/health", (_req, res) => {
  res.json({
    ok: true,
    service: "qoshiqer-api",
    lyricsProviderConfigured: Boolean(process.env.OPENROUTER_API_KEY),
    voiceEngineConfigured: Boolean(process.env.VOICE_ENGINE_URL)
  });
});

app.post("/api/generate-lyrics", async (req, res) => {
  try {
    const {
      topic,
      genre = "Pop",
      mood = "Emotional",
      language = "Uzbek",
      structure = "Verse, Chorus, Verse, Chorus, Bridge, Final Chorus",
      extra = ""
    } = req.body ?? {};

    if (typeof topic !== "string" || topic.trim().length < 3) {
      return res.status(400).json({ error: "Qo‘shiq mavzusini kamida 3 ta belgi bilan kiriting." });
    }
    if (topic.length > 700 || String(extra).length > 700) {
      return res.status(400).json({ error: "Matn juda uzun. Qisqaroq prompt kiriting." });
    }
    if (!process.env.OPENROUTER_API_KEY) {
      return res.status(503).json({ error: "OPENROUTER_API_KEY Railway Variables bo‘limida sozlanmagan." });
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
      extra.trim() ? `Additional direction: ${extra.trim()}` : ""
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
      const message = data?.error?.message || "OpenRouter so‘rovi bajarilmadi.";
      return res.status(response.status).json({ error: message });
    }

    const lyrics = data?.choices?.[0]?.message?.content;
    if (!lyrics || typeof lyrics !== "string") {
      return res.status(502).json({ error: "AI bo‘sh javob qaytardi. Qayta urinib ko‘ring." });
    }

    res.json({
      lyrics: lyrics.trim(),
      model: data.model || model,
      usage: data.usage || null
    });
  } catch (error) {
    console.error("Lyrics generation failed:", error);
    res.status(500).json({ error: "Serverda xatolik yuz berdi. Keyinroq qayta urinib ko‘ring." });
  }
});

// Voice generation adapter: the actual singing model will be connected later.
// Keep the model behind a separate service so it can be changed without rewriting the app.
app.post("/api/generate-song", async (_req, res) => {
  if (!process.env.VOICE_ENGINE_URL) {
    return res.status(501).json({
      error: "Singing voice modeli hali ulanmagan. Model tanlangach VOICE_ENGINE_URL orqali ulanadi."
    });
  }
  return res.status(501).json({
    error: "Voice engine manzili mavjud, lekin uning API kontrakti hali sozlanmagan."
  });
});

if (process.env.NODE_ENV === "production") {
  const distPath = path.join(__dirname, "dist");
  app.use(express.static(distPath));
  app.get(/.*/, (_req, res) => res.sendFile(path.join(distPath, "index.html")));
}

app.listen(PORT, "0.0.0.0", () => {
  console.log(`Qoshiqer server listening on port ${PORT}`);
});