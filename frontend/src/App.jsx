import { useEffect, useRef, useState } from 'react'
import { api } from './api.js'
import Admin from './Admin.jsx'

const SUGGESTIONS = [
  'How much is the home office stipend?',
  'How many days can I work remotely?',
  'What are the core working hours?',
  'Who do I contact about a security incident?',
]

function highlight(text, terms) {
  const ts = (terms || []).filter((t) => t.length >= 3)
  if (!ts.length) return text
  const esc = ts.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')
  const re = new RegExp('(?<![\\p{L}\\d])((?:' + esc + ')[\\p{L}\\d]*)', 'giu')
  return text.split(re).map((part, i) => (i % 2 ? <mark key={i}>{part}</mark> : part))
}

function Answer({ text, sources, onCite }) {
  // turn [n] markers into clickable chips
  const parts = text.split(/(\[\d+\])/g)
  return (
    <p className="answer-text">
      {parts.map((p, i) => {
        const m = p.match(/^\[(\d+)\]$/)
        if (!m) return p
        const n = Number(m[1])
        return sources.some((s) => s.n === n) ? (
          <button key={i} className="cite" onClick={() => onCite(n)} aria-label={`Source ${n}`}>{n}</button>
        ) : p
      })}
    </p>
  )
}

function Message({ m }) {
  const [open, setOpen] = useState(null)
  if (m.role === 'user') return <div className="msg user"><div className="bubble" dir="auto">{m.text}</div></div>
  if (m.error) return <div className="msg bot"><div className="bubble error" dir="auto">{m.text}</div></div>
  const found = m.mode !== 'none'
  return (
    <div className="msg bot">
      <div className="avatar">A</div>
      <div className="bot-body">
        <div className={'bubble' + (found ? '' : ' muted')} dir="auto">
          <Answer text={m.text} sources={m.sources} onCite={(n) => setOpen(open === n ? null : n)} />
          {found && (
            <div className="meta">
              <span className="pill">{m.mode === 'llm' ? 'LLM answer' : 'Extracted from source'}</span>
              <span className="pill">confidence {Math.round(m.confidence * 100)}%</span>
              <span className="pill">{m.latency} ms</span>
            </div>
          )}
        </div>
        {found && m.sources.length > 0 && (
          <div className="sources">
            {m.sources.map((s) => (
              <div key={s.n} className={'source' + (open === s.n ? ' open' : '')}>
                <button className="source-head" onClick={() => setOpen(open === s.n ? null : s.n)}>
                  <span className="cite static">{s.n}</span>
                  <span className="source-name">{s.document}</span>
                  <span className="page">page {s.page}</span>
                  <span className="chev">{open === s.n ? '−' : '+'}</span>
                </button>
                {open === s.n && <div className="source-text">{highlight(s.text, s.terms)}</div>}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

export default function App() {
  const [route, setRoute] = useState(window.location.hash)
  useEffect(() => { const f = () => setRoute(window.location.hash); window.addEventListener('hashchange', f); return () => window.removeEventListener('hashchange', f) }, [])
  if (route.startsWith('#/admin')) return <Admin />
  return <Chat />
}

function Chat() {
  const [docs, setDocs] = useState([])
  const [limits, setLimits] = useState({ max_docs: 6, max_mb: 5 })
  const [mode, setMode] = useState('extractive')
  const [msgs, setMsgs] = useState([])
  const [q, setQ] = useState('')
  const [busy, setBusy] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [toast, setToast] = useState('')
  const [drag, setDrag] = useState(false)
  const [scope, setScope] = useState(null) // null = all documents
  const [sidebar, setSidebar] = useState(false)
  const fileRef = useRef()
  const endRef = useRef()

  const flash = (t, ok = false) => { setToast({ t, ok }); setTimeout(() => setToast(''), ok ? 3500 : 7000) }
  const refresh = async () => { const d = await api.docs(); setDocs(d.documents); setLimits(d.limits) }

  useEffect(() => { refresh().catch((e) => flash(e.message)); api.health().then((h) => setMode(h.mode)).catch(() => {}) }, [])
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [msgs, busy])

  async function upload(files) {
    for (const f of files) {
      setUploading(true)
      try { await api.upload(f); await refresh(); flash(`Added ${f.name}`, true); setSidebar(false) } catch (e) { flash(`${f.name}: ${e.message}`) }
    }
    setUploading(false)
  }

  async function loadSample() {
    try { await api.sample(); await refresh(); flash('Sample document added', true) } catch (e) { flash(e.message) }
  }

  async function remove(id) {
    try { await api.remove(id); if (scope === id) setScope(null); await refresh() } catch (e) { flash(e.message) }
  }

  async function ask(text) {
    const question = (text ?? q).trim()
    if (question.length < 2 || busy) return
    setQ('')
    setMsgs((m) => [...m, { role: 'user', text: question }])
    setBusy(true)
    try {
      const r = await api.ask(question, scope ? [scope] : undefined)
      setMsgs((m) => [...m, { role: 'bot', text: r.answer, mode: r.mode, confidence: r.confidence, sources: r.sources, latency: r.latency_ms }])
    } catch (e) {
      setMsgs((m) => [...m, { role: 'bot', error: true, text: e.message }])
    }
    setBusy(false)
  }

  const empty = docs.length === 0
  return (
    <div className="app">
      <aside className={'sidebar' + (sidebar ? ' show' : '')}>
        <div className="brand"><span className="logo">A</span><div><b>AskDocs</b><small>Chat with your documents</small></div></div>
        <div
          className={'drop' + (drag ? ' drag' : '')}
          onClick={() => fileRef.current.click()}
          onDragOver={(e) => { e.preventDefault(); setDrag(true) }}
          onDragLeave={() => setDrag(false)}
          onDrop={(e) => { e.preventDefault(); setDrag(false); upload([...e.dataTransfer.files]) }}
          role="button" tabIndex={0}
        >
          <input ref={fileRef} type="file" accept="application/pdf,.pdf,text/plain,.txt,.md,text/markdown" multiple hidden onChange={(e) => { const fl = Array.from(e.target.files || []); upload(fl); e.target.value = '' }} />
          <div className="drop-icon">{uploading ? '…' : '↑'}</div>
          <div>{uploading ? 'Reading document…' : 'Drop PDF, TXT or MD'}</div>
          <small>up to {limits.max_mb} MB · {limits.max_docs} files</small>
        </div>

        <div className="doc-head"><span>Documents</span>{scope && <button className="link" onClick={() => setScope(null)}>search all</button>}</div>
        <div className="docs">
          {empty && <div className="hint">No documents yet. Upload one, or try the sample.</div>}
          {docs.map((d) => (
            <div key={d.id} className={'doc' + (scope === d.id ? ' active' : '')}>
              <button className="doc-main" onClick={() => setScope(scope === d.id ? null : d.id)} title="Only search this document">
                <span className="doc-icon">▤</span>
                <span className="doc-info"><b>{d.name}</b><small>{d.pages} pages · {d.chunks} passages</small></span>
              </button>
              <button className="x" onClick={() => remove(d.id)} aria-label={`Delete ${d.name}`}>×</button>
            </div>
          ))}
        </div>
        <button className="ghost" onClick={loadSample}>Load sample document</button>
        <div className="foot">
          <span className={'dot ' + mode} />
          {mode === 'llm' ? 'LLM answers + citations' : mode === 'browser' ? 'Runs entirely in your browser: nothing is uploaded' : 'Local extractive mode: no data leaves the server'}
          <br />{mode === 'browser' ? 'Files stay on this device.' : 'Your files are private to this browser and auto-delete after 24 h.'} <a className="link" href="#/admin">Admin</a>
        </div>
      </aside>

      <main className="main">
        <header className="top">
          <button className="menu" onClick={() => setSidebar(!sidebar)} aria-label="Toggle documents">☰</button>
          <button className="menu" onClick={() => fileRef.current.click()} aria-label="Upload a file" title="Upload a file">＋</button>
          <div><b>{scope ? docs.find((d) => d.id === scope)?.name : 'All documents'}</b><small>{docs.length} loaded</small></div>
        </header>
        <div className="chat">
          {msgs.length === 0 && (
            <div className="welcome">
              <div className="big-logo">A</div>
              <h1>Ask anything about your documents</h1>
              <p>Every answer is built from your files and links to the exact page it came from. If it isn't in the document, AskDocs says so instead of guessing.</p>
              {empty ? (
                <div className="cta"><button className="primary" onClick={loadSample}>Try the sample policy</button><button className="ghost" onClick={() => fileRef.current.click()}>Upload a file</button></div>
              ) : (
                <div className="chips">{SUGGESTIONS.map((s) => <button key={s} onClick={() => ask(s)}>{s}</button>)}</div>
              )}
            </div>
          )}
          {msgs.map((m, i) => <Message key={i} m={m} />)}
          {busy && <div className="msg bot"><div className="avatar">A</div><div className="bubble typing"><i /><i /><i /></div></div>}
          <div ref={endRef} />
        </div>
        <form className="composer" onSubmit={(e) => { e.preventDefault(); ask() }}>
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={empty ? 'Upload a document to start' : 'Ask a question…'} disabled={empty} maxLength={500} />
          <button className="send" disabled={empty || busy || q.trim().length < 2}>Ask</button>
        </form>
      </main>
      {toast && <div className={"toast" + (toast.ok ? " ok" : "")} role="alert">{toast.t}</div>}
    </div>
  )
}
