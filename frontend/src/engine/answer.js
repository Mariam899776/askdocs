// Port of the extractive path of backend/app/answer.py (no LLM in the browser demo).
import data from './data.json'
import { sentences, tokenize } from './text.js'

const MIN_CONFIDENCE = 0.4, MIN_COVERAGE = 0.5
export const NOT_FOUND = "I couldn't find that in your documents. Try rephrasing, or upload a document that covers it."
const expand = (t) => data.synonyms[t] || []

function weights(corpus, qTerms) {
  const n = corpus.length || 1
  const df = new Map()
  for (const c of corpus) for (const t of new Set(c.tokens)) df.set(t, (df.get(t) || 0) + 1)
  const w = {}
  for (const t of new Set(qTerms)) w[t] = Math.log(1 + n / ((df.get(t) || 0) + 0.5))
  return w
}

function extractive(hits, corpus, qTerms) {
  const w = weights(corpus, qTerms)
  const picks = []
  hits.slice(0, 3).forEach((h, rank) => {
    sentences(h.text).forEach((s, pos) => {
      const toks = new Set(tokenize(s))
      let sc = 0
      for (const t of Object.keys(w)) {
        if (toks.has(t)) sc += w[t]
        else if (expand(t).some((x) => toks.has(x))) sc += w[t] * 0.6
      }
      if (sc > 0) picks.push({ sc: sc * (1 - 0.1 * rank), rank, position: h.position, pos, s })
    })
  })
  if (!picks.length) return null
  picks.sort((a, b) => b.sc - a.sc)
  const best = picks[0].sc
  const chosen = picks.filter((p) => p.sc >= 0.55 * best).slice(0, 3)
  chosen.sort((a, b) => a.rank - b.rank || a.position - b.position || a.pos - b.pos)
  const seen = new Set(), parts = []
  for (const p of chosen) {
    if (seen.has(p.s)) continue
    seen.add(p.s)
    parts.push(`${p.s.trimEnd()} [${p.rank + 1}]`)
  }
  return parts.join(' ')
}

export function answer(hits, corpus, qTerms) {
  if (!hits.length || hits[0].coverage < MIN_COVERAGE) return { text: NOT_FOUND, mode: 'none', confidence: hits.length ? Math.round(hits[0].coverage * 100) / 100 : 0, used: [] }
  const conf = Math.round(Math.min(1, hits[0].coverage * (0.5 + 0.5 * Math.min(1, hits[0].score / 8))) * 100) / 100
  if (conf < MIN_CONFIDENCE) return { text: NOT_FOUND, mode: 'none', confidence: conf, used: [] }
  const text = extractive(hits, corpus, qTerms)
  if (!text) return { text: NOT_FOUND, mode: 'none', confidence: conf, used: [] }
  return { text, mode: 'extractive', confidence: conf, used: hits.slice(0, 3) }
}
