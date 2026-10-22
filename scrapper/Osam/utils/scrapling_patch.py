"""
Scrapling & Playwright Memory Management Patch.
Defends against Playwright Response GC / unbounded heap growth exceptions during heavy crawling.
"""
import gc
import logging

logger = logging.getLogger("scrapling.patch")


def clean_memory():
    """Trigger Python garbage collection to free detached browser handles."""
    try:
        gc.collect()
    except Exception as e:
        logger.debug(f"GC collection notice: {e}")
