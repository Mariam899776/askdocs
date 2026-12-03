import os
import re
from contextlib import asynccontextmanager
import time

from fastapi import FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import admin as admin_mod
from . import answer as answer_mod
from . import config, db, ingest, search
from .ratelimit import RateLimiter

@asynccontextmanager
async def lifespan(_app):
    db.init()
    db.purge_expired()
    yield


app = FastAPI(title="AskDocs API", version="1.0.0", lifespan=lifespan)
limiter = RateLimiter()
app.include_router(admin_mod.router)
WS_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
SAMPLE_DIR = os.path.join(os.path.dirname(__file__), "..", "samples")


def workspace(x_workspace: str | None) -> str:
    if not x_workspace or not WS_RE.match(x_workspace):
        raise HTTPException(400, "Missing or invalid X-Workspace header.")
    db.touch_workspace(x_workspace)
    return x_workspace


def client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    return fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "?")


def limit(request: Request, bucket: str, n: int):
    if not limiter.allow(f"{bucket}:{client_ip(request)}", n):
        raise HTTPException(429, "Too many requests. Please wait a moment.")


@app.get("/api/health")
def health():
    return {"status": "ok", "mode": "llm" if config.LLM_API_KEY else "extractive"}


@app.get("/api/documents")
def list_documents(x_workspace: str | None = Header(None)):
    ws = workspace(x_workspace)
    with db.tx() as c:
        rows = c.execute("SELECT id,name,pages,chunk_count AS chunks,size_bytes,created_at FROM documents "
                         "WHERE workspace_id=? ORDER BY id", (ws,)).fetchall()
    return {"documents": [dict(r) for r in rows], "limits": {"max_docs": config.MAX_DOCS_PER_WORKSPACE,
            "max_mb": config.MAX_UPLOAD_BYTES // 1024 // 1024}}


@app.post("/api/documents", status_code=201)
async def upload(request: Request, file: UploadFile = File(...), x_workspace: str | None = Header(None)):
    ws = workspace(x_workspace)
    limit(request, "upload", config.UPLOADS_PER_MINUTE)
    data = await file.read(config.MAX_UPLOAD_BYTES + 1)
    try:
        return ingest.add_document(ws, os.path.basename(file.filename or "document"), data)
    except ingest.IngestError as e:
        raise HTTPException(400, str(e))


@app.post("/api/samples", status_code=201)
def load_sample(request: Request, x_workspace: str | None = Header(None)):
    ws = workspace(x_workspace)
    limit(request, "upload", config.UPLOADS_PER_MINUTE)
    path = os.path.join(SAMPLE_DIR, "remote-work-policy.pdf")
    with open(path, "rb") as f:
        data = f.read()
    with db.tx() as c:
        exists = c.execute("SELECT id FROM documents WHERE workspace_id=? AND name=?",
                           (ws, "remote-work-policy.pdf")).fetchone()
    if exists:
        raise HTTPException(409, "Sample document is already loaded.")
    try:
        return ingest.add_document(ws, "remote-work-policy.pdf", data)
    except ingest.IngestError as e:
        raise HTTPException(400, str(e))


@app.delete("/api/documents/{doc_id}", status_code=204)
def delete_document(doc_id: int, x_workspace: str | None = Header(None)):
    ws = workspace(x_workspace)
    with db.tx() as c:
        cur = c.execute("DELETE FROM documents WHERE id=? AND workspace_id=?", (doc_id, ws))
        if cur.rowcount == 0:
            raise HTTPException(404, "Document not found.")
        c.execute("DELETE FROM chunks WHERE document_id=?", (doc_id,))


class AskBody(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    document_ids: list[int] | None = None


@app.post("/api/ask")
def ask(body: AskBody, request: Request, x_workspace: str | None = Header(None)):
    ws = workspace(x_workspace)
    limit(request, "ask", config.ASKS_PER_MINUTE)
    t0 = time.perf_counter()
    corpus = search.load_corpus(ws, body.document_ids)
    if not corpus:
        raise HTTPException(400, "Upload a document first.")
    hits, q_terms = search.bm25_search(body.question, corpus, k=5)
    text, mode, conf, used = answer_mod.answer(body.question, hits, corpus, q_terms)
    qset = set(q_terms)
    sources = [{"n": i + 1, "document_id": h["document_id"], "document": h["name"], "page": h["page"],
                "text": h["text"], "score": h["score"], "terms": sorted(qset)} for i, h in enumerate(used or hits[:3])]
    if mode == "none":
        sources = sources if hits else []
    with db.tx() as c:
        latency = round((time.perf_counter() - t0) * 1000, 1)
        c.execute("INSERT INTO history(workspace_id,question,answer,mode,confidence,created_at,latency_ms) VALUES(?,?,?,?,?,?,?)",
                  (ws, body.question, text, mode, conf, time.time(), latency))
    return {"answer": text, "mode": mode, "confidence": conf, "sources": sources, "latency_ms": latency}


@app.get("/api/history")
def history(x_workspace: str | None = Header(None)):
    ws = workspace(x_workspace)
    with db.tx() as c:
        rows = c.execute("SELECT question,answer,mode,confidence,created_at FROM history WHERE workspace_id=? "
                         "ORDER BY id DESC LIMIT 30", (ws,)).fetchall()
    return {"history": [dict(r) for r in rows]}


# --- static frontend (built by Vite) ---
DIST = os.path.join(os.path.dirname(__file__), "..", "static")
if os.path.isdir(DIST):
    app.mount("/assets", StaticFiles(directory=os.path.join(DIST, "assets")), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        f = os.path.join(DIST, path)
        if path and os.path.isfile(f) and os.path.abspath(f).startswith(os.path.abspath(DIST)):
            return FileResponse(f)
        return FileResponse(os.path.join(DIST, "index.html"))
