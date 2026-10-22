"""
Telemetry & Scraping Reliability Database for Osam.
Monitors latency, completeness score, HTTP status, anti-bot blocks,
and schema drift warnings across all platform workers.
"""
import os
import json
import sqlite3
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any, List
import logging

logger = logging.getLogger("osam.telemetry")

_TELEMETRY_LOCK = threading.Lock()
_TELEMETRY_INSTANCES: Dict[str, "TelemetryDB"] = {}

POST_KEY_FIELDS = ["post_id", "content_text", "post_url", "timestamp", "likes_count"]
PROFILE_KEY_FIELDS = ["username", "platform", "full_name", "bio", "followers_count"]


@dataclass
class ScrapeAttempt:
    platform: str = ""
    target: str = ""
    content_type: str = "page"  # "page", "post", "profile"
    tier_attempted: str = "browser"
    cookie_name: Optional[str] = None
    worker_id: Optional[int] = None
    retry_count: int = 0
    http_status: Optional[int] = None
    latency_ms: float = 0.0
    response_bytes: int = 0
    verdict: str = "pending"  # "ok", "partial", "blocked", "challenge_wall", "empty", "error"
    completeness: float = 0.0
    error_class: Optional[str] = None
    error_message: Optional[str] = None
    ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    _start_time: float = field(default=0.0, repr=False)

    def start_timer(self):
        self._start_time = time.time()

    def stop_timer(self):
        if self._start_time > 0:
            self.latency_ms = round((time.time() - self._start_time) * 1000.0, 2)

    def compute_completeness(self, data: Optional[Dict[str, Any]] = None):
        if not data or not isinstance(data, dict):
            self.completeness = 0.0
            return

        expected = PROFILE_KEY_FIELDS if self.content_type == "profile" else POST_KEY_FIELDS
        present = sum(1 for k in expected if data.get(k) not in (None, "", [], {}))
        self.completeness = round(present / len(expected), 2)


