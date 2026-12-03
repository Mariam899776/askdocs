import { useEffect, useState } from 'react'
import { api, isStatic } from './api.js'

const KEY = 'askdocs_admin'
async function call(path, opts = {}) {
  const token = sessionStorage.getItem(KEY)
  const res = await fetch('/api/admin' + path, {
    ...opts,
    headers: { ...(opts.body ? { 'Content-Type': 'application/json' } : {}), ...(token ? { 'X-Admin-Token': token } : {}) },
  })
  if (res.status === 204) return null
  const data = await res.json().catch(() => ({}))
  if (!res.ok) { const e = new Error(data.detail || 'Request failed'); e.status = res.status; throw e }
  return data
}

const when = (t) => new Date(t * 1000).toLocaleString()

function Stat({ label, value, hint }) {
  return <div className="stat"><b>{value}</b><span>{label}</span>{hint && <small>{hint}</small>}</div>
}

function Login({ onDone }) {
  const [configured, setConfigured] = useState(null)
  const [pw, setPw] = useState('')
  const [pw2, setPw2] = useState('')
  const [err, setErr] = useState('')
  useEffect(() => { call('/status').then((s) => setConfigured(s.configured)).catch((e) => setErr(e.message)) }, [])
  async function submit(e) {
    e.preventDefault()
    setErr('')
    if (!configured && pw !== pw2) return setErr('Passwords do not match.')
    try {
      const r = await call(configured ? '/login' : '/setup', { method: 'POST', body: JSON.stringify({ password: pw }) })
      sessionStorage.setItem(KEY, r.token)
      onDone()
    } catch (e2) { setErr(e2.message) }
  }
  if (configured === null) return <div className="admin-card">Loading…</div>
  return (
    <form className="admin-card" onSubmit={submit}>
      <div className="big-logo small">A</div>
      <h2>{configured ? 'Admin login' : 'Create the admin password'}</h2>
      {!configured && <p className="dim">First visit: the password you choose now becomes the admin password. Choose at least 8 characters.</p>}
      <input type="password" autoFocus placeholder="Password" value={pw} onChange={(e) => setPw(e.target.value)} autoComplete={configured ? 'current-password' : 'new-password'} />
      {!configured && <input type="password" placeholder="Repeat password" value={pw2} onChange={(e) => setPw2(e.target.value)} autoComplete="new-password" />}
      {err && <div className="form-err">{err}</div>}
      <button className="primary" disabled={!pw}>{configured ? 'Log in' : 'Set password'}</button>
      <a className="link" href="#/">← Back to AskDocs</a>
    </form>
  )
}

