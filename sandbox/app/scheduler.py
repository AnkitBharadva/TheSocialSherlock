"""
Background Scheduler — Periodically re-crawls all active Targets.
Uses APScheduler to fire every 60 minutes inside the FastAPI process.
"""
import asyncio
import logging
from datetime import datetime, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy import select
import config

logger = logging.getLogger("scheduler")
logger.setLevel(logging.INFO)

# Module-level scheduler instance
_scheduler: AsyncIOScheduler | None = None


async def run_scheduled_crawl():
    """
    Fetch all active Targets from Postgres and run the pipeline for each.
    Deduplication is handled by the storage node via content_hash.
    """
    from app.db.database import AsyncSessionLocal
    from app.db.schemas import Target, ScanResult, ScanStatus
    from app.graph.workflow import run_pipeline

    logger.info("=" * 50)
    logger.info("[Scheduler] Starting crawl cycle at %s", datetime.now(timezone.utc).isoformat())

    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(Target).where(Target.is_active == True)
            )
            targets = result.scalars().all()

        if not targets:
            logger.info("[Scheduler] No active targets found. Skipping.")
            return

        logger.info("[Scheduler] Found %d active targets to crawl", len(targets))

        # Run pipelines concurrently, max 3 at a time
        semaphore = asyncio.Semaphore(3)
        results_summary = {"success": 0, "skipped": 0, "failed": 0}

        async def crawl_one(target):
            async with semaphore:
                url = target.url
                try:
                    logger.info("[Scheduler] Crawling: %s", url)
                    result = await run_pipeline(url)
                    errors = result.get("errors", [])
                    if errors:
                        logger.warning("[Scheduler] %s completed with errors: %s", url, errors)
                        results_summary["failed"] += 1
                    else:
                        results_summary["success"] += 1
                        logger.info("[Scheduler] ✅ %s completed", url)
                except Exception as e:
                    logger.error("[Scheduler] ❌ %s failed: %s", url, str(e))
                    results_summary["failed"] += 1

        tasks = [crawl_one(t) for t in targets]
        await asyncio.gather(*tasks, return_exceptions=True)

        logger.info(
            "[Scheduler] Crawl cycle complete — Success: %d, Failed: %d",
            results_summary["success"],
            results_summary["failed"],
        )

    except Exception as e:
        logger.error("[Scheduler] Crawl cycle crashed: %s", str(e))


def start_scheduler(interval_minutes: int = 60, run_immediately: bool = True):
    """Start the background scheduler. Call from FastAPI lifespan startup."""
    global _scheduler

    if _scheduler is not None:
        logger.warning("[Scheduler] Already running, skipping start.")
        return

    _scheduler = AsyncIOScheduler()
    _scheduler.add_job(
        run_scheduled_crawl,
        trigger=IntervalTrigger(minutes=interval_minutes),
        id="osint_crawl_cycle",
        name="OSINT Scheduled Crawl",
        replace_existing=True,
        max_instances=1,  # Never overlap crawl cycles
    )

    # Add Continuous Real-Time Trend & Topic Detection (configurable interval)
    from app.services.analysis.semantic_trend_engine import global_semantic_engine
    trend_min = getattr(config, "TREND_INTERVAL_MIN", 15)
    _scheduler.add_job(
        global_semantic_engine.run_trend_detection_cycle,
        trigger=IntervalTrigger(minutes=trend_min),
        id="trend_detection_cycle",
        name="Real-Time Trend & Topic Detection",
        replace_existing=True,
        max_instances=1,
    )
    _scheduler.start()
    logger.info("[Scheduler] Started — crawling every %d min, semantic trend detection every %d min", interval_minutes, trend_min)

    # Fire the first crawl immediately so user doesn't wait
    if run_immediately:
        asyncio.create_task(_fire_initial_crawl())


async def _fire_initial_crawl():
    """Wait a few seconds after startup, then run the first crawl & trend detection."""
    await asyncio.sleep(5)  # Let the app finish initializing
    logger.info("[Scheduler] Running initial crawl & semantic trend detection cycle...")
    from app.services.analysis.semantic_trend_engine import global_semantic_engine
    await asyncio.gather(
        run_scheduled_crawl(),
        global_semantic_engine.run_trend_detection_cycle(),
        return_exceptions=True
    )


def stop_scheduler():
    """Stop the background scheduler. Call from FastAPI lifespan shutdown."""
    global _scheduler
    if _scheduler:
        _scheduler.shutdown(wait=False)
        _scheduler = None
        logger.info("[Scheduler] Stopped.")
