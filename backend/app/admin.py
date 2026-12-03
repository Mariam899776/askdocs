"""Admin area: first-run password, session tokens, usage statistics. No document text is ever exposed."""
import hashlib
import hmac
import secrets
import sqlite3
import time

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, Field

from . import db
from .ratelimit import RateLimiter

router = APIRouter(prefix="/api/admin")
login_limiter = RateLimiter()
SESSION_TTL = 12 * 3600
ITERATIONS = 200_000


def _hash(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS).hex()


def _ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    return fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "?")


def _new_session() -> str:
    token = secrets.token_urlsafe(32)
    with db.tx() as c:
        c.execute("DELETE FROM admin_sessions WHERE created_at < ?", (time.time() - SESSION_TTL,))
        c.execute("INSERT INTO admin_sessions(token_hash,created_at) VALUES(?,?)",
                  (hashlib.sha256(token.encode()).hexdigest(), time.time()))
    return token


def require_admin(x_admin_token: str | None = Header(None)):
    if not x_admin_token:
        raise HTTPException(401, "Admin login required.")
    th = hashlib.sha256(x_admin_token.encode()).hexdigest()
    with db.tx() as c:
        row = c.execute("SELECT created_at FROM admin_sessions WHERE token_hash=?", (th,)).fetchone()
    if not row or time.time() - row[0] > SESSION_TTL:
        raise HTTPException(401, "Session expired. Log in again.")
    return th


class Password(BaseModel):
    password: str = Field(min_length=1, max_length=200)


@router.get("/status")
def status():
    with db.tx() as c:
        configured = c.execute("SELECT 1 FROM admin WHERE id=1").fetchone() is not None
    return {"configured": configured}


@router.post("/setup", status_code=201)
def setup(body: Password, request: Request):
    """First visit only: whoever sets the password first becomes the admin. Afterwards this endpoint is closed."""
    if len(body.password) < 8:
        raise HTTPException(400, "Password must be at least 8 characters.")
    if not login_limiter.allow("setup:" + _ip(request), 10, 300):
        raise HTTPException(429, "Too many attempts. Wait a few minutes.")
    salt = secrets.token_hex(16)
    try:
        with db.tx() as c:
            c.execute("INSERT INTO admin(id,salt,pw_hash,created_at) VALUES(1,?,?,?)", (salt, _hash(body.password, salt), time.time()))
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Admin password is already set.")
    return {"token": _new_session()}


@router.post("/login")
def login(body: Password, request: Request):
    if not login_limiter.allow("login:" + _ip(request), 10, 300):
        raise HTTPException(429, "Too many attempts. Wait a few minutes.")
    with db.tx() as c:
        row = c.execute("SELECT salt,pw_hash FROM admin WHERE id=1").fetchone()
    if not row:
        raise HTTPException(409, "Admin password is not set yet.")
    if not hmac.compare_digest(_hash(body.password, row["salt"]), row["pw_hash"]):
        raise HTTPException(401, "Wrong password.")
    return {"token": _new_session()}


@router.post("/logout", status_code=204)
def logout(x_admin_token: str | None = Header(None)):
    if x_admin_token:
        with db.tx() as c:
            c.execute("DELETE FROM admin_sessions WHERE token_hash=?", (hashlib.sha256(x_admin_token.encode()).hexdigest(),))


@router.get("/stats")
def stats(x_admin_token: str | None = Header(None)):
    require_admin(x_admin_token)
    now = time.time()
    day = now - 86400
    with db.tx() as c:
        one = lambda q, *a: c.execute(q, a).fetchone()[0]
        out = {
            "workspaces": one("SELECT COUNT(*) FROM workspaces"),
            "active_24h": one("SELECT COUNT(*) FROM workspaces WHERE last_seen > ?", day),
            "documents": one("SELECT COUNT(*) FROM documents"),
            "pages": one("SELECT COALESCE(SUM(pages),0) FROM documents"),
            "passages": one("SELECT COALESCE(SUM(chunk_count),0) FROM documents"),
            "storage_mb": round(one("SELECT COALESCE(SUM(size_bytes),0) FROM documents") / 1048576, 2),
            "questions": one("SELECT COUNT(*) FROM history"),
            "questions_24h": one("SELECT COUNT(*) FROM history WHERE created_at > ?", day),
            "answered": one("SELECT COUNT(*) FROM history WHERE mode != 'none'"),
            "refused": one("SELECT COUNT(*) FROM history WHERE mode = 'none'"),
            "avg_latency_ms": round(one("SELECT COALESCE(AVG(latency_ms),0) FROM history"), 1),
            "avg_confidence": round(one("SELECT COALESCE(AVG(confidence),0) FROM history WHERE mode != 'none'"), 2),
        }
        out["recent"] = [dict(r) for r in c.execute(
            "SELECT question,mode,confidence,latency_ms,created_at,substr(workspace_id,1,6) AS visitor FROM history ORDER BY id DESC LIMIT 40")]
        out["unanswered"] = [dict(r) for r in c.execute(
            "SELECT question,COUNT(*) AS times,MAX(created_at) AS last FROM history WHERE mode='none' GROUP BY lower(question) ORDER BY times DESC, last DESC LIMIT 15")]
        out["workspaces_list"] = [dict(r) for r in c.execute(
            "SELECT w.id, w.last_seen, (SELECT COUNT(*) FROM documents d WHERE d.workspace_id=w.id) AS docs, "
            "(SELECT COUNT(*) FROM history h WHERE h.workspace_id=w.id) AS questions FROM workspaces w ORDER BY w.last_seen DESC LIMIT 25")]
    return out


@router.delete("/workspaces/{ws_id}", status_code=204)
def delete_workspace(ws_id: str, x_admin_token: str | None = Header(None)):
    require_admin(x_admin_token)
    with db.tx() as c:
        c.execute("DELETE FROM history WHERE workspace_id=?", (ws_id,))
        c.execute("DELETE FROM chunks WHERE workspace_id=?", (ws_id,))
        c.execute("DELETE FROM documents WHERE workspace_id=?", (ws_id,))
        n = c.execute("DELETE FROM workspaces WHERE id=?", (ws_id,)).rowcount
    if not n:
        raise HTTPException(404, "Workspace not found.")
