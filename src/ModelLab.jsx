import { useEffect, useMemo, useState } from "react";
import "./model-lab.css";

const DEFAULT_API = "http://127.0.0.1:8765";

export default function ModelLab({ open, onClose }) {
  const [apiUrl, setApiUrl] = useState(() => localStorage.getItem("qoshiqer-local-api") || DEFAULT_API);
  const [health, setHealth] = useState(null);
  const [datasets, setDatasets] = useState([]);
  const [models, setModels] = useState([]);
  const [modelReady, setModelReady] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [datasetName, setDatasetName] = useState("");
  const [audio, setAudio] = useState(null);
  const [lyrics, setLyrics] = useState("");
  const [musicPrompt, setMusicPrompt] = useState("Emotional Uzbek pop rap, expressive male vocal, modern piano, deep bass, cinematic strings, polished studio production");
  const [musicLyrics, setMusicLyrics] = useState("");
  const [duration, setDuration] = useState(60);
  const [selectedModel, setSelectedModel] = useState("");
  const [thinking, setThinking] = useState(false);
  const [taskId, setTaskId] = useState("");
  const [taskStatus, setTaskStatus] = useState("");
  const [audioUrl, setAudioUrl] = useState("");
  const [generationError, setGenerationError] = useState("");
  const base = useMemo(() => apiUrl.trim().replace(/\/$/, ""), [apiUrl]);

  async function request(path, options = {}) {
    let response;
    try {
      response = await fetch(base + path, options);
    } catch (cause) {
      const error = new Error(
        "Brauzer MacBook Local API'ga ulanishni blokladi. Chrome'da Railway sayti uchun Site settings → Local network access → Allow ni yoqing. So‘ng qayta tekshiring."
      );
      error.cause = cause;
      throw error;
    }
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || data.error || `Local API HTTP ${response.status}`);
    return data;
  }

  async function refresh() {
    setBusy(true); setError(""); setNotice("");
    try {
      localStorage.setItem("qoshiqer-local-api", base);
      const h = await request("/api/health");
      setHealth(h);
      const [dResult, mResult] = await Promise.allSettled([
        request("/api/datasets"),
        request("/api/models"),
      ]);
      if (dResult.status === "fulfilled") setDatasets(dResult.value.items || []);
      if (mResult.status === "fulfilled") {
        const m = mResult.value;
        setModels(m.items || []);
        setModelReady(Boolean(m.online && m.installed));
        if (m.default_model) setSelectedModel(m.default_model);
        setNotice(m.online ? "MacBook va ACE-Step musiqa engine ulandi." : "MacBook ulandi. ACE-Step hali ishga tushmagan.");
      } else {
        setModelReady(false);
        setNotice("MacBook Local API ulandi. ACE-Step holatini olishda xatolik: " + mResult.reason.message);
      }
      if (dResult.status === "rejected") {
        setError("Local API health ishladi, ammo dataset ro‘yxatini olishda xatolik: " + dResult.reason.message);
      }
    } catch (e) {
      setHealth(null); setModelReady(false);
      setError(e.message || "Local API topilmadi.");
    } finally { setBusy(false); }
  }

  useEffect(() => { if (open) refresh(); }, [open]);

  async function uploadDataset(e) {
    e.preventDefault();
    if (!audio || !lyrics.trim()) { setError("Audio va lyrics faylini kiriting."); return; }
    setBusy(true); setError(""); setNotice("");
    try {
      const form = new FormData();
      form.append("audio", audio);
      form.append("lyrics", lyrics);
      form.append("name", datasetName || audio.name.replace(/\.[^.]+$/, ""));
      const data = await request("/api/datasets", { method: "POST", body: form });
      setDatasets((old) => [data.item, ...old]);
      setAudio(null); setLyrics(""); setDatasetName("");
      const input = document.getElementById("ql-audio");
      if (input) input.value = "";
      setNotice("Dataset MacBook'ga saqlandi.");
    } catch (e) { setError(e.message || "Dataset yuklanmadi."); }
    finally { setBusy(false); }
  }

  async function generateMusic(e) {
    e.preventDefault();
    setGenerationError(""); setAudioUrl(""); setTaskId(""); setTaskStatus("submitting");
    try {
      const data = await request("/api/music/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          prompt: musicPrompt,
          lyrics: musicLyrics,
          vocal_language: "uz",
          audio_duration: Number(duration),
          audio_format: "mp3",
          model: selectedModel || undefined,
          inference_steps: 8,
          thinking,
        }),
      });
      setTaskId(data.task_id);
      setTaskStatus("running");
    } catch (e) {
      setTaskStatus("failed");
      setGenerationError(e.message || "Musiqa yaratish boshlanmadi.");
    }
  }

  useEffect(() => {
    if (!taskId || taskStatus === "succeeded" || taskStatus === "failed") return undefined;
    let active = true;
    let checking = false;
    const poll = async () => {
      if (checking || !active) return;
      checking = true;
      try {
        const result = await request("/api/music/tasks/" + encodeURIComponent(taskId));
        if (!active) return;
        if (result.status === "succeeded") {
          setAudioUrl(base + result.audio_url);
          setTaskStatus("succeeded");
        } else if (result.status === "failed") {
          setTaskStatus("failed");
          setGenerationError(result.error || "ACE-Step generation failed.");
        } else {
          setTaskStatus("running");
        }
      } catch (e) {
        if (active) {
          setTaskStatus("failed");
          setGenerationError(e.message || "Generation holatini tekshirib bo‘lmadi.");
        }
      } finally { checking = false; }
    };
    poll();
    const timer = setInterval(poll, 4000);
    return () => { active = false; clearInterval(timer); };
  }, [taskId, taskStatus, base]);

  if (!open) return null;
  return (
    <div className="ql-backdrop" role="presentation" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <section className="ql-modal" role="dialog" aria-modal="true" aria-labelledby="ql-title">
        <header className="ql-header">
          <div><div className="ql-kicker">QOSHIQER / LOCAL AI</div><h2 id="ql-title">AI Model Lab</h2><p>Dataset, model va musiqa generatsiyasi MacBook'ingizda ishlaydi.</p></div>
          <button className="ql-close" onClick={onClose} aria-label="Yopish">×</button>
        </header>
        <div className="ql-connection">
          <div className="ql-connection-title"><span className={health ? "ql-led online" : "ql-led"} /> <strong>{health ? "MacBook ulandi" : "Local API ulanmagan"}</strong><button className="ql-refresh" onClick={refresh} disabled={busy}>{busy ? "…" : "Tekshirish"}</button></div>
          <div className="ql-api-row"><input value={apiUrl} onChange={(e) => setApiUrl(e.target.value)} aria-label="Local API URL" placeholder={DEFAULT_API}/><button onClick={refresh} disabled={busy}>{busy ? "Tekshirilmoqda…" : "Ulash"}</button></div>
          {health && <div className="ql-meta">Platforma: {health.platform} · Qurilma: {health.device} · MPS: {health.mps_available ? "mavjud" : "mavjud emas"}</div>}
        </div>
        <div className="ql-stats">
          <div><span>Datasetlar</span><b>{datasets.length}</b></div>
          <div><span>ACE-Step</span><b>{modelReady ? "Online" : "Offline"}</b></div>
          <div><span>Hisoblash</span><b>{health?.device || "Offline"}</b></div>
        </div>
        <div className="ql-grid">
          <form className="ql-card" onSubmit={uploadDataset}>
            <div className="ql-card-icon">↥</div><h3>Dataset qo‘shish</h3><p>O‘zingizga tegishli audio va unga mos lyrics faylini saqlang.</p>
            <label>Dataset nomi<input value={datasetName} onChange={(e) => setDatasetName(e.target.value)} placeholder="Uzbek rap sample 01"/></label>
            <label>Audio fayl<input id="ql-audio" type="file" accept=".wav,.mp3,.flac,.m4a,.ogg,audio/*" onChange={(e) => setAudio(e.target.files?.[0] || null)} /></label>
            <label>Lyrics<textarea value={lyrics} onChange={(e) => setLyrics(e.target.value)} placeholder="Audio ichidagi kuylangan matn…" rows={4}/></label>
            <button className="ql-primary" disabled={busy || !health}>Datasetni MacBook'ga saqlash</button>
          </form>
          <div className="ql-card ql-training">
            <div className="ql-card-icon">✳</div><h3>Model va training</h3><p>ACE-Step 1.5 alohida local engine sifatida ulanadi. Birinchi ishga tushishda model fayllari yuklanadi.</p>
            <div className="ql-model-row"><span>Music model</span><b>ACE-Step 1.5</b></div>
            <div className="ql-model-row"><span>Backend</span><b>Apple Silicon · MLX</b></div>
            <div className="ql-model-row"><span>Available models</span><b>{models.length || "—"}</b></div>
            <div className="ql-warning">{modelReady ? "Musiqa engine tayyor. Kichik test generatsiyasidan boshlang." : "ACE-Step API offline. MacBook terminalida setup va launch skriptlarini bajaring."} LoRA training hozircha ulanmagan.</div>
            <button className="ql-secondary" onClick={() => window.open("https://github.com/UZBLEADERRR/qoshiqer/tree/local-ai-model-lab/local_engine", "_blank", "noopener,noreferrer")}>Local engine qo‘llanmasi</button>
          </div>
        </div>
        <form className="ql-card ql-generate" onSubmit={generateMusic}>
          <div className="ql-card-icon">♫</div><h3>AI Music Generation</h3><p>Prompt va lyrics kiriting. Birinchi sinov uchun 30–60 soniya tanlang.</p>
          <label>Musiqa tavsifi / Style<textarea value={musicPrompt} onChange={(e) => setMusicPrompt(e.target.value)} rows={3} required placeholder="Genre, instruments, mood, vocal style…"/></label>
          <label>Lyrics<textarea value={musicLyrics} onChange={(e) => setMusicLyrics(e.target.value)} rows={6} required placeholder="[Verse 1]&#10;Qo‘shiq matnini shu yerga kiriting…"/></label>
          <div className="ql-generate-options">
            <label>Davomiyligi<select value={duration} onChange={(e) => setDuration(e.target.value)}><option value={30}>30 soniya</option><option value={60}>60 soniya</option><option value={90}>90 soniya</option><option value={120}>120 soniya</option></select></label>
            <label>Model<select value={selectedModel} onChange={(e) => setSelectedModel(e.target.value)} disabled={!models.length}><option value="">Default model</option>{models.map((item) => <option key={item.name} value={item.name}>{item.name}</option>)}</select></label>
          </div>
          <label className="ql-check"><input type="checkbox" checked={thinking} onChange={(e) => setThinking(e.target.checked)}/> LM thinking mode (ko‘proq xotira talab qilishi mumkin)</label>
          <button className="ql-primary" disabled={!modelReady || !musicLyrics.trim() || !musicPrompt.trim() || ["submitting", "running"].includes(taskStatus)}>{taskStatus === "running" || taskStatus === "submitting" ? "Qo‘shiq yaratilmoqda…" : "Qo‘shiq yaratish"}</button>
          {taskStatus === "running" && <div className="ql-progress">ACE-Step ishlayapti. Bu jarayon bir necha daqiqa davom etishi mumkin. Sahifani yopmang.</div>}
          {generationError && <div className="ql-error">{generationError}</div>}
          {audioUrl && <div className="ql-audio-result"><b>Generation tayyor</b><audio controls src={audioUrl}/><a href={audioUrl} download>MP3 yuklab olish</a></div>}
        </form>
        <div className="ql-datasets"><div className="ql-list-head"><h3>Saqlangan datasetlar</h3><span>{datasets.length} ta</span></div>
          {datasets.length ? datasets.map((item) => <div className="ql-dataset" key={item.id}><span className="ql-file">♫</span><div><b>{item.name}</b><small>{item.audio_filename} · {new Date(item.created_at).toLocaleString()}</small></div><span className="ql-saved">LOCAL</span></div>) : <div className="ql-empty">Hozircha dataset yo‘q. Birinchi audio va lyrics juftligini qo‘shing.</div>}
        </div>
        {notice && <div className="ql-notice">{notice}</div>}
        {error && <div className="ql-error">{error}</div>}
        <footer className="ql-footer"><span>LOCAL-FIRST · AUDIO MACBOOK'DAN TASHQARIGA YUBORILMAYDI</span><button onClick={onClose}>Yopish</button></footer>
      </section>
    </div>
  );
}
