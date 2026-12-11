"""SQLite store for resolved stream records.

A row represents one downloadable quality. Bytes are streamed on demand and
never saved; the row (and therefore the signed CDN URL it remembers) expires
after RETENTION_SECONDS so stale links stop working.
"""
import json
import os
import sqlite3

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS downloads (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    source_url    TEXT NOT NULL,
    platform      TEXT NOT NULL,
    title         TEXT,
    author        TEXT,
    thumbnail     TEXT,
    format_id     TEXT,
    direct_url    TEXT NOT NULL,
    headers_json  TEXT NOT NULL DEFAULT '{}',
    ext           TEXT DEFAULT 'mp4',
    height        INTEGER,
    label         TEXT,
    created_at    REAL NOT NULL,
    expires_at    REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_downloads_expires ON downloads (expires_at);
"""


def _connect() -> sqlite3.Connection:
    os.makedirs(config.DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.executescript(SCHEMA)


def insert_stream(
    *,
    source_url: str,
    platform: str,
    title: str,
    author: str,
    thumbnail: str,
    format_id: str | None,
    direct_url: str,
    headers: dict,
    ext: str,
    height: int | None,
    label: str,
    ttl_seconds: int,
) -> int:
    init_db()
    import time

    now = time.time()
    with _connect() as conn:
        cur = conn.execute(
            """INSERT INTO downloads
               (source_url, platform, title, author, thumbnail, format_id,
                direct_url, headers_json, ext, height, label, created_at, expires_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                source_url, platform, title, author, thumbnail, format_id,
                direct_url, json.dumps(headers or {}), ext, height, label,
                now, now + ttl_seconds,
            ),
        )
        return int(cur.lastrowid)


def get_stream(row_id: int):
    init_db()
    with _connect() as conn:
        row = conn.execute("SELECT * FROM downloads WHERE id = ?", (row_id,)).fetchone()
    return dict(row) if row else None


def purge_expired(now_ts: float) -> int:
    """Delete expired rows. Media bytes are streamed, not stored, so only rows go."""
    with _connect() as conn:
        cur = conn.execute("DELETE FROM downloads WHERE expires_at < ?", (now_ts,))
        return cur.rowcount