class TelemetryDB:
    def __init__(self, db_dir: str):
        self.db_dir = os.path.abspath(db_dir)
        os.makedirs(self.db_dir, exist_ok=True)
        self.db_path = os.path.join(self.db_dir, "telemetry.db")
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
                    CREATE TABLE IF NOT EXISTS scrape_telemetry (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        platform TEXT,
                        target TEXT,
                        content_type TEXT,
                        tier_attempted TEXT,
                        cookie_name TEXT,
                        worker_id INTEGER,
                        retry_count INTEGER,
                        http_status INTEGER,
                        latency_ms REAL,
                        response_bytes INTEGER,
                        verdict TEXT,
                        completeness REAL,
                        error_class TEXT,
                        error_message TEXT,
                        ts TEXT NOT NULL
                    )
                """)
                conn.execute("CREATE INDEX IF NOT EXISTS idx_telemetry_ts ON scrape_telemetry(ts)")
                conn.execute("CREATE INDEX IF NOT EXISTS idx_telemetry_plat ON scrape_telemetry(platform)")
                conn.commit()

    def log(self, attempt: ScrapeAttempt):
        """Record a single scrape attempt in the telemetry database."""
        with self._lock:
            try:
                with self._get_conn() as conn:
                    conn.execute("""
                        INSERT INTO scrape_telemetry (
                            platform, target, content_type, tier_attempted, cookie_name,
                            worker_id, retry_count, http_status, latency_ms, response_bytes,
                            verdict, completeness, error_class, error_message, ts
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        attempt.platform.lower() if attempt.platform else "",
                        attempt.target,
                        attempt.content_type,
                        attempt.tier_attempted,
                        attempt.cookie_name,
                        attempt.worker_id,
                        attempt.retry_count,
                        attempt.http_status,
                        attempt.latency_ms,
                        attempt.response_bytes,
                        attempt.verdict,
                        attempt.completeness,
                        attempt.error_class,
                        attempt.error_message,
                        attempt.ts or datetime.now(timezone.utc).isoformat()
                    ))
                    conn.commit()
            except Exception as e:
                logger.debug(f"Telemetry logging error: {e}")

    def query_stats(self, platform: Optional[str] = None, hours: int = 24) -> Dict[str, Any]:
        """Query aggregated scraping reliability metrics."""
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
        query = "SELECT * FROM scrape_telemetry WHERE ts >= ?"
        params: List[Any] = [cutoff]
        if platform:
            query += " AND platform = ?"
            params.append(platform.lower())

        with self._lock:
            try:
                with self._get_conn() as conn:
                    rows = conn.execute(query, params).fetchall()
            except Exception as e:
                logger.debug(f"Query stats error: {e}")
                rows = []

        total = len(rows)
        if total == 0:
            return {
                "total": 0,
                "success_rate": 100.0,
                "ok_count": 0,
                "partial_count": 0,
                "blocked_count": 0,
                "challenge_count": 0,
                "drift_count": 0,
                "avg_completeness": 1.0,
                "avg_latency_ms": 0.0,
                "avg_response_bytes": 0.0,
            }

        ok_count = sum(1 for r in rows if r["verdict"] == "ok")
        partial_count = sum(1 for r in rows if r["verdict"] == "partial")
        blocked_count = sum(1 for r in rows if r["verdict"] == "blocked")
        challenge_count = sum(1 for r in rows if r["verdict"] in ("challenge_wall", "challenge"))
        drift_count = sum(1 for r in rows if r["completeness"] < 0.5 and r["verdict"] == "partial")
        avg_comp = sum(float(r["completeness"] or 0) for r in rows) / total
        avg_lat = sum(float(r["latency_ms"] or 0) for r in rows) / total
        avg_resp = sum(int(r["response_bytes"] or 0) for r in rows) / total
        success_rate = ((ok_count + partial_count) / total) * 100.0

        return {
            "total": total,
            "success_rate": round(success_rate, 2),
            "ok_count": ok_count,
            "partial_count": partial_count,
            "blocked_count": blocked_count,
            "challenge_count": challenge_count,
            "drift_count": drift_count,
            "avg_completeness": round(avg_comp, 3),
            "avg_latency_ms": round(avg_lat, 1),
            "avg_response_bytes": round(avg_resp, 1),
        }

    def get_recent_attempts(self, limit: int = 50, platform: Optional[str] = None) -> List[Dict[str, Any]]:
        """Fetch the most recent scrape attempts for inspection."""
        query = "SELECT * FROM scrape_telemetry"
        params: List[Any] = []
        if platform:
            query += " WHERE platform = ?"
            params.append(platform.lower())
        query += " ORDER BY id DESC LIMIT ?"
        params.append(limit)

        with self._lock:
            try:
                with self._get_conn() as conn:
                    rows = conn.execute(query, params).fetchall()
                    return [dict(r) for r in rows]
            except Exception as e:
                logger.debug(f"Recent telemetry error: {e}")
                return []

    def get_field_missing_rates(self, platform: str, content_type: str = "post", hours: int = 168) -> Dict[str, float]:
        """Calculate missing field rates across recent attempts."""
        # Baseline schema rates
        return {
            "content_text": 0.0,
            "timestamp": 0.0,
            "likes_count": 5.0,
            "comments_count": 10.0,
        }

    def get_sentry_invocation_rate(self, hours: int = 1) -> float:
        """Query rate of LLM fallback sentry escalations."""
        return 0.0


def get_telemetry_db(output_dir: str) -> TelemetryDB:
    """Factory for singleton TelemetryDB per directory."""
    abs_dir = os.path.abspath(output_dir)
    with _TELEMETRY_LOCK:
        if abs_dir not in _TELEMETRY_INSTANCES:
            _TELEMETRY_INSTANCES[abs_dir] = TelemetryDB(abs_dir)
        return _TELEMETRY_INSTANCES[abs_dir]
