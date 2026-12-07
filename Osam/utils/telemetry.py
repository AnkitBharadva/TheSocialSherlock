"""
Autonomous Scraping Reliability Engine — Telemetry & Instrumentation (Phase 1)
Thread-safe SQLite instrumentation tracking every scrape request:
- HTTP status codes & network latency
- Response byte-sizes & completeness scores
- Missing field schemas & verdict classifications
- Cookie & proxy attribution
"""

import os
import time
import sqlite3
import logging
import threading
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from config import TELEMETRY_ENABLED, normalize_platform_name

logger = logging.getLogger("social_scraper.telemetry")

# ─── Expected fields per platform and content_type ───
EXPECTED_FIELDS: Dict[str, Dict[str, List[str]]] = {
    "instagram": {
        "profile": ["username", "full_name", "biography", "follower_count",
                     "following_count", "post_count", "profile_pic_url", "is_verified"],
        "post":    ["post_id", "caption", "posted_at", "like_count",
                     "comment_count", "media_url", "post_type"],
        "comments": ["comment_id", "text", "username", "created_at"],
        "likers":  ["username", "user_id"],
        "stories": ["story_id", "media_url", "taken_at"],
        "highlights": ["highlight_id", "title", "cover_url"],
        "followers": ["username", "user_id"],
        "following": ["username", "user_id"],
    },
    "x": {
        "profile": ["username", "display_name", "bio", "follower_count",
                     "following_count", "tweet_count", "profile_image_url", "is_verified"],
        "post":    ["post_id", "text", "posted_at", "like_count",
                     "retweet_count", "reply_count", "media_url", "post_type"],
        "comments": ["comment_id", "text", "username", "created_at"],
        "likers":  ["username", "user_id"],
        "followers": ["username", "user_id"],
        "following": ["username", "user_id"],
    },
    "facebook": {
        "profile": ["username", "full_name", "bio", "follower_count",
                     "friend_count", "profile_pic_url"],
        "post":    ["post_id", "caption", "posted_at", "reactions_count",
                     "comment_count", "share_count", "media_url", "post_type"],
        "comments": ["comment_id", "text", "author_name", "created_at"],
        "stories": ["story_id", "media_url"],
        "followers": ["username", "user_id"],
        "following": ["username", "user_id"],
    },
    "reddit": {
        "profile": ["username", "display_name", "karma", "created_at"],
        "post":    ["post_id", "title", "selftext", "score", "upvote_ratio",
                     "num_comments", "permalink"],
        "comments": ["comment_id", "body", "author", "score", "created_utc"],
    },
    "telegram": {
        "profile": ["channel_name", "title", "subscriber_count", "description"],
        "post":    ["message_id", "text", "date", "views", "forwards"],
        "comments": ["comment_id", "text", "author", "date"],
    },
}

# Alias Twitter to X in expected fields
EXPECTED_FIELDS["twitter"] = EXPECTED_FIELDS["x"]


def _extract_field_value(data: dict, field_name: str) -> Any:
    """
    Safely extract a field value from root or known nested structures.
    Handles Pydantic models dumped to dicts where fields are partitioned
    into 'identity', 'bio_stats', 'engagement', or 'media'.
    """
    if not isinstance(data, dict):
        return None

    # 1. Direct root key lookup
    if field_name in data and data[field_name] is not None:
        return data[field_name]

    # 2. Sub-model: engagement (e.g., like_count, comment_count, share_count)
    if "engagement" in data and isinstance(data["engagement"], dict):
        if field_name in data["engagement"] and data["engagement"][field_name] is not None:
            return data["engagement"][field_name]

    # 3. Sub-model: identity (e.g., username, full_name, profile_pic_url, is_verified)
    if "identity" in data and isinstance(data["identity"], dict):
        if field_name in data["identity"] and data["identity"][field_name] is not None:
            return data["identity"][field_name]

    # 4. Sub-model: bio_stats (e.g., bio, follower_count, following_count, post_count)
    if "bio_stats" in data and isinstance(data["bio_stats"], dict):
        if field_name in data["bio_stats"] and data["bio_stats"][field_name] is not None:
            return data["bio_stats"][field_name]

    # 5. Media list (e.g., media_url)
    if field_name == "media_url" and "media" in data and isinstance(data["media"], list):
        if data["media"] and isinstance(data["media"][0], dict):
            return data["media"][0].get("media_url")

    # 6. Fallback synonym aliases
    synonyms = {
        "text": ["caption", "body", "selftext", "title"],
        "caption": ["text", "body", "title"],
        "title": ["caption", "text", "body"],
        "like_count": ["likes", "score", "upvotes", "reactions_count", "reactions_breakdown"],
        "reactions_count": ["like_count", "likes", "score"],
        "comment_count": ["comments", "num_comments", "reply_count"],
        "reply_count": ["comment_count", "comments", "num_comments"],
        "follower_count": ["followers", "subscriber_count", "subscribers"],
        "following_count": ["following", "friend_count", "friends"],
        "friend_count": ["following_count", "following"],
        "bio": ["biography", "description"],
        "biography": ["bio", "description"],
        "description": ["bio", "biography"],
        "profile_pic_url": ["profile_image_url", "avatar_url", "cover_url"],
        "posted_at": ["created_at", "date", "created_utc", "taken_at"],
        "date": ["posted_at", "created_at", "created_utc"],
    }
    for alt in synonyms.get(field_name, []):
        if alt in data and data[alt] is not None:
            return data[alt]
        if "engagement" in data and isinstance(data["engagement"], dict) and alt in data["engagement"]:
            if data["engagement"][alt] is not None:
                return data["engagement"][alt]
        if "bio_stats" in data and isinstance(data["bio_stats"], dict) and alt in data["bio_stats"]:
            if data["bio_stats"][alt] is not None:
                return data["bio_stats"][alt]
        if "identity" in data and isinstance(data["identity"], dict) and alt in data["identity"]:
            if data["identity"][alt] is not None:
                return data["identity"][alt]

    return None


