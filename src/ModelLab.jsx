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
  const [youtubeLinks, setYoutubeLinks] = useState("");
  const [youtubeItems, setYoutubeItems] = useState([]);
  const [selectedVideoId, setSelectedVideoId] = useState("");
  const [youtubeAudio, setYoutubeAudio] = useState(null);
  const [youtubeSubtitle, setYoutubeSubtitle] = useState(null);
  const [rightsConfirmed, setRightsConfirmed] = useState(false);
  const [musicPrompt, setMusicPrompt] = useState("Emotional Uzbek pop rap, expressive male vocal, modern piano, deep bass, cinematic strings, polished studio production");
  const [musicLyrics, setMusicLyrics] = useState("");
  const [duration, setDuration] = useState(60);
  const [selectedModel, setSelectedModel] = useState("");
  const [thinking, setThinking] = useState(false);
  const [taskId, setTaskId] = useState("");
  const [taskStatus, setTaskStatus] = useState("");
  const [audioUrl, setAudioUrl] = useState("");
  const [generationError, setGenerationError] = useState("");
  const [tensorDir, setTensorDir] = useState("");
  const [adapterName, setAdapterName] = useState("qoshiqer-uzbek-style");
  const [trainingEpochs, setTrainingEpochs] = useState(100);
  const [trainingInfo, setTrainingInfo] = useState(null);
  const [trainedModels, setTrainedModels] = useState([]);
  const [trainingBusy, setTrainingBusy] = useState(false);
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
      try { const queue = await request("/api/youtube/queue"); setYoutubeItems(queue.items || []); } catch {}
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
      try {
        const [training, trained] = await Promise.all([
          request("/api/training/status"),
          request("/api/training/models"),
        ]);
        setTrainingInfo(training);
        setTrainedModels(trained.items || []);
      } catch (trainingError) {
        setTrainingInfo({ available: false, reason: trainingError.message });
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

  async function addYoutubeLinks(e) {
    e.preventDefault();
    const urls = youtubeLinks.split(/\s+/).map((x) => x.trim()).filter(Boolean);
    if (!urls.length) { setError("YouTube linklarini kiriting."); return; }
    if (!rightsConfirmed) { setError("Faqat foydalanish huquqingiz bor kontentni qo‘shishingizni tasdiqlang."); return; }
    setBusy(true); setError(""); setNotice("");
    try {
      const data = await request("/api/youtube/queue", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ urls, rights_confirmed: true }),
      });
      setYoutubeItems((old) => [...data.items, ...old.filter((x) => !data.items.some((n) => n.video_id === x.video_id))]);
      setYoutubeLinks("");
      setNotice(data.note);
      if (data.items[0]) setSelectedVideoId(data.items[0].video_id);
    } catch (e) { setError(e.message || "YouTube linklari navbatga qo‘shilmadi."); }
    finally { setBusy(false); }
  }

  async function attachYoutubeAssets(e) {
    e.preventDefault();
    if (!selectedVideoId || !youtubeAudio || !youtubeSubtitle) {
      setError("Tanlangan video uchun audio va SRT/VTT/TXT subtitle faylini tanlang.");
      return;
    }
    setBusy(true); setError(""); setNotice("");
    try {
      const form = new FormData();
      form.append("audio", youtubeAudio);
      form.append("subtitle", youtubeSubtitle);
      const data = await request("/api/youtube/items/" + encodeURIComponent(selectedVideoId) + "/assets", { method: "POST", body: form });
      setYoutubeItems((old) => old.map((item) => item.video_id === selectedVideoId ? data.item : item));
      setDatasets((old) => [data.dataset, ...old.filter((item) => item.id !== data.dataset.id)]);
      setYoutubeAudio(null); setYoutubeSubtitle(null);
      const a = document.getElementById("ql-youtube-audio");
      const s = document.getElementById("ql-youtube-subtitle");
      if (a) a.value = "";
      if (s) s.value = "";
      setNotice("Audio va subtitle juftlandi, dataset MacBook'ga saqlandi.");
    } catch (e) { setError(e.message || "Video materiallari biriktirilmadi."); }
    finally { setBusy(false); }
  }

  async function startTraining(e) {
    e.preventDefault();
    if (!tensorDir.trim()) { setError("ACE-Step tensor papkasining to‘liq manzilini kiriting."); return; }
    setTrainingBusy(true); setError(""); setNotice("");
    try {
      const result = await request("/api/training/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tensor_dir: tensorDir, adapter_name: adapterName, epochs: Number(trainingEpochs), rank: 64, alpha: 128, learning_rate: 0.0001, batch_size: 1, gradient_accumulation: 4, save_every_n_epochs: 5 }),
      });
      setNotice("ACE-Step LoRA training boshlandi: " + result.adapter_name);
      const status = await request("/api/training/status");
      setTrainingInfo(status);
    } catch (e) { setError(e.message || "Training boshlanmadi."); }
    finally { setTrainingBusy(false); }
  }

  async function stopTraining() {
    setTrainingBusy(true);
    try {
      await request("/api/training/stop", { method: "POST" });
      setNotice("Trainingni to‘xtatish so‘rovi yuborildi.");
      setTrainingInfo(await request("/api/training/status"));
    } catch (e) { setError(e.message || "Training to‘xtatilmadi."); }
    finally { setTrainingBusy(false); }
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
    if (!open || !health) return undefined;
    let active = true;
    const refreshTrainingState = async () => {
      try {
        const [status, modelsResult] = await Promise.all([
          request("/api/training/status"),
          request("/api/training/models"),
        ]);
        if (active) {
          setTrainingInfo(status);
          setTrainedModels(modelsResult.items || []);
        }
      } catch {}
    };
    refreshTrainingState();
    const timer = setInterval(refreshTrainingState, 7000);
    return () => { active = false; clearInterval(timer); };
  }, [open, health, base]);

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
            <div className="ql-warning">{modelReady ? "Musiqa engine ulandi." : "ACE-Step API offline. MacBook terminalida setup va launch skriptlarini bajaring."} Training uchun avval ACE-Step rasmiy preprocessing jarayonida .pt tensorlar tayyorlangan bo‘lishi kerak.</div>
            <form onSubmit={startTraining}>
              <label>Preprocessed tensor papkasi (MacBook yo‘li)<input value={tensorDir} onChange={(e) => setTensorDir(e.target.value)} placeholder="/Users/you/ACE-Step-1.5/my_tensors" /></label>
              <label>Model nomi<input value={adapterName} onChange={(e) => setAdapterName(e.target.value)} pattern="[a-zA-Z0-9_-]+" required /></label>
              <label>Epochs<input type="number" min="1" max="2000" value={trainingEpochs} onChange={(e) => setTrainingEpochs(e.target.value)} /></label>
              <button className="ql-primary" disabled={!modelReady || trainingBusy || !tensorDir.trim()}>LoRA training boshlash</button>
              <button type="button" className="ql-secondary" onClick={stopTraining} disabled={trainingBusy}>Trainingni to‘xtatish</button>
            </form>
            <div className="ql-model-row"><span>Training API</span><b>{trainingInfo?.available ? "Connected" : "Tekshirilmagan"}</b></div>
            {trainingInfo?.reason && <small>{trainingInfo.reason}</small>}
            <div className="ql-trained-list">{trainedModels.map((model) => <div className="ql-model-row" key={model.name}><span>{model.name}</span><a href={base + "/api/training/export/" + encodeURIComponent(model.name)} target="_blank" rel="noreferrer">ZIP eksport</a></div>)}</div>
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
        <section className="ql-card ql-youtube">
          <div className="ql-card-icon">▶</div><h3>YouTube linklar navbati</h3>
          <p>Ko‘p linkni bir martada joylang. Faqat o‘zingizga tegishli yoki audio va trening uchun yozma ruxsatingiz bor videolardan foydalaning.</p>
          <form onSubmit={addYoutubeLinks}>
            <label>YouTube URL’lar — har birini yangi qatordan kiriting<textarea rows={5} value={youtubeLinks} onChange={(e) => setYoutubeLinks(e.target.value)} placeholder={"https://www.youtube.com/watch?v=XXXXXXXXXXX\\nhttps://youtu.be/YYYYYYYYYYY"}/></label>
            <label className="ql-check"><input type="checkbox" checked={rightsConfirmed} onChange={(e) => setRightsConfirmed(e.target.checked)}/> Men ushbu videolarning audiosi va matnidan dataset/training uchun foydalanish huquqiga egaman.</label>
            <button className="ql-primary" disabled={busy || !health || !rightsConfirmed}>Linklarni navbatga qo‘shish</button>
          </form>
          <div className="ql-youtube-note">Muhim: YouTube URL’ning o‘zi audio/subtitle’ni qonuniy yuklab olish huquqini bermaydi. Shu sababli bu importer videoni avtomatik ko‘chirmaydi. O‘zingizga tegishli video uchun YouTube Studio/Google Takeout’dan olgan audio va subtitle fayllarini quyida biriktiring.</div>
          <form onSubmit={attachYoutubeAssets}>
            <label>Navbatdagi video<select value={selectedVideoId} onChange={(e) => setSelectedVideoId(e.target.value)}><option value="">Videoni tanlang</option>{youtubeItems.map((item) => <option key={item.video_id} value={item.video_id}>{item.video_id} · {item.status === "dataset_ready" ? "Tayyor" : "Fayllar kutilmoqda"}</option>)}</select></label>
            <div className="ql-generate-options">
              <label>Audio (MP3/WAV)<input id="ql-youtube-audio" type="file" accept=".wav,.mp3,.flac,.m4a,.ogg,audio/*" onChange={(e) => setYoutubeAudio(e.target.files?.[0] || null)}/></label>
              <label>Subtitle (SRT/VTT/TXT)<input id="ql-youtube-subtitle" type="file" accept=".srt,.vtt,.txt,text/plain" onChange={(e) => setYoutubeSubtitle(e.target.files?.[0] || null)}/></label>
            </div>
            <button className="ql-primary" disabled={busy || !health || !selectedVideoId || !youtubeAudio || !youtubeSubtitle}>Audio + subtitle’ni datasetga qo‘shish</button>
          </form>
          <div className="ql-youtube-list">{youtubeItems.length ? youtubeItems.map((item) => <button type="button" key={item.video_id} className={selectedVideoId === item.video_id ? "ql-youtube-item selected" : "ql-youtube-item"} onClick={() => setSelectedVideoId(item.video_id)}><span>{item.video_id}</span><b>{item.status === "dataset_ready" ? "DATASET TAYYOR" : "FAYL KUTILMOQDA"}</b></button>) : <div className="ql-empty">Hali YouTube link navbati bo‘sh.</div>}</div>
        </section>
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