function Dashboard({ onLogout }) {
  const [s, setS] = useState(null)
  const [err, setErr] = useState('')
  const load = () => call('/stats').then(setS).catch((e) => { if (e.status === 401) onLogout(); else setErr(e.message) })
  useEffect(() => { load(); const t = setInterval(load, 15000); return () => clearInterval(t) }, [])
  async function wipe(id) {
    if (!confirm('Delete all documents and history for this visitor?')) return
    try { await call('/workspaces/' + id, { method: 'DELETE' }); load() } catch (e) { setErr(e.message) }
  }
  async function logout() { await call('/logout', { method: 'POST' }).catch(() => {}); onLogout() }
  if (!s) return <div className="admin-card">{err || 'Loading…'}</div>
  const rate = s.questions ? Math.round((s.answered / s.questions) * 100) : 0
  return (
    <div className="admin">
      <header className="admin-top">
        <div><b>AskDocs admin</b><small>Usage and quality. Document text is never shown here.</small></div>
        <div className="admin-actions"><a className="ghost" href="#/">Open app</a><button className="ghost" onClick={logout}>Log out</button></div>
      </header>
      {err && <div className="form-err">{err}</div>}
      <div className="stats">
        <Stat label="Visitors (24 h)" value={s.active_24h} hint={`${s.workspaces} total`} />
        <Stat label="Documents" value={s.documents} hint={`${s.pages} pages, ${s.storage_mb} MB`} />
        <Stat label="Questions" value={s.questions} hint={`${s.questions_24h} in 24 h`} />
        <Stat label="Answered" value={rate + '%'} hint={`${s.refused} refused`} />
        <Stat label="Avg latency" value={s.avg_latency_ms + ' ms'} hint={`confidence ${Math.round(s.avg_confidence * 100)}%`} />
      </div>
      <div className="admin-grid">
        <section>
          <h3>Questions it could not answer</h3>
          {s.unanswered.length === 0 ? <p className="dim">None yet.</p> : (
            <table><thead><tr><th>Question</th><th>Times</th><th>Last</th></tr></thead>
              <tbody>{s.unanswered.map((u, i) => <tr key={i}><td>{u.question}</td><td>{u.times}</td><td>{when(u.last)}</td></tr>)}</tbody></table>
          )}
        </section>
        <section>
          <h3>Visitors</h3>
          <table><thead><tr><th>ID</th><th>Docs</th><th>Qs</th><th>Last seen</th><th /></tr></thead>
            <tbody>{s.workspaces_list.map((w) => (
              <tr key={w.id}><td>{w.id.slice(0, 6)}</td><td>{w.docs}</td><td>{w.questions}</td><td>{when(w.last_seen)}</td>
                <td><button className="x" onClick={() => wipe(w.id)} aria-label="Delete visitor data">×</button></td></tr>))}</tbody></table>
        </section>
      </div>
      <section>
        <h3>Recent questions</h3>
        <table><thead><tr><th>Time</th><th>Visitor</th><th>Question</th><th>Result</th><th>Conf.</th><th>ms</th></tr></thead>
          <tbody>{s.recent.map((r, i) => (
            <tr key={i}><td>{when(r.created_at)}</td><td>{r.visitor}</td><td>{r.question}</td>
              <td><span className={'tag ' + (r.mode === 'none' ? 'bad' : 'good')}>{r.mode === 'none' ? 'refused' : r.mode}</span></td>
              <td>{Math.round(r.confidence * 100)}%</td><td>{r.latency_ms}</td></tr>))}</tbody></table>
      </section>
    </div>
  )
}

function LocalAdmin() {
  const [s, setS] = useState(api.localStats())
  const reset = () => { if (confirm('Delete all documents and history stored in this browser?')) { api.clearAll(); setS(api.localStats()) } }
  const rate = s.questions ? Math.round((s.answered / s.questions) * 100) : 0
  return (
    <div className="admin">
      <header className="admin-top">
        <div><b>AskDocs admin (browser demo)</b><small>This demo has no server, so this page shows what is stored on this device only.</small></div>
        <div className="admin-actions"><a className="ghost" href="#/">Open app</a><button className="ghost" onClick={reset}>Clear my data</button></div>
      </header>
      <section className="note">
        The full app (FastAPI + SQLite) has a password-protected admin dashboard with usage across all visitors, refused questions, and visitor data deletion.
        Its password is chosen by whoever opens it first, so it cannot ship in a public demo. See the repository README for screenshots and how to run it.
      </section>
      <div className="stats">
        <Stat label="Documents" value={s.documents} hint={`${s.pages} pages`} />
        <Stat label="Questions" value={s.questions} />
        <Stat label="Answered" value={rate + '%'} hint={`${s.refused} refused`} />
        <Stat label="Avg latency" value={s.avg_latency_ms + ' ms'} />
      </div>
      <div className="admin-grid">
        <section><h3>Questions it could not answer</h3>
          {s.unanswered.length === 0 ? <p className="dim">None yet.</p> : <table><tbody>{s.unanswered.map((u, i) => <tr key={i}><td>{u.question}</td><td>{when(u.created_at)}</td></tr>)}</tbody></table>}
        </section>
        <section><h3>Recent questions</h3>
          <table><tbody>{s.recent.map((r, i) => <tr key={i}><td>{r.question}</td><td><span className={'tag ' + (r.mode === 'none' ? 'bad' : 'good')}>{r.mode === 'none' ? 'refused' : 'answered'}</span></td><td>{r.latency_ms} ms</td></tr>)}</tbody></table>
        </section>
      </div>
    </div>
  )
}

export default function Admin() {
  if (isStatic) return <div className="admin-page"><LocalAdmin /></div>
  const [authed, setAuthed] = useState(!!sessionStorage.getItem(KEY))
  return (
    <div className="admin-page">
      {authed ? <Dashboard onLogout={() => { sessionStorage.removeItem(KEY); setAuthed(false) }} /> : <Login onDone={() => setAuthed(true)} />}
    </div>
  )
}
