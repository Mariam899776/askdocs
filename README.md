# AskDocs

Upload PDFs (or text files), ask questions in plain language, and get an answer with **page-level citations**. If the answer isn't in your documents, AskDocs says so instead of guessing.

![Chat with citations](docs/chat.png)

## Live demo (browser-only)

**https://mariam899776.github.io/pdf-question-answering/**

GitHub Pages only serves static files, so the demo is a port of the engine to JavaScript that runs entirely in your browser:
PDF text is extracted with pdf.js, indexed with the same BM25 ranking and synonym table as the backend, and stored in `localStorage`.
Nothing is uploaded anywhere. Build it with `cd frontend && npm run build:demo`.

- Same retrieval and answer code as the backend (`frontend/src/engine/`), checked by `npm run eval` in `frontend/`:
  hit@1 96%, hit@3 100%, page@1 100%, answer 96%, abstain 6/6 (same as the Python numbers).
- Works on phones and older Safari (legacy pdf.js build), accepts PDFs with no extension or mime type, and reads Arabic PDFs (including glyph-by-glyph ones) with a light Arabic stemmer.
- Limits: stored data lives in your browser (about 5 MB), scanned PDFs without a text layer cannot be read, and there is no LLM mode.
- Admin: the demo has no server, so `/#/admin` shows local-only stats with a "Clear my data" button. The password-protected, multi-visitor admin lives in the full app (see below).

## Why this project

Most "chat with your PDF" demos are a thin wrapper around a paid LLM API. AskDocs is built the other way round: the **retrieval engine is written from scratch and runs with no API key and no cost**, and an LLM is an optional upgrade on top. That makes the interesting engineering visible and measurable.

- **Grounded by construction.** In the default mode every sentence in an answer is copied from a cited passage, so it cannot invent facts.
- **Knows when it doesn't know.** A confidence gate (idf-weighted term coverage) refuses unanswerable questions.
- **Measured.** A small evaluation suite reports retrieval and refusal accuracy in CI.
- **Safe to expose publicly.** Per-browser private workspaces, upload limits, rate limits, auto-deletion after 24 h.

## How it works

```
 PDF/TXT/MD ──► text extraction (pypdf, per page)
            ──► cleaning + sentence-aware chunking (~110 words, 25-word overlap, page kept)
            ──► tokenising (lowercase, Arabic normalisation, light stemming, stop words)
            ──► SQLite (documents, chunks, history)

 question ──► same tokeniser + small synonym expansion
          ──► BM25 ranking (k1=1.4, b=0.75) + adjacent-term phrase bonus
          ──► confidence gate (idf-weighted coverage of the question's terms)
          ──► answer
                 default: extractive  (best sentences from the top passages, cited [1] [2])
                 optional: LLM_API_KEY set -> OpenAI-compatible chat model answers from the same passages
                           (falls back to extractive if the call fails)
          ──► citations: document, page, full passage with matched words highlighted
```

| Layer | Tech |
| --- | --- |
| Frontend | React 18 + Vite, hand-written CSS, responsive |
| Backend | Python, FastAPI, SQLite |
| Retrieval | BM25 implemented in ~60 lines (`backend/app/search.py`) |
| Tests / CI | pytest (26 tests), evaluation script, GitHub Actions |
| Deploy | Single Dockerfile (builds the frontend, serves it from FastAPI) |

## Run it

```bash
# backend
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload            # http://localhost:8000

# frontend (dev server with API proxy)
cd frontend && npm install && npm run dev  # http://localhost:5173

# or build once and let FastAPI serve everything on :8000
cd frontend && npm run build
```

Docker: `docker build -t askdocs . && docker run -p 8000:8000 askdocs`

Optional LLM mode (any OpenAI-compatible endpoint):
`LLM_API_KEY=... LLM_MODEL=gpt-4o-mini LLM_BASE_URL=https://api.openai.com/v1`

## Admin page

Open `/#/admin`. On the **first visit, the password you type becomes the admin password** (stored as a salted PBKDF2 hash; the setup endpoint closes itself afterwards, so nobody can take over later). Login is rate limited and uses a 12-hour session token.

The dashboard shows visitors, documents, questions per day, answer vs refusal rate, average latency and confidence, the **questions the system could not answer** (what documents your users are missing), recent questions, and lets you delete a visitor's data. It never shows document text.

![Admin dashboard](docs/admin.png)

## Tests and evaluation

```bash
cd backend && pip install -r requirements-dev.txt && python -m pytest -q tests   # 26 passed
python eval/run_eval.py
```

Evaluation on the bundled sample policy (24 answerable + 6 unanswerable questions, `eval/qa.json`):

| Metric | Result |
| --- | --- |
| hit@1 (top passage contains the answer) | 23/24 (96%) |
| hit@3 | 24/24 (100%) |
| top citation on the correct page | 24/24 (100%) |
| answer contains the expected fact | 23/24 (96%) |
| unanswerable questions correctly refused | 6/6 (100%) |

Median query time is a few milliseconds for a 4-page document.

**Read these numbers honestly.** The document and the questions were written by the same author, so this is a regression suite, not a benchmark. The last 6 questions are deliberately paraphrased (little word overlap), and the small synonym table was tuned after seeing them, so they are not held-out. The one remaining failure ("What happens if I break my company computer?") is a real example of the lexical-search limit.

## Limitations (and what I'd do next)

- Lexical retrieval cannot match meaning without shared words. Next step: add dense embeddings and fuse with BM25 (reciprocal rank fusion), then re-run the same evaluation to show the gain.
- Scanned PDFs need OCR (not included). Tables are extracted as plain text.
- Extractive answers quote the document; they don't summarise across passages. The optional LLM mode does.
- Demo storage is ephemeral SQLite, which is fine for a 24 h private workspace but not for production (use Postgres + object storage).

## API

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/documents` | upload a file (multipart) |
| GET | `/api/documents` | list documents in the workspace |
| DELETE | `/api/documents/{id}` | delete a document |
| POST | `/api/ask` | `{question, document_ids?}` -> answer, confidence, sources |
| POST | `/api/samples` | load the sample policy |
| GET | `/api/history` | recent questions |
| POST | `/api/admin/setup`, `/api/admin/login` | first-run password, then login (admin only below) |
| GET | `/api/admin/stats` | usage and quality dashboard data |

Each browser sends a random `X-Workspace` id; documents and history are scoped to it.
