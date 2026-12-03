import io
import json

from pypdf import PdfReader

from . import config, db
from .text import chunk_page, clean, tokenize


class IngestError(ValueError):
    pass


def extract_pages(name: str, data: bytes) -> list[str]:
    lower = name.lower()
    if lower.endswith(".pdf") or data[:5] == b"%PDF-":
        try:
            reader = PdfReader(io.BytesIO(data))
            if reader.is_encrypted:
                raise IngestError("This PDF is password protected.")
            if len(reader.pages) > config.MAX_PAGES:
                raise IngestError(f"Too many pages (max {config.MAX_PAGES}).")
            return [clean(p.extract_text() or "") for p in reader.pages]
        except IngestError:
            raise
        except Exception:
            raise IngestError("Could not read this PDF.")
    if lower.endswith((".txt", ".md")):
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = data.decode("latin-1")
        text = clean(text)
        # treat ~3000-char blocks as "pages" so citations still point somewhere useful
        paras, pages, cur = text.split("\n\n"), [], ""
        for p in paras:
            if len(cur) + len(p) > 3000 and cur:
                pages.append(cur)
                cur = ""
            cur += ("\n\n" if cur else "") + p
        if cur:
            pages.append(cur)
        return pages
    raise IngestError("Unsupported file type. Upload a PDF, .txt or .md file.")


def add_document(ws: str, name: str, data: bytes) -> dict:
    if len(data) > config.MAX_UPLOAD_BYTES:
        raise IngestError(f"File too large (max {config.MAX_UPLOAD_BYTES // 1024 // 1024} MB).")
    if not data:
        raise IngestError("The file is empty.")
    with db.tx() as c:
        n = c.execute("SELECT COUNT(*) FROM documents WHERE workspace_id=?", (ws,)).fetchone()[0]
    if n >= config.MAX_DOCS_PER_WORKSPACE:
        raise IngestError(f"Document limit reached ({config.MAX_DOCS_PER_WORKSPACE}). Delete one first.")
    pages = extract_pages(name, data)
    rows = []
    for pno, ptxt in enumerate(pages, start=1):
        for chunk in chunk_page(ptxt):
            rows.append((pno, chunk))
    if not rows:
        raise IngestError("No readable text found (scanned PDFs need OCR, which isn't supported).")
    import time
    with db.tx() as c:
        cur = c.execute("INSERT INTO documents(workspace_id,name,pages,chunk_count,size_bytes,created_at) VALUES(?,?,?,?,?,?)",
                        (ws, name[:120], len(pages), len(rows), len(data), time.time()))
        doc_id = cur.lastrowid
        c.executemany("INSERT INTO chunks(document_id,workspace_id,page,position,text,tokens) VALUES(?,?,?,?,?,?)",
                      [(doc_id, ws, p, i, t, json.dumps(tokenize(t))) for i, (p, t) in enumerate(rows)])
    return {"id": doc_id, "name": name[:120], "pages": len(pages), "chunks": len(rows), "size_bytes": len(data)}
