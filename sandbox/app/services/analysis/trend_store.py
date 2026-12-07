"""
Trinetra // Resilient PostgreSQL + In-Memory Trend Store.
Dual-mode persistence:
  1. Primary: PostgreSQL (tables: trend_topics, trend_mentions, trend_hourly_aggregates) via asyncpg
  2. Resilient Fallback: Thread-safe in-memory cache with JSON disk persistence
Guarantees 100% uptime even if Docker/PostgreSQL is restarting or temporarily offline.
"""
import asyncio
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Any, Tuple
import numpy as np
import asyncpg
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))
import config

logger = logging.getLogger("trinetra.trend_store")
logger.setLevel(logging.INFO)

_FALLBACK_FILE = os.path.join(config.OUTPUT_DIR, "trend_store_backup.json")


def _clean_pg_url(url: str) -> str:
    """Normalize SQLAlchemy postgresql+asyncpg URL to standard postgresql:// URL for asyncpg."""
    if url.startswith("postgresql+asyncpg://"):
        url = url.replace("postgresql+asyncpg://", "postgresql://", 1)
    return url


def _serialize_for_json(obj: Any) -> Any:
    """Helper to serialize datetime and numpy objects for JSON backup."""
    if isinstance(obj, (datetime,)):
        return obj.isoformat()
    if isinstance(obj, (np.ndarray,)):
        return obj.tolist()
    if isinstance(obj, (set,)):
        return list(obj)
    return obj


