"""Small failure-safe SQLite cache for market, news, and macro data.

Cache failures are logged and treated as misses -- data fetches never fail
because the cache is unavailable.
"""

from __future__ import annotations

import json
import logging
import os
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

DEFAULT_TTLS: dict[str, int] = {
    "quotes": 60,
    "indices": 30,
    "profiles": 24 * 60 * 60,
    "financials": 6 * 60 * 60,
    "sec_filings": 60 * 60,
    "news": 5 * 60,
    "market": 60,
    "macro": 30 * 60,
    "earnings": 6 * 60 * 60,
    "sentiment": 5 * 60,
    "research": 15 * 60,
}


class SQLiteCache:
    """Thread-safe JSON cache backed by SQLite."""

    def __init__(self, db_path: str | os.PathLike | None = None):
        from tradingagents.infra.config import get_sqlite_cache_path

        self.db_path = Path(
            db_path
            or os.getenv("TRADINGAGENTS_SQLITE_CACHE")
            or get_sqlite_cache_path()
        ).expanduser()
        self._lock = threading.RLock()
        self._ready = False

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), timeout=10, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _ensure_schema(self) -> None:
        if self._ready:
            return
        with self._lock:
            if self._ready:
                return
            try:
                with self._connect() as conn:
                    conn.execute(
                        """CREATE TABLE IF NOT EXISTS cache (
                            namespace TEXT NOT NULL,
                            key TEXT NOT NULL,
                            payload TEXT NOT NULL,
                            expires_at REAL NOT NULL,
                            PRIMARY KEY (namespace, key)
                        )"""
                    )
                    conn.execute(
                        "CREATE INDEX IF NOT EXISTS idx_expires ON cache (expires_at)"
                    )
                    conn.commit()
                self._ready = True
            except Exception:
                logger.exception("SQLiteCache schema init failed")

    def get(self, namespace: str, key: str) -> Any | None:
        """Return cached value or None if missing/expired."""
        self._ensure_schema()
        try:
            with self._connect() as conn:
                row = conn.execute(
                    "SELECT payload, expires_at FROM cache WHERE namespace=? AND key=?",
                    (namespace, key),
                ).fetchone()
                if row and row["expires_at"] > time.time():
                    return json.loads(row["payload"])
        except Exception:
            logger.debug("cache.get failed ns=%s key=%s", namespace, key)
        return None

    def get_stale(self, namespace: str, key: str) -> Any | None:
        """Return cached value even if expired -- last-resort fallback."""
        self._ensure_schema()
        try:
            with self._connect() as conn:
                row = conn.execute(
                    "SELECT payload FROM cache WHERE namespace=? AND key=?",
                    (namespace, key),
                ).fetchone()
                if row:
                    return json.loads(row["payload"])
        except Exception:
            logger.debug("cache.get_stale failed ns=%s key=%s", namespace, key)
        return None

    def set(
        self, namespace: str, key: str, payload: Any, ttl_seconds: int = 300
    ) -> None:
        self._ensure_schema()
        try:
            with self._lock:
                with self._connect() as conn:
                    conn.execute(
                        "INSERT OR REPLACE INTO cache (namespace, key, payload, expires_at)"
                        " VALUES (?, ?, ?, ?)",
                        (
                            namespace,
                            key,
                            json.dumps(payload),
                            time.time() + ttl_seconds,
                        ),
                    )
                    conn.commit()
        except Exception:
            logger.debug("cache.set failed ns=%s key=%s", namespace, key)

    def clear_namespace(self, namespace: str) -> None:
        self._ensure_schema()
        try:
            with self._connect() as conn:
                conn.execute("DELETE FROM cache WHERE namespace=?", (namespace,))
                conn.commit()
        except Exception:
            logger.debug("cache.clear_namespace failed ns=%s", namespace)

    def purge_expired(self) -> int:
        self._ensure_schema()
        try:
            with self._lock:
                with self._connect() as conn:
                    cursor = conn.execute(
                        "DELETE FROM cache WHERE expires_at <= ?", (time.time(),)
                    )
                    conn.commit()
                    return cursor.rowcount
        except Exception:
            logger.debug("cache.purge_expired failed")
            return 0


_default_cache: SQLiteCache | None = None


def get_default_cache() -> SQLiteCache:
    global _default_cache
    if _default_cache is None:
        _default_cache = SQLiteCache()
    return _default_cache
