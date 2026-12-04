import { useState } from "react";
import ModelLab from "./ModelLab.jsx";

const genres = ["Pop", "Rap", "R&B", "Rock", "Trap", "Indie", "Acoustic", "Jazz"];
const moods = ["Qayg‘uli", "Romantik", "Motivatsion", "Quvnoq", "Sokin", "G‘azabli", "Nostaljik"];
const languages = ["O‘zbekcha", "English", "Русский", "한국어", "Türkçe"];
const structures = [
  "Kuplet, Naqorat, Kuplet, Naqorat, Bridge, Final naqorat",
  "Kuplet, Naqorat, Kuplet, Naqorat",
  "Intro, Kuplet, Naqorat, Bridge, Outro",
  "Erkin struktura"
];

function Icon({ name, size = 18 }) {
  const common = { width: size, height: size, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 1.7, strokeLinecap: "round", strokeLinejoin: "round", "aria-hidden": true };
  if (name === "music") return <svg {...common}><path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/></svg>;
  if (name === "spark") return <svg {...common}><path d="m12 3 1.9 5.8L20 11l-6.1 2.2L12 19l-1.9-5.8L4 11l6.1-2.2L12 3Z"/><path d="m19 14 1.1 2.1L22 17l-1.9.9L19 20l-1.1-2.1L16 17l1.9-.9L19 14Z"/></svg>;
  if (name === "copy") return <svg {...common}><rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/></svg>;
  if (name === "refresh") return <svg {...common}><path d="M20 7v5h-5"/><path d="M4 17v-5h5"/><path d="M5.6 9A7 7 0 0 1 18 6l2 6M4 12l2 6a7 7 0 0 0 12.4-3"/></svg>;
  if (name === "arrow") return <svg {...common}><path d="M5 12h14M13 6l6 6-6 6"/></svg>;
  return null;
}

