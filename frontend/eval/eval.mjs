// Runs the same evaluation as eval/run_eval.py, but through the browser engine (JS port) and pdf.js.
import fs from 'node:fs'
import * as pdfjs from 'pdfjs-dist/legacy/build/pdf.mjs'
import { answer } from '../src/engine/answer.js'
import { buildChunks, pdfPages } from '../src/engine/ingest.js'
import { bm25Search } from '../src/engine/search.js'

const root = new URL('../../', import.meta.url).pathname
const data = fs.readFileSync(root + 'backend/samples/remote-work-policy.pdf')
const pages = await pdfPages(pdfjs, data)
const corpus = buildChunks(pages).map((r) => ({ ...r, document_id: 1, name: 'remote-work-policy.pdf' }))
const qa = JSON.parse(fs.readFileSync(root + 'eval/qa.json', 'utf8'))
const unans = JSON.parse(fs.readFileSync(root + 'eval/unanswerable.json', 'utf8'))
let h1 = 0, h3 = 0, p1 = 0, ans = 0
const misses = []
for (const it of qa) {
  const { hits, qTerms } = bm25Search(it.q, corpus, 5)
  const has = (h) => it.expect.some((e) => h.text.toLowerCase().includes(e.toLowerCase()))
  h1 += hits.length > 0 && has(hits[0])
  h3 += hits.slice(0, 3).some(has)
  p1 += hits.length > 0 && hits[0].page === it.page
  const r = answer(hits, corpus, qTerms)
  const ok = it.expect.some((e) => r.text.toLowerCase().includes(e.toLowerCase()))
  ans += ok
  if (!ok) misses.push([it.q, r.text.slice(0, 100)])
}
let ab = 0
for (const q of unans) { const { hits, qTerms } = bm25Search(q, corpus, 5); ab += answer(hits, corpus, qTerms).mode === 'none' }
const n = qa.length, m = unans.length, pct = (x, t) => `${x}/${t} = ${Math.round((100 * x) / t)}%`
console.log(`browser engine, ${pages.length} pages, ${corpus.length} passages`)
console.log(`hit@1   ${pct(h1, n)}\nhit@3   ${pct(h3, n)}\npage@1  ${pct(p1, n)}\nanswer  ${pct(ans, n)}\nabstain ${pct(ab, m)}`)
for (const [q, t] of misses) console.log('MISS:', q, '->', t)