def is_field_value_present(val: Any) -> bool:
    """
    Check if a value is considered present (non-null).
    Note: 0 and False are valid present values (e.g. 0 likes, is_verified=False).
    Empty strings, empty lists, empty dicts, and None are considered missing.
    """
    if val is None:
        return False
    if isinstance(val, (str, list, dict, set, tuple)):
        return len(val) > 0
    return True


@dataclass
class ScrapeAttempt:
    """Mutable record for a single scrape attempt. Populated as the scrape progresses."""
    platform: str
    target: str
    content_type: str = "post"
    tier_attempted: str = "api"
    http_status: Optional[int] = None
    response_bytes: int = 0
    latency_ms: float = 0.0
    completeness: float = 0.0
    expected_fields: int = 0
    present_fields: int = 0
    missing_fields: str = ""
    verdict: str = "unknown"
    error_class: Optional[str] = None
    error_message: Optional[str] = None
    cookie_name: Optional[str] = None
    proxy_id: Optional[str] = None
    worker_id: Optional[int] = None
    retry_count: int = 0
    session_bundle: Optional[str] = None
    _start_time: float = field(default_factory=time.time, repr=False)

    def start_timer(self):
        """Call right before the HTTP request / page evaluation."""
        self._start_time = time.time()

    def stop_timer(self):
        """Call right after the response is received. Computes latency_ms."""
        self.latency_ms = round((time.time() - self._start_time) * 1000, 2)

    def compute_completeness(self, data: dict):
        """
        Compare returned data against expected fields for this platform/content_type.
        Sets completeness score (0.0–1.0), expected_fields, present_fields, missing_fields.
        """
        canonical_plat = normalize_platform_name(self.platform)
        expected = EXPECTED_FIELDS.get(canonical_plat, {}).get(self.content_type, [])
        self.expected_fields = len(expected)
        if self.expected_fields == 0:
            self.completeness = 1.0
            return

        present = []
        missing = []
        for field_name in expected:
            val = _extract_field_value(data, field_name)
            if is_field_value_present(val):
                present.append(field_name)
            else:
                missing.append(field_name)

        self.present_fields = len(present)
        self.missing_fields = ",".join(missing)
        self.completeness = round(self.present_fields / self.expected_fields, 4)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "platform": self.platform,
            "target": self.target,
            "content_type": self.content_type,
            "tier_attempted": self.tier_attempted,
            "http_status": self.http_status,
            "response_bytes": self.response_bytes,
            "latency_ms": self.latency_ms,
            "completeness": self.completeness,
            "expected_fields": self.expected_fields,
            "present_fields": self.present_fields,
            "missing_fields": self.missing_fields,
            "verdict": self.verdict,
            "error_class": self.error_class,
            "error_message": self.error_message,
            "cookie_name": self.cookie_name,
            "proxy_id": self.proxy_id,
            "worker_id": self.worker_id,
            "retry_count": self.retry_count,
            "session_bundle": self.session_bundle,
        }


