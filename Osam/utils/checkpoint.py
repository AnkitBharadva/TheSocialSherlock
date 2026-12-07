"""
Scrape Checkpoint Ledger: Persistent SQLite-backed tracking of scraping watermarks,
pagination cursors, and completed post history.
Prevents duplicate scraping and enables instant resumption across historical archives.
"""

import os
import time
import sqlite3
import logging
import threading
from typing import Optional, Dict, Any, Set, List
from dataclasses import dataclass

logger = logging.getLogger("social_scraper.checkpoint")

@dataclass
class CheckpointRecord:
    platform: str
    target: str
    target_type: str
    last_scraped_id: Optional[str]
    watermark_ts: Optional[str]
    pagination_cursor: Optional[str]
    total_scraped: int
    updated_at: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "platform": self.platform,
            "target": self.target,
            "target_type": self.target_type,
            "last_scraped_id": self.last_scraped_id,
            "watermark_ts": self.watermark_ts,
            "pagination_cursor": self.pagination_cursor,
            "total_scraped": self.total_scraped,
            "updated_at": self.updated_at,
        }


class CheckpointLedger:
    _DB_NAME = "checkpoints.db"

    def __init__(self, db_dir: str = "./data"):
        self.db_dir = os.path.abspath(db_dir)
        os.makedirs(self.db_dir, exist_ok=True)
        self.db_path = os.path.join(self.db_dir, self._DB_NAME)
        self._local = threading.local()
        self._lock = threading.Lock()
        self._init_schema()

    def _get_conn(self) -> sqlite3.Connection:
        if not hasattr(self._local, "conn") or self._local.conn is None:
            conn = sqlite3.connect(self.db_path, timeout=10.0)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA busy_timeout=5000;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            self._local.conn = conn
        return self._local.conn

    def _init_schema(self):
        with sqlite3.connect(self.db_path, timeout=10.0) as conn:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA busy_timeout=5000;")
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS scrape_checkpoints (
                    platform        TEXT NOT NULL,
                    target          TEXT NOT NULL,
                    target_type     TEXT NOT NULL DEFAULT 'profile',
                    last_scraped_id TEXT,
                    watermark_ts    TEXT,
                    pagination_cursor TEXT,
                    total_scraped   INTEGER DEFAULT 0,
                    created_at      TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
                    updated_at      TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
                    PRIMARY KEY (platform, target, target_type)
                );

                CREATE TABLE IF NOT EXISTS post_ledger (
                    platform        TEXT NOT NULL,
                    target          TEXT NOT NULL,
                    post_id         TEXT NOT NULL,
                    scraped_at      TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
                    completeness    REAL DEFAULT 0.0,
                    media_count     INTEGER DEFAULT 0,
                    comments_count  INTEGER DEFAULT 0,
                    PRIMARY KEY (platform, target, post_id)
                );

                CREATE INDEX IF NOT EXISTS idx_post_ledger_target ON post_ledger(platform, target);
                CREATE INDEX IF NOT EXISTS idx_checkpoints_updated ON scrape_checkpoints(updated_at);
            """)

    def get_checkpoint(self, platform: str, target: str, target_type: str = "profile") -> Optional[CheckpointRecord]:
        """Retrieves the latest checkpoint record for a given platform target."""
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute(
            """
            SELECT platform, target, target_type, last_scraped_id, watermark_ts,
                   pagination_cursor, total_scraped, updated_at
            FROM scrape_checkpoints
            WHERE platform = ? AND target = ? AND target_type = ?
            """,
            (platform.lower(), target.lower(), target_type.lower())
        )
        row = cur.fetchone()
        if not row:
            return None
        return CheckpointRecord(
            platform=row["platform"],
            target=row["target"],
            target_type=row["target_type"],
            last_scraped_id=row["last_scraped_id"],
            watermark_ts=row["watermark_ts"],
            pagination_cursor=row["pagination_cursor"],
            total_scraped=row["total_scraped"],
            updated_at=row["updated_at"]
        )

    def update_checkpoint(
        self,
        platform: str,
        target: str,
        target_type: str = "profile",
        last_scraped_id: Optional[str] = None,
        watermark_ts: Optional[str] = None,
        pagination_cursor: Optional[str] = None,
        increment_count: int = 0
    ) -> None:
        """Upserts a checkpoint record with updated watermark and cursor."""
        conn = self._get_conn()
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        with conn:
            conn.execute(
                """
                INSERT INTO scrape_checkpoints (
                    platform, target, target_type, last_scraped_id, watermark_ts,
                    pagination_cursor, total_scraped, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(platform, target, target_type) DO UPDATE SET
                    last_scraped_id = COALESCE(excluded.last_scraped_id, scrape_checkpoints.last_scraped_id),
                    watermark_ts = COALESCE(excluded.watermark_ts, scrape_checkpoints.watermark_ts),
                    pagination_cursor = COALESCE(excluded.pagination_cursor, scrape_checkpoints.pagination_cursor),
                    total_scraped = scrape_checkpoints.total_scraped + excluded.total_scraped,
                    updated_at = excluded.updated_at
                """,
                (
                    platform.lower(),
                    target.lower(),
                    target_type.lower(),
                    last_scraped_id,
                    watermark_ts,
                    pagination_cursor,
                    max(0, increment_count),
                    now
                )
            )

    def is_post_in_ledger(self, platform: str, target: str, post_id: str) -> bool:
        """Fast indexed check whether a post has already been recorded in the ledger."""
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute(
            """
            SELECT 1 FROM post_ledger
            WHERE platform = ? AND target = ? AND post_id = ?
            LIMIT 1
            """,
            (platform.lower(), target.lower(), str(post_id))
        )
        return cur.fetchone() is not None

    def record_post_completion(
        self,
        platform: str,
        target: str,
        post_id: str,
        completeness: float = 1.0,
        media_count: int = 0,
        comments_count: int = 0
    ) -> None:
        """Records a successfully scraped post in the ledger."""
        conn = self._get_conn()
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        with conn:
            conn.execute(
                """
                INSERT INTO post_ledger (
                    platform, target, post_id, scraped_at, completeness, media_count, comments_count
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(platform, target, post_id) DO UPDATE SET
                    scraped_at = excluded.scraped_at,
                    completeness = MAX(post_ledger.completeness, excluded.completeness),
                    media_count = excluded.media_count,
                    comments_count = excluded.comments_count
                """,
                (platform.lower(), target.lower(), str(post_id), now, completeness, media_count, comments_count)
            )

    def get_target_scraped_ids(self, platform: str, target: str) -> Set[str]:
        """Returns all completed post IDs for a target."""
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute(
            "SELECT post_id FROM post_ledger WHERE platform = ? AND target = ?",
            (platform.lower(), target.lower())
        )
        return {row["post_id"] for row in cur.fetchall()}


# Global Checkpoint Ledger Singleton
_global_checkpoint_ledger: Optional[CheckpointLedger] = None
_ledger_lock = threading.Lock()

def get_checkpoint_ledger(db_dir: str = "./data") -> CheckpointLedger:
    global _global_checkpoint_ledger
    if _global_checkpoint_ledger is None:
        with _ledger_lock:
            if _global_checkpoint_ledger is None:
                _global_checkpoint_ledger = CheckpointLedger(db_dir)
    return _global_checkpoint_ledger
