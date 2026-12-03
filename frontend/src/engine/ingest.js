// Document ingestion that runs entirely in the browser (port of backend/app/ingest.py).
import { chunkPage, clean, tokenize } from './text.js'

export const LIMITS = { maxDocs: 6, maxBytes: 5 * 1024 * 1024, maxPages: 120 }

export class IngestError extends Error {}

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
    let t = ''
    for (const it of tc.items) t += it.str + (it.hasEOL ? '\n' : ' ')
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
