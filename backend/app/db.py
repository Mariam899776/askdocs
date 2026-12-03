import sqlite3
import threading
import time
from contextlib import contextmanager

from . import config

_lock = threading.RLock()
_conn = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS workspaces (
  id TEXT PRIMARY KEY, created_at REAL NOT NULL, last_seen REAL NOT NULL);
CREATE TABLE IF NOT EXISTS documents (
  id INTEGER PRIMARY KEY AUTOINCREMENT, workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  name TEXT NOT NULL, pages INTEGER NOT NULL, chunk_count INTEGER NOT NULL, size_bytes INTEGER NOT NULL, created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS chunks (
  id INTEGER PRIMARY KEY AUTOINCREMENT, document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  workspace_id TEXT NOT NULL, page INTEGER NOT NULL, position INTEGER NOT NULL, text TEXT NOT NULL, tokens TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_chunks_ws ON chunks(workspace_id);
CREATE INDEX IF NOT EXISTS idx_docs_ws ON documents(workspace_id);
CREATE TABLE IF NOT EXISTS history (
  id INTEGER PRIMARY KEY AUTOINCREMENT, workspace_id TEXT NOT NULL, question TEXT NOT NULL,
  answer TEXT NOT NULL, mode TEXT NOT NULL, confidence REAL NOT NULL, created_at REAL NOT NULL);
CREATE INDEX IF NOT EXISTS idx_hist_ws ON history(workspace_id);
CREATE TABLE IF NOT EXISTS admin (
  id INTEGER PRIMARY KEY CHECK (id = 1), salt TEXT NOT NULL, pw_hash TEXT NOT NULL, created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS admin_sessions (token_hash TEXT PRIMARY KEY, created_at REAL NOT NULL);
"""


def init(path: str = None):
    global _conn
    with _lock:
        if _conn is not None:
            _conn.close()
        _conn = sqlite3.connect(path or config.DB_PATH, check_same_thread=False)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA foreign_keys=ON")
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.executescript(SCHEMA)
        cols = [r[1] for r in _conn.execute("PRAGMA table_info(history)")]
        if "latency_ms" not in cols:
            _conn.execute("ALTER TABLE history ADD COLUMN latency_ms REAL NOT NULL DEFAULT 0")
        _conn.commit()


@contextmanager
def tx():
    with _lock:
        try:
            yield _conn
            _conn.commit()
        except Exception:
            _conn.rollback()
            raise


def touch_workspace(ws: str):
    now = time.time()
    with tx() as c:
        c.execute("INSERT INTO workspaces(id,created_at,last_seen) VALUES(?,?,?) "
                  "ON CONFLICT(id) DO UPDATE SET last_seen=excluded.last_seen", (ws, now, now))


def purge_expired():
    cutoff = time.time() - config.WORKSPACE_TTL_HOURS * 3600
    with tx() as c:
        c.execute("DELETE FROM history WHERE workspace_id IN (SELECT id FROM workspaces WHERE last_seen < ?)", (cutoff,))
        c.execute("DELETE FROM chunks WHERE workspace_id IN (SELECT id FROM workspaces WHERE last_seen < ?)", (cutoff,))
        c.execute("DELETE FROM workspaces WHERE last_seen < ?", (cutoff,))