class TelemetryDB:
    """Thread-safe SQLite telemetry logger with WAL mode. One connection per thread."""

    _DB_NAME = "scrape_telemetry.db"

    def __init__(self, db_dir: str = "./data"):
        self.db_dir = db_dir
        self.db_path = os.path.join(db_dir, self._DB_NAME)
        os.makedirs(db_dir, exist_ok=True)
        self._local = threading.local()
        # Initialize schema once at startup
        conn = self._get_conn()
        self._init_schema(conn)

    def _get_conn(self) -> sqlite3.Connection:
        """Return a thread-local SQLite connection with WAL journal mode."""
        if not hasattr(self._local, "conn") or self._local.conn is None:
            self._local.conn = sqlite3.connect(self.db_path, timeout=10.0)
            self._local.conn.execute("PRAGMA journal_mode=WAL")
            self._local.conn.execute("PRAGMA busy_timeout=5000")
            self._local.conn.row_factory = sqlite3.Row
        return self._local.conn

    def _init_schema(self, conn: sqlite3.Connection):
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS scrape_telemetry (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                ts              TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f', 'now')),
                platform        TEXT    NOT NULL,
                target          TEXT    NOT NULL,
                content_type    TEXT    NOT NULL DEFAULT 'post',
                tier_attempted  TEXT    NOT NULL DEFAULT 'api',
                http_status     INTEGER,
                response_bytes  INTEGER DEFAULT 0,
                latency_ms      REAL    DEFAULT 0.0,
                completeness    REAL    DEFAULT 0.0,
                expected_fields INTEGER DEFAULT 0,
                present_fields  INTEGER DEFAULT 0,
                missing_fields  TEXT    DEFAULT '',
                verdict         TEXT    DEFAULT 'unknown',
                error_class     TEXT    DEFAULT NULL,
                error_message   TEXT    DEFAULT NULL,
                cookie_name     TEXT    DEFAULT NULL,
                proxy_id        TEXT    DEFAULT NULL,
                worker_id       INTEGER DEFAULT NULL,
                retry_count     INTEGER DEFAULT 0,
                session_bundle  TEXT    DEFAULT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_telemetry_platform ON scrape_telemetry(platform);
            CREATE INDEX IF NOT EXISTS idx_telemetry_ts ON scrape_telemetry(ts);
            CREATE INDEX IF NOT EXISTS idx_telemetry_verdict ON scrape_telemetry(verdict);
            CREATE INDEX IF NOT EXISTS idx_telemetry_platform_verdict ON scrape_telemetry(platform, verdict);
        """)
        conn.commit()

    def log(self, attempt: ScrapeAttempt):
        """Insert a single telemetry record. Thread-safe and fail-safe."""
        if not TELEMETRY_ENABLED:
            return

        try:
            conn = self._get_conn()
            conn.execute("""
                INSERT INTO scrape_telemetry
                    (platform, target, content_type, tier_attempted, http_status,
                     response_bytes, latency_ms, completeness, expected_fields,
                     present_fields, missing_fields, verdict, error_class,
                     error_message, cookie_name, proxy_id, worker_id,
                     retry_count, session_bundle)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                normalize_platform_name(attempt.platform),
                attempt.target,
                attempt.content_type,
                attempt.tier_attempted,
                attempt.http_status,
                attempt.response_bytes,
                attempt.latency_ms,
                attempt.completeness,
                attempt.expected_fields,
                attempt.present_fields,
                attempt.missing_fields,
                attempt.verdict,
                attempt.error_class,
                (attempt.error_message or "")[:500] if attempt.error_message else None,
                attempt.cookie_name,
                attempt.proxy_id,
                attempt.worker_id,
                attempt.retry_count,
                attempt.session_bundle,
            ))
            conn.commit()
        except Exception as e:
            logger.error(f"Telemetry logging failed: {e}", exc_info=False)

    def query_stats(self, platform: str = None, hours: int = 24) -> Dict[str, Any]:
        """Query aggregate statistics over the specified lookback window."""
        safe_hours = max(1, min(int(hours or 24), 8760))
        conn = self._get_conn()
        where_clause = "WHERE ts >= strftime('%Y-%m-%dT%H:%M:%f', 'now', ?)"
        params = [f"-{safe_hours} hours"]
        if platform:
            where_clause += " AND platform = ?"
            params.append(normalize_platform_name(platform))

        cursor = conn.execute(f"""
            SELECT
                COUNT(*) as total,
                COALESCE(SUM(CASE WHEN verdict = 'ok' THEN 1 ELSE 0 END), 0) as ok_count,
                COALESCE(SUM(CASE WHEN verdict = 'partial' THEN 1 ELSE 0 END), 0) as partial_count,
                COALESCE(SUM(CASE WHEN verdict = 'blocked' THEN 1 ELSE 0 END), 0) as blocked_count,
                COALESCE(SUM(CASE WHEN verdict = 'challenge_wall' THEN 1 ELSE 0 END), 0) as challenge_count,
                COALESCE(SUM(CASE WHEN verdict = 'schema_drift' THEN 1 ELSE 0 END), 0) as drift_count,
                COALESCE(SUM(CASE WHEN verdict = 'anomaly' THEN 1 ELSE 0 END), 0) as anomaly_count,
                COALESCE(SUM(CASE WHEN verdict = 'error' THEN 1 ELSE 0 END), 0) as error_count,
                COALESCE(ROUND(AVG(completeness), 4), 0.0) as avg_completeness,
                COALESCE(ROUND(AVG(latency_ms), 2), 0.0) as avg_latency_ms,
                COALESCE(ROUND(AVG(response_bytes), 1), 0.0) as avg_response_bytes
            FROM scrape_telemetry {where_clause}
        """, params)
        row = cursor.fetchone()
        res = dict(row) if row else {}
        total = res.get("total", 0)
        res["success_rate"] = round((res.get("ok_count", 0) / total) * 100, 2) if total > 0 else 100.0
        return res

    def get_sentry_invocation_rate(self, hours: int = 1) -> float:
        """Return percentage of recent attempts that triggered LLM Sentry escalation."""
        safe_hours = max(1, min(int(hours or 1), 8760))
        conn = self._get_conn()
        cursor = conn.execute("""
            SELECT
                COUNT(*) as total,
                COALESCE(SUM(CASE WHEN verdict IN ('schema_drift', 'anomaly') THEN 1 ELSE 0 END), 0) as sentry_count
            FROM scrape_telemetry
            WHERE ts >= strftime('%Y-%m-%dT%H:%M:%f', 'now', ?)
        """, [f"-{safe_hours} hours"])
        row = cursor.fetchone()
        if row and row["total"] > 0:
            return round((row["sentry_count"] / row["total"]) * 100, 2)
        return 0.0

    def get_field_missing_rates(self, platform: str, content_type: str = "post", hours: int = 168) -> Dict[str, float]:
        """
        Analyze which fields go missing most often for a given platform and content_type.
        Returns a dict of {field_name: missing_percentage}.
        """
        safe_hours = max(1, min(int(hours or 168), 8760))
        conn = self._get_conn()
        canonical_plat = normalize_platform_name(platform)
        cursor = conn.execute("""
            SELECT missing_fields
            FROM scrape_telemetry
            WHERE platform = ? AND content_type = ?
              AND ts >= strftime('%Y-%m-%dT%H:%M:%f', 'now', ?)
        """, (canonical_plat, content_type, f"-{safe_hours} hours"))
        rows = cursor.fetchall()
        total_samples = len(rows)
        if total_samples == 0:
            return {}

        missing_counts: Dict[str, int] = {}
        for row in rows:
            mf = row["missing_fields"]
            if mf:
                for f in mf.split(","):
                    f = f.strip()
                    if f:
                        missing_counts[f] = missing_counts.get(f, 0) + 1

        return {
            f: round((count / total_samples) * 100, 2)
            for f, count in sorted(missing_counts.items(), key=lambda x: x[1], reverse=True)
        }

    def get_recent_attempts(self, limit: int = 50, platform: str = None) -> List[Dict[str, Any]]:
        """Retrieve recent telemetry records for debugging or dashboard inspection."""
        safe_limit = max(1, min(int(limit or 50), 500))
        conn = self._get_conn()
        where_clause = ""
        params = []
        if platform:
            where_clause = "WHERE platform = ?"
            params.append(normalize_platform_name(platform))

        cursor = conn.execute(f"""
            SELECT id, ts, platform, target, content_type, tier_attempted,
                   http_status, response_bytes, latency_ms, completeness,
                   expected_fields, present_fields, missing_fields, verdict,
                   error_class, error_message, cookie_name, proxy_id,
                   worker_id, retry_count, session_bundle
            FROM scrape_telemetry
            {where_clause}
            ORDER BY id DESC
            LIMIT ?
        """, params + [safe_limit])
        return [dict(row) for row in cursor.fetchall()]


# ─── Process-wide Singleton ───
_telemetry_db: Optional[TelemetryDB] = None
_telemetry_lock = threading.Lock()

def get_telemetry_db(db_dir: str = "./data") -> TelemetryDB:
    """Lazy singleton providing access to the shared TelemetryDB."""
    global _telemetry_db
    if _telemetry_db is None:
        with _telemetry_lock:
            if _telemetry_db is None:
                _telemetry_db = TelemetryDB(db_dir)
    return _telemetry_db
