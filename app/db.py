"""SQLite storage layer for brand voices, source content, generated variants, and queue items."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterator


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    def __init__(self, path: str = "data/content_studio.db") -> None:
        self.path = path
        if path != ":memory:":
            parent = os.path.dirname(path)
            if parent:
                os.makedirs(parent, exist_ok=True)
        self._conn: sqlite3.Connection | None = None
        if path == ":memory:":
            self._conn = sqlite3.connect(":memory:", check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
        self.init_schema()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        if self._conn is not None:
            yield self._conn
            self._conn.commit()
            return
        conn = sqlite3.connect(self.path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS brand_voices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    tone TEXT NOT NULL,
                    audience TEXT NOT NULL,
                    cta_style TEXT NOT NULL DEFAULT 'Ask an engaging closing question.',
                    default_hashtags_json TEXT NOT NULL DEFAULT '[]',
                    banned_phrases_json TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS source_assets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    brand_voice_id INTEGER,
                    title TEXT NOT NULL,
                    body TEXT NOT NULL,
                    source_type TEXT NOT NULL DEFAULT 'article',
                    topic_tags_json TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (brand_voice_id) REFERENCES brand_voices(id) ON DELETE SET NULL
                );

                CREATE TABLE IF NOT EXISTS content_variants (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_asset_id INTEGER NOT NULL,
                    platform TEXT NOT NULL,
                    format_type TEXT NOT NULL,
                    hook TEXT NOT NULL,
                    body TEXT NOT NULL,
                    hashtags_json TEXT NOT NULL DEFAULT '[]',
                    char_count INTEGER NOT NULL,
                    status TEXT NOT NULL DEFAULT 'draft',
                    scheduled_for TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (source_asset_id) REFERENCES source_assets(id) ON DELETE CASCADE
                );
                """
            )
