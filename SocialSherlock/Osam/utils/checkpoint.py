"""
Checkpoint and Watermark Ledger for Osam Scraper.
Tracks scraped post IDs, completion metadata, and platform-level targets
in an embedded SQLite database to prevent redundant scraping.
"""
import os
import sqlite3
import threading
from datetime import datetime, timezone
from typing import Optional, Dict, Any
import logging

logger = logging.getLogger("osam.checkpoint")

_LEDGER_LOCK = threading.Lock()
_LEDGER_INSTANCES: Dict[str, "CheckpointLedger"] = {}


class CheckpointLedger:
    def __init__(self, db_dir: str):
        self.db_dir = os.path.abspath(db_dir)
        os.makedirs(self.db_dir, exist_ok=True)
        self.db_path = os.path.join(self.db_dir, "checkpoints.db")
        self._lock = threading.Lock()
        self._init_db()

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._lock:
            with self._get_conn() as conn:
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS scrape_checkpoints (
                        platform TEXT NOT NULL,
                        target TEXT NOT NULL,
                        target_type TEXT,
                        last_scraped_id TEXT,
                        scraped_count INTEGER DEFAULT 0,
                        updated_at TEXT NOT NULL,
                        PRIMARY KEY (platform, target)
                    )
                """)
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS scrape_post_ledger (
                        platform TEXT NOT NULL,
                        target TEXT NOT NULL,
                        post_id TEXT NOT NULL,
                        completeness REAL DEFAULT 1.0,
                        media_count INTEGER DEFAULT 0,
                        comments_count INTEGER DEFAULT 0,
                        completed_at TEXT NOT NULL,
                        PRIMARY KEY (platform, target, post_id)
                    )
                """)
                conn.commit()

    def record_post_completion(
        self,
        platform: str,
        target: str,
        post_id: str,
        completeness: float = 1.0,
        media_count: int = 0,
        comments_count: int = 0,
    ):
        """Records an individual post as fully or partially scraped in the ledger."""
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            try:
                with self._get_conn() as conn:
                    conn.execute("""
                        INSERT INTO scrape_post_ledger (
                            platform, target, post_id, completeness, media_count, comments_count, completed_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(platform, target, post_id) DO UPDATE SET
                            completeness = excluded.completeness,
                            media_count = excluded.media_count,
                            comments_count = excluded.comments_count,
                            completed_at = excluded.completed_at
                    """, (
                        platform.lower(),
                        target.lower(),
                        str(post_id),
                        float(completeness),
                        int(media_count),
                        int(comments_count),
                        now
                    ))
                    conn.commit()
            except Exception as e:
                logger.debug(f"Failed to record post completion in ledger: {e}")

    def is_post_in_ledger(self, platform: str, target: str, post_id: str) -> bool:
        """Checks if a post ID has previously been recorded as completed."""
        try:
            with self._get_conn() as conn:
                cur = conn.execute("""
                    SELECT 1 FROM scrape_post_ledger
                    WHERE platform = ? AND target = ? AND post_id = ?
                    LIMIT 1
                """, (platform.lower(), target.lower(), str(post_id)))
                return cur.fetchone() is not None
        except Exception as e:
            logger.debug(f"Failed to check post in ledger: {e}")
            return False

    def update_checkpoint(
        self,
        platform: str,
        target: str,
        target_type: str = "profile",
        last_scraped_id: Optional[str] = None,
        increment_count: int = 0,
    ):
        """Updates the watermark and scraped count for a target."""
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            try:
                with self._get_conn() as conn:
                    conn.execute("""
                        INSERT INTO scrape_checkpoints (
                            platform, target, target_type, last_scraped_id, scraped_count, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?)
                        ON CONFLICT(platform, target) DO UPDATE SET
                            target_type = excluded.target_type,
                            last_scraped_id = COALESCE(excluded.last_scraped_id, scrape_checkpoints.last_scraped_id),
                            scraped_count = scrape_checkpoints.scraped_count + excluded.scraped_count,
                            updated_at = excluded.updated_at
                    """, (
                        platform.lower(),
                        target.lower(),
                        target_type,
                        str(last_scraped_id) if last_scraped_id else None,
                        int(increment_count),
                        now
                    ))
                    conn.commit()
            except Exception as e:
                logger.debug(f"Failed to update checkpoint: {e}")


def get_checkpoint_ledger(output_dir: str) -> CheckpointLedger:
    """Factory retrieving or initializing the singleton CheckpointLedger for a directory."""
    abs_dir = os.path.abspath(output_dir)
    with _LEDGER_LOCK:
        if abs_dir not in _LEDGER_INSTANCES:
            _LEDGER_INSTANCES[abs_dir] = CheckpointLedger(abs_dir)
        return _LEDGER_INSTANCES[abs_dir]