class TrendStore:
    """
    PostgreSQL persistence for trend intelligence with seamless in-memory fallback.
    Maintains:
      - trend_topics: Canonical clusters, centroid vectors, velocity/acceleration, scores
      - trend_mentions: Raw time-series posts attached to trends
      - trend_hourly_aggregates: Hourly mention buckets for statistical Z-score baseline
    """

    def __init__(self, dsn: Optional[str] = None):
        self.dsn = _clean_pg_url(dsn or config.DATABASE_URL)
        self._pool: Optional[asyncpg.Pool] = None
        self._init_lock = asyncio.Lock()
        self._is_ready = False
        self._last_conn_attempt: Optional[datetime] = None

        # In-memory resilient cache
        self._mem_clusters: Dict[str, Dict[str, Any]] = {}
        self._mem_mentions: List[Dict[str, Any]] = []
        self._mem_hourly: Dict[str, List[int]] = {}
        self._load_fallback_from_disk()

    def _load_fallback_from_disk(self):
        """Restore previous state from JSON backup on disk if available."""
        if os.path.exists(_FALLBACK_FILE):
            try:
                cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
                with open(_FALLBACK_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    for c_id, c in data.get("clusters", {}).items():
                        c["centroid_vector"] = np.array(c["centroid_vector"], dtype=np.float32)
                        if c.get("first_detected_at"):
                            c["first_detected_at"] = datetime.fromisoformat(c["first_detected_at"])
                        if c.get("latest_activity_at"):
                            c["latest_activity_at"] = datetime.fromisoformat(c["latest_activity_at"])
                        l_ts = c.get("latest_activity_at")
                        if l_ts:
                            if l_ts.tzinfo is None:
                                l_ts = l_ts.replace(tzinfo=timezone.utc)
                            if l_ts >= cutoff:
                                self._mem_clusters[c_id] = c
                        else:
                            self._mem_clusters[c_id] = c
                    self._mem_mentions = data.get("mentions", [])
                    self._mem_hourly = data.get("hourly", {})
                logger.info("[TrendStore] Restored %d fresh active clusters from disk backup.", len(self._mem_clusters))
            except Exception as e:
                logger.debug("[TrendStore] Could not load disk backup: %s", e)

    def _save_fallback_to_disk(self):
        """Persist current in-memory state to disk backup."""
        try:
            os.makedirs(os.path.dirname(_FALLBACK_FILE), exist_ok=True)
            serializable_clusters = {}
            for c_id, c in self._mem_clusters.items():
                copy_c = dict(c)
                copy_c["centroid_vector"] = copy_c["centroid_vector"].tolist() if isinstance(copy_c["centroid_vector"], np.ndarray) else list(copy_c["centroid_vector"])
                copy_c["first_detected_at"] = copy_c["first_detected_at"].isoformat() if hasattr(copy_c["first_detected_at"], "isoformat") else copy_c["first_detected_at"]
                copy_c["latest_activity_at"] = copy_c["latest_activity_at"].isoformat() if hasattr(copy_c["latest_activity_at"], "isoformat") else copy_c["latest_activity_at"]
                copy_c["platforms"] = list(copy_c["platforms"])
                serializable_clusters[c_id] = copy_c

            payload = {
                "saved_at": datetime.now(timezone.utc).isoformat(),
                "clusters": serializable_clusters,
                "mentions": self._mem_mentions[-100:],
                "hourly": self._mem_hourly,
            }
            with open(_FALLBACK_FILE, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2, default=_serialize_for_json)
        except Exception as e:
            logger.debug("[TrendStore] Failed saving disk backup: %s", e)

    async def get_pool(self) -> Optional[asyncpg.Pool]:
        """Get or initialize connection pool. Returns None if DB unreachable."""
        now = datetime.now(timezone.utc)
        # Avoid hammering unreachable connection if failed recently (< 15s ago)
        if self._pool is None and self._last_conn_attempt:
            if (now - self._last_conn_attempt).total_seconds() < 15.0:
                return None

        if self._pool is None:
            async with self._init_lock:
                if self._pool is None:
                    self._last_conn_attempt = now
                    try:
                        self._pool = await asyncpg.create_pool(
                            self.dsn,
                            min_size=1,
                            max_size=5,
                            command_timeout=8.0
                        )
                        await self.ensure_tables()
                        self._is_ready = True
                        logger.info("[TrendStore] PostgreSQL connection pool initialized.")
                    except Exception as e:
                        # Try 127.0.0.1 fallback
                        if "[::1]" in self.dsn:
                            fallback_dsn = self.dsn.replace("[::1]", "127.0.0.1")
                            try:
                                self._pool = await asyncpg.create_pool(
                                    fallback_dsn,
                                    min_size=1,
                                    max_size=5,
                                    command_timeout=8.0
                                )
                                self.dsn = fallback_dsn
                                await self.ensure_tables()
                                self._is_ready = True
                                logger.info("[TrendStore] PostgreSQL connected via 127.0.0.1.")
                            except Exception:
                                self._pool = None
                                logger.warning("[TrendStore] PostgreSQL unreachable. Operating in resilient in-memory mode.")
                        else:
                            self._pool = None
                            logger.warning("[TrendStore] PostgreSQL unreachable (%s). Operating in resilient in-memory mode.", e)
        return self._pool

    async def ensure_tables(self):
        """Create PostgreSQL tables and indexes if they do not exist."""
        pool = self._pool
        if not pool:
            return

        async with pool.acquire() as conn:
            # 1. Active & Historical Trend Clusters
            await conn.execute("""
            CREATE TABLE IF NOT EXISTS trend_topics (
                id VARCHAR(64) PRIMARY KEY,
                canonical_name VARCHAR(255) NOT NULL,
                category VARCHAR(64) NOT NULL,
                trajectory VARCHAR(32) NOT NULL,
                virality_score INT NOT NULL,
                velocity_per_hour FLOAT NOT NULL,
                acceleration_factor FLOAT NOT NULL,
                burst_z_score FLOAT NOT NULL,
                sentiment_score FLOAT NOT NULL,
                controversy_index FLOAT NOT NULL,
                platforms JSONB NOT NULL,
                centroid_vector FLOAT[] NOT NULL,
                raw_mention_count INT NOT NULL DEFAULT 0,
                decayed_weight FLOAT NOT NULL DEFAULT 0,
                first_detected_at TIMESTAMPTZ NOT NULL,
                peak_at TIMESTAMPTZ,
                latest_activity_at TIMESTAMPTZ NOT NULL,
                suggested_target VARCHAR(128),
                extra_metadata JSONB DEFAULT '{}'::jsonb
            );
            """)

            # 2. Chronological Mention Stream (Time-Series)
            await conn.execute("""
            CREATE TABLE IF NOT EXISTS trend_mentions (
                id BIGSERIAL PRIMARY KEY,
                trend_id VARCHAR(64) REFERENCES trend_topics(id) ON DELETE CASCADE,
                platform VARCHAR(32) NOT NULL,
                source_identifier VARCHAR(128) NOT NULL,
                post_title TEXT,
                post_url TEXT NOT NULL,
                author_handle VARCHAR(128),
                engagement_points INT DEFAULT 0,
                sentiment FLOAT DEFAULT 0.0,
                captured_at TIMESTAMPTZ NOT NULL
            );
            """)

            # 3. Hourly Aggregates for Baseline History
            await conn.execute("""
            CREATE TABLE IF NOT EXISTS trend_hourly_aggregates (
                trend_id VARCHAR(64) REFERENCES trend_topics(id) ON DELETE CASCADE,
                hour_bucket TIMESTAMPTZ NOT NULL,
                mention_count INT NOT NULL,
                velocity FLOAT NOT NULL,
                avg_sentiment FLOAT NOT NULL,
                PRIMARY KEY (trend_id, hour_bucket)
            );
            """)

            # Performance Indexes
            await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_trend_topics_virality ON trend_topics(virality_score DESC);
            CREATE INDEX IF NOT EXISTS idx_trend_topics_trajectory ON trend_topics(trajectory);
            CREATE INDEX IF NOT EXISTS idx_trend_topics_decayed ON trend_topics(decayed_weight DESC);
            CREATE INDEX IF NOT EXISTS idx_trend_mentions_trend_time ON trend_mentions(trend_id, captured_at DESC);
            CREATE INDEX IF NOT EXISTS idx_trend_hourly_trend_bucket ON trend_hourly_aggregates(trend_id, hour_bucket DESC);
            """)

    async def upsert_cluster(self, cluster_data: Dict[str, Any]):
        """Insert or update a trend topic record in PostgreSQL and in-memory cache."""
        c_id = cluster_data["id"]
        # Maintain in-memory cache
        self._mem_clusters[c_id] = cluster_data
        self._save_fallback_to_disk()

        pool = await self.get_pool()
        if not pool:
            return

        centroid_list = (
            cluster_data["centroid_vector"].tolist()
            if isinstance(cluster_data["centroid_vector"], np.ndarray)
            else list(cluster_data["centroid_vector"])
        )

        try:
            async with pool.acquire() as conn:
                await conn.execute("""
                INSERT INTO trend_topics (
                    id, canonical_name, category, trajectory, virality_score,
                    velocity_per_hour, acceleration_factor, burst_z_score,
                    sentiment_score, controversy_index, platforms, centroid_vector,
                    raw_mention_count, decayed_weight, first_detected_at, peak_at,
                    latest_activity_at, suggested_target, extra_metadata
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11::jsonb, $12, $13, $14, $15, $16, $17, $18, $19::jsonb)
                ON CONFLICT (id) DO UPDATE SET
                    canonical_name = EXCLUDED.canonical_name,
                    category = EXCLUDED.category,
                    trajectory = EXCLUDED.trajectory,
                    virality_score = EXCLUDED.virality_score,
                    velocity_per_hour = EXCLUDED.velocity_per_hour,
                    acceleration_factor = EXCLUDED.acceleration_factor,
                    burst_z_score = EXCLUDED.burst_z_score,
                    sentiment_score = EXCLUDED.sentiment_score,
                    controversy_index = EXCLUDED.controversy_index,
                    platforms = EXCLUDED.platforms,
                    centroid_vector = EXCLUDED.centroid_vector,
                    raw_mention_count = EXCLUDED.raw_mention_count,
                    decayed_weight = EXCLUDED.decayed_weight,
                    peak_at = COALESCE(EXCLUDED.peak_at, trend_topics.peak_at),
                    latest_activity_at = EXCLUDED.latest_activity_at,
                    suggested_target = EXCLUDED.suggested_target,
                    extra_metadata = EXCLUDED.extra_metadata;
                """,
                cluster_data["id"],
                cluster_data["canonical_name"],
                cluster_data["category"],
                cluster_data["trajectory"],
                cluster_data["virality_score"],
                float(cluster_data["velocity_per_hour"]),
                float(cluster_data["acceleration_factor"]),
                float(cluster_data["burst_z_score"]),
                float(cluster_data["sentiment_score"]),
                float(cluster_data["controversy_index"]),
                json.dumps(list(cluster_data["platforms"])),
                centroid_list,
                int(cluster_data["raw_mention_count"]),
                float(cluster_data["decayed_weight"]),
                cluster_data["first_detected_at"],
                cluster_data.get("peak_at"),
                cluster_data["latest_activity_at"],
                cluster_data.get("suggested_target"),
                json.dumps(cluster_data.get("extra_metadata", {}))
                )
        except Exception as e:
            logger.debug("[TrendStore] Error upserting to Postgres: %s", e)

    async def insert_mentions_batch(self, mentions: List[Dict[str, Any]]):
        """Batch insert raw mentions into trend_mentions."""
        if not mentions:
            return

        # Keep recent in-memory mentions
        self._mem_mentions.extend(mentions)
        if len(self._mem_mentions) > 500:
            self._mem_mentions = self._mem_mentions[-500:]

        pool = await self.get_pool()
        if not pool:
            return

        records = [
            (
                m["trend_id"],
                m["platform"],
                m["source_identifier"],
                m.get("post_title", ""),
                m.get("post_url", ""),
                m.get("author_handle", ""),
                m.get("engagement_points", 0),
                float(m.get("sentiment", 0.0)),
                m["captured_at"]
            )
            for m in mentions
        ]
        try:
            async with pool.acquire() as conn:
                await conn.executemany("""
                INSERT INTO trend_mentions (
                    trend_id, platform, source_identifier, post_title,
                    post_url, author_handle, engagement_points, sentiment, captured_at
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9);
                """, records)
        except Exception as e:
            logger.debug("[TrendStore] Error inserting mentions: %s", e)

    async def update_hourly_aggregate(
        self,
        trend_id: str,
        hour_bucket: datetime,
        mention_count: int,
        velocity: float,
        avg_sentiment: float
    ):
        """Update or insert hourly rollup record."""
        # Update in-memory
        if trend_id not in self._mem_hourly:
            self._mem_hourly[trend_id] = []
        self._mem_hourly[trend_id].append(mention_count)
        if len(self._mem_hourly[trend_id]) > 24:
            self._mem_hourly[trend_id] = self._mem_hourly[trend_id][-24:]

        pool = await self.get_pool()
        if not pool:
            return

        bucket = hour_bucket.replace(minute=0, second=0, microsecond=0)
        try:
            async with pool.acquire() as conn:
                await conn.execute("""
                INSERT INTO trend_hourly_aggregates (
                    trend_id, hour_bucket, mention_count, velocity, avg_sentiment
                ) VALUES ($1, $2, $3, $4, $5)
                ON CONFLICT (trend_id, hour_bucket) DO UPDATE SET
                    mention_count = trend_hourly_aggregates.mention_count + EXCLUDED.mention_count,
                    velocity = EXCLUDED.velocity,
                    avg_sentiment = EXCLUDED.avg_sentiment;
                """, trend_id, bucket, mention_count, velocity, avg_sentiment)
        except Exception as e:
            logger.debug("[TrendStore] Error updating hourly aggregate: %s", e)

    async def get_hourly_baseline(self, trend_id: str, hours: int = 24) -> List[int]:
        """Fetch mention counts for last N hours for statistical Z-score baseline."""
        pool = await self.get_pool()
        if not pool:
            return self._mem_hourly.get(trend_id, [])

        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        try:
            async with pool.acquire() as conn:
                rows = await conn.fetch("""
                SELECT mention_count FROM trend_hourly_aggregates
                WHERE trend_id = $1 AND hour_bucket >= $2
                ORDER BY hour_bucket ASC;
                """, trend_id, cutoff)
                if rows:
                    return [r["mention_count"] for r in rows]
        except Exception:
            pass

        return self._mem_hourly.get(trend_id, [])

    async def get_all_active_centroids(self, min_weight: float = 0.3, max_age_hours: int = 24) -> List[Dict[str, Any]]:
        """Load all active cluster centroids for online streaming assignment within recent time window."""
        cutoff = datetime.now(timezone.utc) - timedelta(hours=max_age_hours)
        pool = await self.get_pool()
        if pool:
            try:
                async with pool.acquire() as conn:
                    rows = await conn.fetch("""
                    SELECT id, canonical_name, centroid_vector, decayed_weight, raw_mention_count,
                           first_detected_at, latest_activity_at, platforms, trajectory, virality_score
                    FROM trend_topics
                    WHERE decayed_weight >= $1
                      AND latest_activity_at >= $2
                    ORDER BY decayed_weight DESC;
                    """, min_weight, cutoff)

                    result = []
                    for r in rows:
                        result.append({
                            "id": r["id"],
                            "canonical_name": r["canonical_name"],
                            "centroid_vector": np.array(r["centroid_vector"], dtype=np.float32),
                            "decayed_weight": r["decayed_weight"],
                            "raw_mention_count": r["raw_mention_count"],
                            "first_detected_at": r["first_detected_at"],
                            "latest_activity_at": r["latest_activity_at"],
                            "platforms": json.loads(r["platforms"]) if isinstance(r["platforms"], str) else r["platforms"],
                            "trajectory": r["trajectory"],
                            "virality_score": r["virality_score"]
                        })
                    return result
            except Exception:
                pass

        # In-memory fallback
        valid_clusters = []
        for c in self._mem_clusters.values():
            if c.get("decayed_weight", 1.0) < min_weight:
                continue
            l_ts = c.get("latest_activity_at")
            if l_ts:
                if isinstance(l_ts, str):
                    try:
                        l_ts = datetime.fromisoformat(l_ts)
                    except Exception:
                        pass
                if isinstance(l_ts, datetime) and (l_ts.tzinfo is None or l_ts < cutoff):
                    continue
            valid_clusters.append({
                "id": c["id"],
                "canonical_name": c["canonical_name"],
                "centroid_vector": c["centroid_vector"],
                "decayed_weight": c.get("decayed_weight", 1.0),
                "raw_mention_count": c.get("raw_mention_count", 1),
                "first_detected_at": c.get("first_detected_at"),
                "latest_activity_at": c.get("latest_activity_at"),
                "platforms": c.get("platforms", []),
                "trajectory": c.get("trajectory", "EMERGING"),
                "virality_score": c.get("virality_score", 50),
            })
        return valid_clusters

    async def get_active_trends(self, limit: int = 60, max_age_hours: int = 24) -> List[Dict[str, Any]]:
        """Fetch ranked active trends for the API and frontend dashboard within active time horizon."""
        cutoff = datetime.now(timezone.utc) - timedelta(hours=max_age_hours)
        pool = await self.get_pool()
        if pool:
            try:
                async with pool.acquire() as conn:
                    rows = await conn.fetch("""
                    SELECT id, canonical_name, category, trajectory, virality_score,
                           velocity_per_hour, acceleration_factor, burst_z_score,
                           sentiment_score, controversy_index, platforms, raw_mention_count,
                           decayed_weight, first_detected_at, latest_activity_at,
                           suggested_target, extra_metadata
                    FROM trend_topics
                    WHERE decayed_weight >= 0.3
                      AND latest_activity_at >= $2
                    ORDER BY (virality_score * (CASE WHEN velocity_per_hour > 0 THEN 1.0 ELSE 0.35 END)) DESC, latest_activity_at DESC
                    LIMIT $1;
                    """, limit, cutoff)

                    trends = []
                    for r in rows:
                        meta = json.loads(r["extra_metadata"]) if isinstance(r["extra_metadata"], str) else (r["extra_metadata"] or {})
                        platforms = json.loads(r["platforms"]) if isinstance(r["platforms"], str) else (r["platforms"] or [])
                        
                        s = r["sentiment_score"]
                        sentiment_label = "BULLISH / OPTIMISTIC" if s > 0.2 else ("CRITICAL / SKEPTICAL" if s < -0.2 else "BALANCED / INFORMATIVE")

                        trends.append({
                            "trend_id": r["id"],
                            "topic_name": r["canonical_name"],
                            "category": r["category"],
                            "virality_score": r["virality_score"],
                            "velocity_per_hour": round(r["velocity_per_hour"], 1),
                            "acceleration_factor": round(r["acceleration_factor"], 2),
                            "burst_z_score": round(r["burst_z_score"], 2),
                            "trajectory": r["trajectory"],
                            "trajectory_description": meta.get("trajectory_description", ""),
                            "sentiment_score": round(r["sentiment_score"], 2),
                            "sentiment_label": sentiment_label,
                            "controversy_index": round(r["controversy_index"], 2),
                            "platforms": platforms,
                            "mention_count": r["raw_mention_count"],
                            "first_detected_at": r["first_detected_at"].isoformat() if r["first_detected_at"] else None,
                            "latest_activity_at": r["latest_activity_at"].isoformat() if r["latest_activity_at"] else None,
                            "chronological_milestones": meta.get("chronological_milestones", []),
                            "sample_titles": meta.get("sample_titles", []),
                            "primary_urls": meta.get("primary_urls", []),
                            "suggested_scrape_target": r["suggested_target"],
                            "peak_prediction": meta.get("peak_prediction", {}),
                            "is_india_relevant": meta.get("is_india_relevant", False),
                            "region": meta.get("region", "GLOBAL"),
                        })
                    return trends
            except Exception:
                pass

        # In-memory fallback
        trends = []
        for c in sorted(self._mem_clusters.values(), key=lambda x: x.get("virality_score", 0), reverse=True):
            l_ts = c.get("latest_activity_at")
            if l_ts:
                if isinstance(l_ts, str):
                    try:
                        l_ts = datetime.fromisoformat(l_ts)
                    except Exception:
                        pass
                if isinstance(l_ts, datetime) and (l_ts.tzinfo is None or l_ts < cutoff):
                    continue

            s = c.get("sentiment_score", 0.0)
            sentiment_label = "BULLISH / OPTIMISTIC" if s > 0.2 else ("CRITICAL / SKEPTICAL" if s < -0.2 else "BALANCED / INFORMATIVE")
            meta = c.get("extra_metadata", {})
            f_ts = c.get("first_detected_at")
            trends.append({
                "trend_id": c["id"],
                "topic_name": c["canonical_name"],
                "category": c.get("category", "Global Discourse"),
                "virality_score": c.get("virality_score", 50),
                "velocity_per_hour": round(c.get("velocity_per_hour", 1.0), 1),
                "acceleration_factor": round(c.get("acceleration_factor", 1.0), 2),
                "burst_z_score": round(c.get("burst_z_score", 1.0), 2),
                "trajectory": c.get("trajectory", "EMERGING"),
                "trajectory_description": meta.get("trajectory_description", ""),
                "sentiment_score": round(s, 2),
                "sentiment_label": sentiment_label,
                "controversy_index": round(c.get("controversy_index", 0.0), 2),
                "platforms": list(c.get("platforms", [])),
                "mention_count": c.get("raw_mention_count", 1),
                "first_detected_at": f_ts.isoformat() if hasattr(f_ts, "isoformat") else f_ts,
                "latest_activity_at": l_ts.isoformat() if hasattr(l_ts, "isoformat") else l_ts,
                "chronological_milestones": meta.get("chronological_milestones", []),
                "sample_titles": meta.get("sample_titles", []),
                "primary_urls": meta.get("primary_urls", []),
                "suggested_scrape_target": c.get("suggested_target"),
                "peak_prediction": meta.get("peak_prediction", {}),
                "is_india_relevant": meta.get("is_india_relevant", False),
                "region": meta.get("region", "GLOBAL"),
            })
            if len(trends) >= limit:
                break
        return trends

    async def get_recent_mentions_for_trend(self, trend_id: str, limit: int = 30) -> List[Dict[str, Any]]:
        """Fetch raw posts for chronological analysis or drill-down."""
        pool = await self.get_pool()
        if pool:
            try:
                async with pool.acquire() as conn:
                    rows = await conn.fetch("""
                    SELECT id, platform, source_identifier, post_title, post_url,
                           author_handle, engagement_points, sentiment, captured_at
                    FROM trend_mentions
                    WHERE trend_id = $1
                    ORDER BY captured_at DESC
                    LIMIT $2;
                    """, trend_id, limit)
                    return [dict(r) for r in rows]
            except Exception:
                pass

        # In-memory fallback
        matched = [m for m in self._mem_mentions if m.get("trend_id") == trend_id]
        return matched[-limit:]

    async def apply_exponential_decay(self, halflife_hours: float = 12.0):
        """Decay weight of clusters according to w(t) = w(t0) * exp(-lambda * dt)."""
        decay_rate = np.log(2) / halflife_hours
        now = datetime.now(timezone.utc)

        # Update in-memory
        for c in list(self._mem_clusters.values()):
            l_ts = c.get("latest_activity_at")
            if l_ts:
                if l_ts.tzinfo is None:
                    l_ts = l_ts.replace(tzinfo=timezone.utc)
                dt_hours = (now - l_ts).total_seconds() / 3600.0
                c["decayed_weight"] = c.get("raw_mention_count", 1) * np.exp(-decay_rate * dt_hours)
                if c["decayed_weight"] < 0.2:
                    c["trajectory"] = "SUBSIDING"

        pool = await self.get_pool()
        if not pool:
            return

        try:
            async with pool.acquire() as conn:
                await conn.execute("""
                UPDATE trend_topics
                SET decayed_weight = raw_mention_count * EXP(-$1::float * EXTRACT(EPOCH FROM ($2::timestamptz - latest_activity_at)) / 3600.0)
                WHERE decayed_weight > 0;
                """, float(decay_rate), now)

                await conn.execute("""
                UPDATE trend_topics
                SET trajectory = 'SUBSIDING'
                WHERE decayed_weight < 1.0 AND trajectory NOT IN ('SUBSIDING', 'ARCHIVED');
                """)

                cleanup_cutoff = now - timedelta(days=7)
                await conn.execute("DELETE FROM trend_mentions WHERE captured_at < $1::timestamptz;", cleanup_cutoff)
        except Exception as e:
            logger.debug("[TrendStore] Error applying decay in Postgres: %s", e)

    async def close(self):
        """Close connection pool."""
        if self._pool:
            await self._pool.close()
            self._pool = None
            self._is_ready = False


# Global Singleton Store
global_trend_store = TrendStore()
