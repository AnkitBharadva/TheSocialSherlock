"""
Asynchronous HTTP Client for news_aggregator_agent REST API.
"""

from __future__ import annotations
import logging
import httpx
from typing import Dict, List, Any, Optional
from master.config import master_config_mgr

logger = logging.getLogger("trinetra.master.client_news")


class NewsAgentClient:
    """Communicates with the decoupled news_aggregator_agent service."""

    def __init__(self, base_url: Optional[str] = None, timeout: float = 300.0):
        self.base_url = (base_url or master_config_mgr.current.news_agent_url).rstrip("/")
        self.timeout = timeout

    async def is_online(self) -> bool:
        """Check if news_aggregator_agent service is reachable."""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.get(f"{self.base_url}/docs")
                return res.status_code == 200
        except Exception:
            return False

    async def discover_topic(
        self,
        topic: str,
        limit: int = 15,
        concurrency: int = 5
    ) -> Dict[str, Any]:
        """Trigger news topic discovery and entity resolution."""
        url = f"{self.base_url}/api/ingest/topic"
        payload = {
            "topic": topic,
            "limit": limit,
            "concurrency": concurrency
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                res = await client.post(url, json=payload)
                res.raise_for_status()
                return res.json()
        except httpx.TimeoutException:
            logger.warning(f"Discovery request to {url} timed out after {self.timeout}s.")
            return {"status": "timeout", "metrics": {}, "clusters": [], "entities": []}
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error from news agent: {e.response.status_code} - {e.response.text}")
            raise RuntimeError(f"News agent returned HTTP {e.response.status_code}: {e.response.text}") from e
        except Exception as e:
            logger.error(f"Connection error to news agent: {e}")
            raise RuntimeError(f"Failed to communicate with news aggregator: {e}") from e


    async def discover_feed(
        self,
        feed_url: str,
        limit: int = 20,
        concurrency: int = 5
    ) -> Dict[str, Any]:
        """Trigger news discovery from direct RSS feed."""
        url = f"{self.base_url}/api/ingest/feed"
        payload = {
            "feed_url": feed_url,
            "limit": limit,
            "concurrency": concurrency
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            res = await client.post(url, json=payload)
            res.raise_for_status()
            return res.json()

    async def fetch_entities(self) -> List[Dict[str, Any]]:
        """Fetch all confirmed/discovered canonical entities."""
        url = f"{self.base_url}/api/entities"
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(url)
            res.raise_for_status()
            return res.json()

    async def fetch_handles(self) -> List[Dict[str, Any]]:
        """Fetch all resolved social media handles."""
        url = f"{self.base_url}/api/handles"
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(url)
            res.raise_for_status()
            return res.json()

    async def fetch_entity_dossier(self, entity_id: str) -> Dict[str, Any]:
        """Fetch 360-degree intelligence dossier for an entity."""
        url = f"{self.base_url}/api/entities/{entity_id}/dossier"
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(url)
            res.raise_for_status()
            return res.json()

    async def fetch_pending_hitl(self) -> List[Dict[str, Any]]:
        """Fetch active HITL review items."""
        url = f"{self.base_url}/api/hitl/pending"
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(url)
            res.raise_for_status()
            return res.json()

    async def submit_hitl_decision(
        self,
        item_id: str,
        decision: str,
        reviewer_id: str = "master_operator",
        notes: Optional[str] = None
    ) -> Dict[str, Any]:
        """Submit HITL review decision."""
        url = f"{self.base_url}/api/hitl/review"
        payload = {
            "item_id": item_id,
            "decision": decision,
            "reviewer_id": reviewer_id,
            "notes_or_reason": notes
        }
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.post(url, json=payload)
            res.raise_for_status()
            return res.json()

    async def fetch_db_stats(self) -> Dict[str, Any]:
        """Fetch SQLite database statistics."""
        url = f"{self.base_url}/api/db/stats"
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.get(url)
                if res.status_code == 200:
                    return res.json()
        except Exception:
            pass
        return {}
