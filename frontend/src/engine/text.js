// Port of backend/app/text.py. Keep the two in sync (tests/eval run on both).
import data from './data.json'

export const STOPWORDS = new Set(data.stopwords)
const WORD = /[\p{L}\p{N}_]+/gu
const ARABIC_MARKS = /[\u064B-\u0652\u0640]/g

export const CHUNK_WORDS = 110
export const CHUNK_OVERLAP = 25

export function normalize(s) {
  return s.normalize('NFKC').toLowerCase().replace(ARABIC_MARKS, '')
    .replace(/أ/g, 'ا').replace(/إ/g, 'ا').replace(/آ/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه').replace(/ا{2,}/g, 'ا')
}

const ARABIC = /[\u0600-\u06FF]/
function stemAr(w) {
  for (const pre of ['وال', 'بال', 'كال', 'فال', 'لل', 'ال']) {
    if (w.startsWith(pre) && w.length - pre.length >= 3) { w = w.slice(pre.length); break }
  }
  for (const suf of ['ات', 'ين', 'ون', 'ان', 'ها', 'ه', 'ي', 'ا']) {
    if (w.endsWith(suf) && w.length - suf.length >= 3) { w = w.slice(0, -suf.length); break }
  }
  if (w.startsWith('ا') && w.length > 3) w = w.slice(1)
  return w
}

export function stem(w) {
  if (ARABIC.test(w)) return stemAr(w)
  if (w.length > 8 && w.endsWith('ment')) return w.slice(0, -4)
  if (w.length > 4 && w.endsWith('ies')) return w.slice(0, -3) + 'y'
  if (w.length > 5 && w.endsWith('ing')) return w.slice(0, -3)
  if (w.length > 4 && w.endsWith('ed')) return w.slice(0, -2)
  if (w.length > 3 && w.endsWith('es') && 'sxz'.includes(w[w.length - 3])) return w.slice(0, -2)
  if (w.length > 3 && w.endsWith('s') && !w.endsWith('ss')) return w.slice(0, -1)
  return w
}

export const finalE = (w) => (w.length > 5 && w.endsWith('e') ? w.slice(0, -1) : w)

export function tokenize(s, keepStop = false) {
  const out = []
  for (const w of normalize(s).match(WORD) || []) {
    if (!keepStop && STOPWORDS.has(w)) continue
    out.push(finalE(stem(w)))
  }
  return out
}

export function clean(s) {
  return s.replace(/\x00/g, ' ').replace(/-\n(?=\w)/g, '').replace(/[ \t\r\f\v]+/g, ' ').replace(/\n{3,}/g, '\n\n').trim()
}

export function sentences(s) {
  return s.split(/(?<=[.!?؟])\s+|\n+/).map((p) => p.trim()).filter((p) => p.length > 2)
}

const wc = (s) => s.split(/\s+/).filter(Boolean).length

export function chunkPage(text, wordsPer = CHUNK_WORDS, overlap = CHUNK_OVERLAP) {
  const chunks = []
  let cur = [], curLen = 0
  for (const s of sentences(text)) {
    const n = wc(s)
    if (cur.length && curLen + n > wordsPer) {
      chunks.push(cur.join(' '))
      const carry = []
      let c = 0
      for (let i = cur.length - 1; i >= 0; i--) {
        const pn = wc(cur[i])
        if (c + pn > overlap) break
        carry.unshift(cur[i])
        c += pn
      }
      cur = carry
      curLen = c
    }
    cur.push(s)
    curLen += n
  }
  if (cur.length) {
    const tail = cur.join(' ')
    if (!chunks.length || tail !== chunks[chunks.length - 1]) chunks.push(tail)
  }
  return chunks.filter((c) => wc(c) >= 3)
}
