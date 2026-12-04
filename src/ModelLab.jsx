import { useEffect, useMemo, useState } from "react";
import "./model-lab.css";

const DEFAULT_API = "http://127.0.0.1:8765";

export default function ModelLab({ open, onClose }) {
  const [apiUrl, setApiUrl] = useState(() => localStorage.getItem("qoshiqer-local-api") || DEFAULT_API);
  const [health, setHealth] = useState(null);
  const [datasets, setDatasets] = useState([]);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [datasetName, setDatasetName] = useState("");
  const [audio, setAudio] = useState(null);
  const [lyrics, setLyrics] = useState("");
  const base = useMemo(() => apiUrl.trim().replace(/\/$/, ""), [apiUrl]);

  async function request(path, options = {}) {
    const response = await fetch(base + path, options);
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || data.error || "Local API so‘rovi bajarilmadi.");
    return data;
  }

  async function refresh() {
    setBusy(true); setError(""); setNotice("");
    try {
      localStorage.setItem("qoshiqer-local-api", base);
      const [h, d] = await Promise.all([request("/api/health"), request("/api/datasets")]);
      setHealth(h); setDatasets(d.items || []);
      setNotice("MacBook local API bilan aloqa o‘rnatildi.");
    } catch (e) {
      setHealth(null); setError(e.message || "Local API topilmadi.");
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
      setNotice("Dataset yozuvi MacBook'ga saqlandi.");
    } catch (e) { setError(e.message || "Dataset yuklanmadi."); }
    finally { setBusy(false); }
  }

  if (!open) return null;
  return (
    <div className="ql-backdrop" role="presentation" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <section className="ql-modal" role="dialog" aria-modal="true" aria-labelledby="ql-title">
        <header className="ql-header">
          <div><div className="ql-kicker">QOSHIQER / LOCAL AI</div><h2 id="ql-title">AI Model Lab</h2><p>Dataset va model jarayonlari bevosita MacBook'ingizda.</p></div>
          <button className="ql-close" onClick={onClose} aria-label="Yopish">×</button>
        </header>
        <div className="ql-connection">
          <div className="ql-connection-title"><span className={health ? "ql-led online" : "ql-led"} /> <strong>{health ? "MacBook ulandi" : "Local API ulanmagan"}</strong></div>
          <div className="ql-api-row"><input value={apiUrl} onChange={(e) => setApiUrl(e.target.value)} aria-label="Local API URL" placeholder={DEFAULT_API}/><button onClick={refresh} disabled={busy}>{busy ? "Tekshirilmoqda…" : "Ulash"}</button></div>
          {health && <div className="ql-meta">Platforma: {health.platform} · Qurilma: {health.device} · MPS: {health.mps_available ? "mavjud" : "mavjud emas"}</div>}
        </div>
        <div className="ql-stats">
          <div><span>Datasetlar</span><b>{datasets.length}</b></div>
          <div><span>Training jobs</span><b>{health?.training_jobs ?? "—"}</b></div>
          <div><span>Hisoblash</span><b>{health?.device || "Offline"}</b></div>
        </div>
        <div className="ql-grid">
          <form className="ql-card" onSubmit={uploadDataset}>
            <div className="ql-card-icon">↥</div><h3>Dataset qo‘shish</h3><p>O‘zingizga tegishli audio va unga mos lyrics faylini birga saqlang.</p>
            <label>Dataset nomi<input value={datasetName} onChange={(e) => setDatasetName(e.target.value)} placeholder="Uzbek rap sample 01"/></label>
            <label>Audio fayl<input id="ql-audio" type="file" accept=".wav,.mp3,.flac,.m4a,.ogg,audio/*" onChange={(e) => setAudio(e.target.files?.[0] || null)} /></label>
            <label>Lyrics<textarea value={lyrics} onChange={(e) => setLyrics(e.target.value)} placeholder="Audio ichidagi kuylangan matn…" rows={4}/></label>
            <button className="ql-primary" disabled={busy || !health}>Datasetni MacBook'ga saqlash</button>
          </form>
          <div className="ql-card ql-training">
            <div className="ql-card-icon">✳</div><h3>Model training</h3><p>Keyingi qadam: ACE-Step bazaviy modelini M1/MPS bilan mosligini tekshirish, so‘ng LoRA treningini ulash.</p>
            <div className="ql-model-row"><span>Base model</span><b>ACE-Step</b></div>
            <div className="ql-model-row"><span>Training</span><b>LoRA · MPS tekshiruvi kerak</b></div>
            <div className="ql-warning">Training hozircha yoqilmagan. M1 16 GB xotirada model yuklanishi va trening imkoniyati alohida sinovdan o‘tkaziladi.</div>
            <button className="ql-secondary" disabled>Training engine hali sozlanmagan</button>
          </div>
        </div>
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
