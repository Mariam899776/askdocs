import fs from 'node:fs'
import * as pdfjs from 'pdfjs-dist/legacy/build/pdf.mjs'
import { answer } from '../src/engine/answer.js'
import { buildChunks, pdfPages } from '../src/engine/ingest.js'
import { bm25Search } from '../src/engine/search.js'
import { tokenize } from '../src/engine/text.js'
const pages = await pdfPages(pdfjs, new Uint8Array(fs.readFileSync('/tmp/ar.pdf')))
const corpus = buildChunks(pages).map((r) => ({ ...r, document_id: 1, name: 'ar' }))
console.log(corpus.map(c=>c.tokens.join(' ')))
for (const q of ['كم يوم الاجازة السنوية؟','متى يتم صرف الراتب؟']) { const {hits,qTerms}=bm25Search(q,corpus,5); console.log(qTerms, hits.map(h=>h.score), answer(hits,corpus,qTerms)) }