export default function App() {
  const [topic, setTopic] = useState("");
  const [genre, setGenre] = useState("Rap");
  const [mood, setMood] = useState("Qayg‘uli");
  const [language, setLanguage] = useState("O‘zbekcha");
  const [structure, setStructure] = useState(structures[0]);
  const [extra, setExtra] = useState("");
  const [lyrics, setLyrics] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  const [modelLabOpen, setModelLabOpen] = useState(false);

  async function generate() {
    if (topic.trim().length < 3 || loading) return;
    setLoading(true);
    setError("");
    setCopied(false);
    try {
      const response = await fetch("/api/generate-lyrics", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ topic, genre, mood, language, structure, extra })
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Qo‘shiq yaratib bo‘lmadi.");
      setLyrics(data.lyrics);
    } catch (err) {
      setError(err.message || "Tarmoq xatosi. Qayta urinib ko‘ring.");
    } finally {
      setLoading(false);
    }
  }

  async function copyLyrics() {
    if (!lyrics) return;
    await navigator.clipboard.writeText(lyrics);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  }

  return (
    <main className="app-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="Qoshiqer home">
          <span className="brand-mark"><Icon name="music" size={20} /></span>
          <span>qoshiqer<span className="brand-dot">.</span></span>
        </a>
        <div className="topbar-right"><button className="model-lab-trigger" onClick={() => setModelLabOpen(true)}>✳ AI MODEL LAB</button><span className="status-dot" /> AI SONGWRITER <span className="version">BETA</span></div>
      </header>

      <section className="hero">
        <div className="eyebrow"><span className="eyebrow-line" /> YOUR IDEAS, YOUR MUSIC</div>
        <h1>Ichingdagi gapni<br /><span>qo‘shiqqa aylantir.</span></h1>
        <p className="hero-copy">Bir fikr yozing. Qoshiqer unga ohangga mos so‘zlar topadi.</p>
      </section>

      <section className="workspace">
        <div className="form-panel">
          <div className="section-heading"><span className="step-number">01</span><div><h2>G‘oyangizni kiriting</h2><p>Qo‘shiq qanday bo‘lishini tasvirlang.</p></div></div>
          <label className="field-label" htmlFor="topic">QO‘SHIQ MAVZUSI</label>
          <textarea id="topic" className="topic-input" value={topic} onChange={e => setTopic(e.target.value)} placeholder="Masalan: Orzulari katta, lekin hayotda yolg‘iz kurashayotgan yigit haqida..." maxLength={700} />
          <div className="input-meta"><span>Qisqa va aniq yozing</span><span>{topic.length}/700</span></div>

          <div className="field-grid">
            <div className="field">
              <label className="field-label" htmlFor="genre">JANR</label>
              <select id="genre" value={genre} onChange={e => setGenre(e.target.value)}>{genres.map(item => <option key={item}>{item}</option>)}</select>
            </div>
            <div className="field">
              <label className="field-label" htmlFor="mood">KAYFIYAT</label>
              <select id="mood" value={mood} onChange={e => setMood(e.target.value)}>{moods.map(item => <option key={item}>{item}</option>)}</select>
            </div>
            <div className="field">
              <label className="field-label" htmlFor="language">TIL</label>
              <select id="language" value={language} onChange={e => setLanguage(e.target.value)}>{languages.map(item => <option key={item}>{item}</option>)}</select>
            </div>
            <div className="field">
              <label className="field-label" htmlFor="structure">TUZILISHI</label>
              <select id="structure" value={structure} onChange={e => setStructure(e.target.value)}>{structures.map(item => <option key={item}>{item}</option>)}</select>
            </div>
          </div>

          <label className="field-label extra-label" htmlFor="extra">QO‘SHIMCHA TALABLAR <span>IXTIYORIY</span></label>
          <input id="extra" className="extra-input" value={extra} onChange={e => setExtra(e.target.value)} placeholder="Masalan: amerikacha flow, kuchli qofiyalar..." maxLength={700} />
          <button className="generate-button" onClick={generate} disabled={loading || topic.trim().length < 3}>
            {loading ? <><span className="spinner" /> Yaratilmoqda...</> : <><Icon name="spark" /> Qo‘shiq yaratish <Icon name="arrow" /></>}
          </button>
          {error && <div className="error-message" role="alert">{error}</div>}
          <p className="privacy-note">Sizning g‘oyangiz — sizning ijodingiz. API kalit serverda xavfsiz saqlanadi.</p>
        </div>

        <div className="result-panel">
          <div className="result-top"><div className="section-heading"><span className="step-number">02</span><div><h2>Qo‘shiq matni</h2><p>AI yaratgan natija shu yerda chiqadi.</p></div></div>
            {lyrics && <button className="icon-button" onClick={copyLyrics} title="Matnni nusxalash"><Icon name="copy" /> {copied ? "Nusxalandi" : "Nusxalash"}</button>}
          </div>
          {lyrics ? <div className="lyrics-output"><pre>{lyrics}</pre><div className="result-footer"><span><span className="status-dot" /> GENERATSIYA TAYYOR</span><button onClick={generate} disabled={loading}><Icon name="refresh" size={15} /> Qayta yaratish</button></div></div> :
            <div className="empty-state"><div className="empty-icon"><Icon name="music" size={27} /></div><h3>Hali qo‘shiq yo‘q</h3><p>Chap tomonda g‘oyangizni yozing va<br />birinchi qo‘shig‘ingizni yarating.</p><span className="empty-hint"><Icon name="spark" size={14} /> MADE WITH AI</span></div>}
          <div className="voice-teaser"><div className="voice-icon"><Icon name="music" size={17} /></div><div><strong>Voice Studio</strong><span>O‘z ovozingizda qo‘shiq yaratish — keyingi bosqichda.</span></div><span className="coming-soon">COMING SOON</span></div>
        </div>
      </section>
      <footer className="footer"><span>© 2026 QOSHIQER</span><span>LOCAL AI MODEL LAB</span></footer>
      <ModelLab open={modelLabOpen} onClose={() => setModelLabOpen(false)} />
    </main>
  );
}