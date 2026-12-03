// Document ingestion that runs entirely in the browser (port of backend/app/ingest.py).
import { chunkPage, clean, tokenize } from './text.js'

export const LIMITS = { maxDocs: 6, maxBytes: 5 * 1024 * 1024, maxPages: 120 }

export class IngestError extends Error {}

const ARABIC = /[\u0600-\u06FF\uFB50-\uFDFF\uFE70-\uFEFF]/

/** Rebuilds readable lines from pdf.js text items, including Arabic PDFs that are stored glyph by glyph in visual order. */
export function itemsToText(items) {
  const lines = []
  let cur = []
  let y = null
  for (const it of items) {
    if (!it.str && !it.hasEOL) continue
    const iy = it.transform ? it.transform[5] : 0
    if (cur.length && y !== null && Math.abs(iy - y) > 3) { lines.push(cur); cur = [] }
    if (it.str) { cur.push(it); y = iy }
    if (it.hasEOL) { lines.push(cur); cur = []; y = null }
  }
  if (cur.length) lines.push(cur)
  return lines.map(lineText).join('\n')
}

function join(list) {
  let out = ''
  let prev = null
  for (const it of list) {
    if (prev && !/\s$/.test(out) && !/^\s/.test(it.str)) {
      const gap = it.transform[4] - (prev.transform[4] + prev.width)
      if (gap > Math.max(1, (prev.height || 10) * 0.18)) out += ' '
    }
    out += it.str
    prev = it
  }
  return out
}

function lineText(list) {
  const body = list.filter((it) => it.str.trim())
  const rtl = body.filter((it) => it.dir === 'rtl' || ARABIC.test(it.str))
  const glyphwise = rtl.length * 2 >= body.length && rtl.reduce((n, it) => n + it.str.length, 0) / (rtl.length || 1) <= 2.5
  if (!glyphwise || !rtl.length) return join(list)
  // Items arrive left to right (visual order), so read them right to left. Each item is already in logical order inside.
  const sorted = [...list].sort((x, y) => y.transform[4] - x.transform[4])
  return sorted.map((it) => it.str).join('').normalize('NFKC')
}

export async function pdfPages(pdfjs, data) {
  let doc
  try {
    doc = await pdfjs.getDocument({ data: new Uint8Array(data), useSystemFonts: true, isEvalSupported: false }).promise
  } catch (e) {
    throw new IngestError(e?.name === 'PasswordException' ? 'This PDF is password protected.' : 'Could not read this PDF.')
  }
  if (doc.numPages > LIMITS.maxPages) throw new IngestError(`Too many pages (max ${LIMITS.maxPages}).`)
  const pages = []
  for (let i = 1; i <= doc.numPages; i++) {
    const tc = await (await doc.getPage(i)).getTextContent()
    const t = itemsToText(tc.items)
    pages.push(clean(t.replace(/ \n/g, '\n')))
  }
  return pages
}

export function textPages(text) {
  const paras = clean(text).split('\n\n')
  const pages = []
  let cur = ''
  for (const p of paras) {
    if (cur.length + p.length > 3000 && cur) { pages.push(cur); cur = '' }
    cur += (cur ? '\n\n' : '') + p
  }
  if (cur) pages.push(cur)
  return pages
}

/** Turns extracted pages into the chunk rows the search engine uses. */
export function buildChunks(pages) {
  const rows = []
  pages.forEach((ptxt, i) => {
    for (const text of chunkPage(ptxt)) rows.push({ page: i + 1, text, tokens: tokenize(text) })
  })
  rows.forEach((r, i) => { r.position = i })
  if (!rows.length) throw new IngestError("No readable text found (scanned PDFs need OCR, which isn't supported).")
  return rows
}
