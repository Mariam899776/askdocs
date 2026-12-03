// Same interface as api.js, but everything runs in the browser: no server, no upload, data stays on this device.
import { answer } from './engine/answer.js'
import { buildChunks, IngestError, LIMITS, pdfPages, textPages } from './engine/ingest.js'
import { bm25Search } from './engine/search.js'

const KEY = 'askdocs_demo_v1'
let state = (() => { try { return JSON.parse(localStorage.getItem(KEY)) || { nextId: 1, docs: [], history: [] } } catch { return { nextId: 1, docs: [], history: [] } } })()

function save() {
  try { localStorage.setItem(KEY, JSON.stringify(state)) } catch { /* storage full: keep working in memory */ }
}

let pdfjsPromise
async function pdfjs() {
  pdfjsPromise ||= (async () => {
    const lib = await import('pdfjs-dist/legacy/build/pdf.mjs')
    const worker = (await import('pdfjs-dist/legacy/build/pdf.worker.min.mjs?url')).default
    lib.GlobalWorkerOptions.workerSrc = worker
    return lib
  })()
  return pdfjsPromise
}

async function addFile(name, data, type = '') {
  if (data.byteLength > LIMITS.maxBytes) throw new Error(`File too large (max ${LIMITS.maxBytes / 1048576} MB).`)
  if (!data.byteLength) throw new Error('The file is empty.')
  if (state.docs.length >= LIMITS.maxDocs) throw new Error(`Document limit reached (${LIMITS.maxDocs}). Delete one first.`)
  const lower = (name || '').toLowerCase()
  // Phones often hand over files with no extension or no mime type (Drive, WhatsApp, Files app), so sniff the content.
  const head = new TextDecoder('latin1').decode(new Uint8Array(data.slice(0, 1024)))
  const isPdf = head.includes('%PDF-') || lower.endsWith('.pdf') || type === 'application/pdf'
  const isText = /\.(txt|md|markdown|text)$/.test(lower) || type.startsWith('text/')
  let pages
  try {
    if (isPdf) pages = await pdfPages(await pdfjs(), data)
    else if (isText) pages = textPages(new TextDecoder().decode(data))
    else throw new IngestError('Unsupported file type. Upload a PDF, .txt or .md file.')
  } catch (e) { throw new Error(e.message) }
  let chunks
  try { chunks = buildChunks(pages) } catch (e) { throw new Error(e.message) }
  const doc = { id: state.nextId++, name: name.slice(0, 120), pages: pages.length, chunks: chunks.length, size_bytes: data.byteLength, created_at: Date.now() / 1000, rows: chunks }
  state.docs.push(doc)
  save()
  return doc
}

const publicDoc = ({ rows, ...d }) => d

export const api = {
  health: async () => ({ status: 'ok', mode: 'browser' }),
  docs: async () => ({ documents: state.docs.map(publicDoc), limits: { max_docs: LIMITS.maxDocs, max_mb: LIMITS.maxBytes / 1048576 } }),
  upload: async (file) => publicDoc(await addFile(file.name || 'document.pdf', await file.arrayBuffer(), file.type || '')),
  sample: async () => {
    if (state.docs.some((d) => d.name === 'remote-work-policy.pdf')) throw new Error('Sample document is already loaded.')
    const res = await fetch(new URL('remote-work-policy.pdf', document.baseURI))
    return publicDoc(await addFile('remote-work-policy.pdf', await res.arrayBuffer()))
  },
  remove: async (id) => { state.docs = state.docs.filter((d) => d.id !== id); save(); return null },
  ask: async (question, ids) => {
    const t0 = performance.now()
    const docs = state.docs.filter((d) => !ids || ids.includes(d.id))
    if (!docs.length) throw new Error('Upload a document first.')
    const corpus = docs.flatMap((d) => d.rows.map((r) => ({ ...r, document_id: d.id, name: d.name })))
    const { hits, qTerms } = bm25Search(question, corpus, 5)
    const r = answer(hits, corpus, qTerms)
    const terms = [...new Set(qTerms)].sort()
    const src = r.used.length ? r.used : hits.slice(0, 3)
    const sources = src.map((h, i) => ({ n: i + 1, document_id: h.document_id, document: h.name, page: h.page, text: h.text, score: h.score, terms }))
    const latency = Math.round((performance.now() - t0) * 10) / 10
    state.history = [{ question, mode: r.mode, confidence: r.confidence, latency_ms: latency, created_at: Date.now() / 1000 }, ...state.history].slice(0, 200)
    save()
    return { answer: r.text, mode: r.mode, confidence: r.confidence, sources: r.mode === 'none' && !hits.length ? [] : sources, latency_ms: latency }
  },
  // local-only statistics for the demo's admin page
  localStats: () => {
    const h = state.history
    const answered = h.filter((x) => x.mode !== 'none').length
    return {
      documents: state.docs.length, pages: state.docs.reduce((s, d) => s + d.pages, 0), questions: h.length, answered, refused: h.length - answered,
      avg_latency_ms: h.length ? Math.round((h.reduce((s, x) => s + x.latency_ms, 0) / h.length) * 10) / 10 : 0,
      recent: h.slice(0, 30), unanswered: h.filter((x) => x.mode === 'none').slice(0, 15),
    }
  },
  clearAll: () => { state = { nextId: 1, docs: [], history: [] }; save() },
}
