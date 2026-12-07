"""
Trinetra // Continuous Streaming Ingestion Daemon.
Periodically polls priority social targets (X, Telegram, etc.), ingesting new posts
into the Tri-Store (PostgreSQL + FalkorDB + Qdrant).
Runs as a resilient background task inside FastAPI lifespan.
"""
import asyncio
import logging
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional

logger = logging.getLogger("trinetra.streaming_daemon")


class StreamingDaemon:
    """Background daemon that continuously monitors priority social targets."""

    def __init__(self):
        self._running = False
        self._targets: List[Dict[str, Any]] = [
            {"platform": "x", "target": "PMOIndia", "max_posts": 10},
            {"platform": "telegram", "target": "t.me/indiannavy_official", "max_posts": 10},
        ]
        self._task: Optional[asyncio.Task] = None
        self._last_run: Optional[datetime] = None

    async def start(self, poll_interval_seconds: int = 900):
        """Start the daemon loop (polls every 15 minutes by default)."""
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._loop(poll_interval_seconds))
        logger.info(f"[StreamingDaemon] Started continuous polling loop ({poll_interval_seconds}s interval).")

    async def stop(self):
        """Stop the background loop."""
        self._running = False
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("[StreamingDaemon] Stopped.")

    def add_target(self, platform: str, target: str, max_posts: int = 10) -> bool:
        """Register a new live tracking target with bounds enforcement."""
        clean_target = target.strip()
        clean_platform = platform.lower().strip()
        if len(self._targets) >= 50:
            logger.warning("[StreamingDaemon] Target list maximum limit (50) reached. Rejecting registration.")
            return False
        for t in self._targets:
            if t["platform"] == clean_platform and t["target"].lower() == clean_target.lower():
                return True  # Already registered
        self._targets.append({
            "platform": clean_platform,
            "target": clean_target,
            "max_posts": min(50, max(1, max_posts))
        })
        logger.info(f"[StreamingDaemon] Registered target {clean_platform}:{clean_target}")
        return True

    def get_status(self) -> Dict[str, Any]:
        """Return daemon operational metrics."""
        return {
            "running": self._running,
            "target_count": len(self._targets),
            "targets": self._targets,
            "last_run": self._last_run.isoformat() if self._last_run else None,
        }

    async def _loop(self, interval: int):
        # Initial sleep to allow backend startup and DB connections to settle
        await asyncio.sleep(10)
        while self._running:
            try:
                await self._poll_cycle()
                self._last_run = datetime.now(timezone.utc)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"[StreamingDaemon] Error during poll cycle: {e}")
            await asyncio.sleep(interval)

    async def _poll_cycle(self):
        if not self._targets:
            return
        from app.scrapers.social.osam_bridge import osam_bridge
        logger.info(f"[StreamingDaemon] Executing poll cycle across {len(self._targets)} targets...")
        for t in list(self._targets):
            if not self._running:
                break
            try:
                logger.info(f"[StreamingDaemon] Ingesting telemetry: {t['platform']} {t['target']}")
                await osam_bridge.scrape_target_profile(
                    platform=t["platform"],
                    target=t["target"],
                    max_posts=t.get("max_posts", 10),
                    max_comments=5,
                    pacing="stealth",
                )
            except Exception as exc:
                logger.warning(f"[StreamingDaemon] Target {t['target']} failed: {exc}")


streaming_daemon = StreamingDaemon()
