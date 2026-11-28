import { useRef, useState } from 'react';
import { ArrowRight, AudioLines, ChevronDown, FileUp, Code2, Loader2, Mic2, Share2, Sparkles, Wand2, Zap } from 'lucide-react';
import './landing.css';

const SAMPLES = [
  { file: 'pitch-deck.pptx', title: 'Startup Pitch', text: 'Seed-round pitch: problem, solution, traction chart, team and the ask.', tag: 'Confident', tone: 'rose' },
  { file: 'lecture.pptx', title: 'Physics Lecture', text: "Newton's three laws with everyday examples and a quick recap quiz.", tag: 'Friendly teacher', tone: 'violet' },
  { file: 'quarterly-review.pptx', title: 'Quarterly Review', text: 'Revenue, margins, regional wins and next-quarter priorities.', tag: 'Executive', tone: 'amber' },
  { file: 'product-demo.pptx', title: 'Product Demo', text: 'A walkthrough of a new app: onboarding, key features and pricing.', tag: 'Upbeat', tone: 'green' },
];

const STEPS = [
  { icon: FileUp, title: 'Drop your deck', text: 'Slides, titles and speaker notes are pulled out of your .pptx in seconds.' },
  { icon: Wand2, title: 'Scripts, written for you', text: 'An LLM turns each slide into a natural 30–40 second narration that flows from the last.' },
  { icon: AudioLines, title: 'Free AI voice', text: 'Kokoro, an open-source voice, runs right in your browser. No keys, no per-minute fees.' },
  { icon: Share2, title: 'Share a link', text: 'Send a view-only link that plays your slides with narration, start to finish.' },
];

export default function CustomLandingPage({ onGetStarted, onUpload, loading, error }) {
  const input = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [sampleLoading, setSampleLoading] = useState('');

  const pick = (f) => f && f.name.toLowerCase().endsWith('.pptx') && onUpload(f);

  const openSample = async (s) => {
    setSampleLoading(s.file);
    try {
      const blob = await fetch(`/samples/${s.file}`).then((r) => r.blob());
      await onUpload(new File([blob], s.file, { type: blob.type }));
    } finally {
      setSampleLoading('');
    }
  };

  return (
    <div className="lx">
      <nav className="lx-nav">
        <a className="lx-brand" href="/">
          <span className="lx-mark" aria-hidden="true"><Mic2 size={16} /></span>
          <span>slidesync<span className="lx-dot">.ai</span></span>
        </a>
        <div className="lx-links">
          <a href="#how">How it works</a>
          <a href="#samples">Samples</a>
          <a href="https://github.com/Saisinare/Slidesync.ai" target="_blank" rel="noreferrer">GitHub</a>
        </div>
        <button className="lx-btn lx-btn-orange" onClick={onGetStarted}>Dashboard</button>
      </nav>

      <header className="lx-hero">
        <div className="lx-horizon" aria-hidden="true" />
        <a className="lx-pill" href="#how">
          <Sparkles size={14} className="lx-pill-icon" />
          Free AI voice: Kokoro now runs right in your browser
          <ArrowRight size={14} />
        </a>
        <h1>
          Narrate your slides <span className="lx-grad">in minutes</span>
          <Zap className="lx-bolt" size={44} strokeWidth={1.6} />
        </h1>
        <p className="lx-sub">Go from a silent PowerPoint to a narrated, shareable talk by dropping in one file.</p>

        <div
          className={`lx-drop ${dragging ? 'is-drag' : ''}`}
          onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => { e.preventDefault(); setDragging(false); pick(e.dataTransfer.files[0]); }}
          onClick={() => !loading && input.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && input.current?.click()}
          aria-label="Upload a PowerPoint file"
        >
          <input ref={input} type="file" accept=".pptx" hidden onChange={(e) => pick(e.target.files?.[0])} />
          <p className="lx-drop-text">{loading ? 'Reading your slides…' : 'Drop a .pptx here, or click to choose a file…'}</p>
          <div className="lx-drop-bar">
            <span className="lx-chip lx-chip-icon"><FileUp size={16} /></span>
            <span className="lx-chip"><AudioLines size={15} /> Voice: Heart <ChevronDown size={14} /></span>
            <span className="lx-chip lx-chip-muted">Up to 40 slides · 15 MB</span>
            <button className="lx-btn lx-btn-orange lx-go" disabled={loading} onClick={(e) => { e.stopPropagation(); input.current?.click(); }}>
              {loading ? <><Loader2 size={16} className="lx-spin" /> Working</> : <>Narrate it <ArrowRight size={16} /></>}
            </button>
          </div>
        </div>
        {error && <p className="lx-error" role="alert">{error}</p>}
      </header>

      <section className="lx-section" id="samples">
        <p className="lx-kicker"><Sparkles size={16} /> No deck handy? Try a sample</p>
        <div className="lx-samples">
          {SAMPLES.map((s) => (
            <button key={s.file} className={`lx-sample tone-${s.tone}`} onClick={() => openSample(s)} disabled={loading}>
              <b>{s.title}</b>
              <span>{s.text}</span>
              <em>{sampleLoading === s.file ? 'Opening…' : `● ${s.tag}`}</em>
            </button>
          ))}
        </div>
      </section>

      <section className="lx-section" id="how">
        <div className="lx-head">
          <div>
            <h2>How it works</h2>
            <p>Four steps from a silent deck to a talk you can send to anyone.</p>
          </div>
          <button className="lx-link" onClick={onGetStarted}>Open dashboard <ArrowRight size={16} /></button>
        </div>
        <div className="lx-steps">
          {STEPS.map(({ icon: Icon, title, text }, i) => (
            <div className="lx-step" key={title}>
              <span className="lx-step-n">0{i + 1}</span>
              <span className="lx-step-icon"><Icon size={20} /></span>
              <h3>{title}</h3>
              <p>{text}</p>
            </div>
          ))}
        </div>
      </section>

      <footer className="lx-foot">
        <span className="lx-brand small"><span className="lx-mark" aria-hidden="true"><Mic2 size={13} /></span><span>slidesync<span className="lx-dot">.ai</span></span></span>
        <span>Kokoro-82M voice · Groq scripts · open source</span>
        <a href="https://github.com/Saisinare/Slidesync.ai" target="_blank" rel="noreferrer"><Code2 size={16} /> GitHub</a>
      </footer>
    </div>
  );
}
