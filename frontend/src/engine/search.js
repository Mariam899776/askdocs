// Port of backend/app/search.py (BM25 + synonyms + phrase bonus + idf-weighted coverage).
import data from './data.json'
import { tokenize } from './text.js'

const K1 = 1.4, B = 0.75, SYN_W = 0.6
const expand = (t) => data.synonyms[t] || []

function adjacent(toks, a, b, window = 3) {
  const pa = [], pb = []
  toks.forEach((t, i) => { if (t === a) pa.push(i); if (t === b) pb.push(i) })
  return pa.some((i) => pb.some((j) => Math.abs(i - j) <= window))
}

export function bm25Search(query, corpus, k = 5) {
  const qTerms = tokenize(query)
  if (!qTerms.length || !corpus.length) return { hits: [], qTerms }
  const n = corpus.length
  const avg = corpus.reduce((s, c) => s + c.tokens.length, 0) / n || 1
  const df = new Map()
  for (const c of corpus) for (const t of new Set(c.tokens)) df.set(t, (df.get(t) || 0) + 1)
  const uniq = [...new Set(qTerms)]
  const idf = (t) => { const d = df.get(t) || 0; return Math.log(1 + (n - d + 0.5) / (d + 0.5)) }
  const totalIdf = uniq.reduce((s, t) => s + idf(t), 0) || 1
  const scored = []
  for (const c of corpus) {
    const tf = new Map()
    for (const t of c.tokens) tf.set(t, (tf.get(t) || 0) + 1)
    const dl = c.tokens.length || 1
    let score = 0, matched = 0
    for (const t of uniq) {
      let best = 0
      for (const [cand, w] of [[t, 1], ...expand(t).map((x) => [x, SYN_W])]) {
        const f = tf.get(cand) || 0
        if (f) best = Math.max(best, w * idf(cand) * f * (K1 + 1) / (f + K1 * (1 - B + B * dl / avg)))
      }
      if (best) { matched += idf(t); score += best }
    }
    if (score <= 0) continue
    let pairs = 0
    for (let i = 0; i < qTerms.length - 1; i++) if (qTerms[i] !== qTerms[i + 1] && adjacent(c.tokens, qTerms[i], qTerms[i + 1])) pairs++
    score *= 1 + 0.15 * pairs
    const coverage = Math.min(1, matched / totalIdf)
    scored.push([score * (0.6 + 0.4 * coverage), coverage, c])
  }
  scored.sort((a, b) => b[0] - a[0])
  const top = scored.length ? scored[0][0] : 0
  const hits = scored.slice(0, k).map(([s, cov, c]) => ({
    ...c, score: Math.round(s * 1000) / 1000, coverage: Math.round(cov * 100) / 100, rel: top ? Math.round((s / top) * 1000) / 1000 : 0,
  }))
  return { hits, qTerms }
}
