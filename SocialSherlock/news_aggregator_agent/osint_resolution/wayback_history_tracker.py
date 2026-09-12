"""
Wayback Machine Historical CDX Archive Tracker.
Queries the Internet Archive Wayback Machine CDX API to determine bi-temporal validity anchors:
- valid_from: Earliest recorded active snapshot timestamp.
- valid_to: Timestamp of deletion/rename (HTTP 404) or None if currently active.
"""

from __future__ import annotations
import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any, Tuple
from urllib.parse import quote_plus
import httpx

from news_aggregator_agent.config import config
from news_aggregator_agent.models.handle import SocialHandle

logger = logging.getLogger(__name__)


class WaybackHistoryTracker:
    """
    Connects to Internet Archive Wayback CDX API for historical timeline grounding.
    """

    CDX_API_URL = "https://web.archive.org/cdx/search/cdx"

    def __init__(self, timeout: int = 10):
        self.timeout = timeout
        self.cdx_url = config.osint_handle.wayback_cdx_url or self.CDX_API_URL

    async def track_handle_history(
        self,
        profile_url: str
    ) -> Tuple[Optional[datetime], Optional[datetime]]:
        """
        Query Wayback CDX API to resolve (valid_from, valid_to) timestamps.
        Returns: (valid_from, valid_to)
        """
        if not profile_url or not profile_url.startswith("http"):
            return None, None

        params = {
            "url": profile_url,
            "output": "json",
            "fl": "timestamp,statuscode,original",
            "limit": "50",
            "collapse": "timestamp:6"  # Collapse to monthly snapshots
        }

        try:
            async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True, verify=True) as client:
                r = await client.get(self.cdx_url, params=params)
                if r.status_code == 200:
                    data = r.json()
                    if len(data) > 1:  # First row is column headers
                        rows = data[1:]
                        earliest_ts = None
                        latest_active_ts = None
                        deleted_ts = None

                        for row in rows:
                            if len(row) >= 2:
                                ts_str, status = row[0], row[1]
                                try:
                                    dt = datetime.strptime(ts_str[:14], "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
                                except Exception:
                                    continue

                                if status in {"200", "301", "302"}:
                                    if earliest_ts is None:
                                        earliest_ts = dt
                                    latest_active_ts = dt
                                elif status in {"404", "410"}:
                                    if latest_active_ts and dt > latest_active_ts:
                                        deleted_ts = dt

                        valid_from = earliest_ts
                        valid_to = deleted_ts if (deleted_ts and latest_active_ts and deleted_ts > latest_active_ts) else None
                        logger.info(f"Wayback history for {profile_url}: valid_from={valid_from}, valid_to={valid_to}")
                        return valid_from, valid_to
        except Exception as exc:
            logger.debug(f"Wayback CDX API tracking skipped for {profile_url}: {exc}")

        return None, None
