import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Generator

from app.config import settings
from app.schemas.repo import AnalyzeRepoResponse, GeneratedDocs

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS analyses (
    id          TEXT PRIMARY KEY,
    repo_url    TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'pending',
    docs_json   TEXT,
    error       TEXT,
    created_at  TEXT NOT NULL,
    completed_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_analyses_repo_url ON analyses(repo_url);
CREATE INDEX IF NOT EXISTS idx_analyses_created_at ON analyses(created_at);
"""


def init_db() -> None:
    with _connect() as conn:
        conn.executescript(CREATE_TABLE)


@contextmanager
def _connect() -> Generator[sqlite3.Connection, None, None]:
    conn = sqlite3.connect(settings.database_path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def create_analysis(repo_url: str) -> str:
    """Create a pending analysis record. Returns the analysis ID."""
    analysis_id = uuid.uuid4().hex[:12]
    now = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        conn.execute(
            "INSERT INTO analyses (id, repo_url, status, created_at) VALUES (?, ?, 'pending', ?)",
            (analysis_id, repo_url, now),
        )
    return analysis_id


def find_cached(repo_url: str) -> dict | None:
    """Find the most recent successful analysis for a repo URL."""
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM analyses WHERE repo_url = ? AND status = 'completed' ORDER BY created_at DESC LIMIT 1",
            (repo_url,),
        ).fetchone()
    if row is None:
        return None
    return dict(row)


def mark_completed(analysis_id: str, docs: GeneratedDocs) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        conn.execute(
            "UPDATE analyses SET status = 'completed', docs_json = ?, completed_at = ? WHERE id = ?",
            (json.dumps(docs.model_dump()), now, analysis_id),
        )


def mark_failed(analysis_id: str, error: str) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        conn.execute(
            "UPDATE analyses SET status = 'failed', error = ?, completed_at = ? WHERE id = ?",
            (error, now, analysis_id),
        )


def get_analysis(analysis_id: str) -> dict | None:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM analyses WHERE id = ?", (analysis_id,)).fetchone()
    if row is None:
        return None
    return dict(row)


def list_analyses(limit: int = 20, offset: int = 0) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT id, repo_url, status, created_at, completed_at FROM analyses ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()
    return [dict(r) for r in rows]
