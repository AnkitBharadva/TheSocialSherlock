"""
Asynchronous HTTP Client for Osam ScrapeFleet REST API.
"""

from __future__ import annotations
import logging
import httpx
from typing import Dict, List, Any, Optional
from master.config import master_config_mgr

logger = logging.getLogger("trinetra.master.client_osam")


class OsamFleetClient:
    """Communicates with the decoupled Osam ScrapeFleet service."""

    def __init__(self, base_url: Optional[str] = None, timeout: float = 30.0):
        self.base_url = (base_url or master_config_mgr.current.osam_url).rstrip("/")
        self.timeout = timeout

    async def is_online(self) -> bool:
        """Check if Osam ScrapeFleet service is reachable."""
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                res = await client.get(f"{self.base_url}/api/jobs")
                return res.status_code == 200
        except Exception:
            return False

    async def dispatch_scrape(
        self,
        platform: str,
        target: str,
        max_posts: int = 15,
        max_comments: int = 10,
        download_media: bool = True,
        concurrency: int = 2,
        pacing: str = "balanced",
        proxy: Optional[str] = None,
        cookies: Optional[str] = None,
        is_hashtag: bool = False,
        all_posts: bool = False,
        all_comments: bool = False,
        scrape_stories: bool = False,
        scrape_highlights: bool = False,
        max_followers: int = 0,
        max_following: int = 0
    ) -> Dict[str, Any]:
        """Dispatch a single scraping job to Osam Fleet."""
        url = f"{self.base_url}/api/scrape"
        payload = {
            "platform": platform.lower(),
            "target": target.strip().lstrip("@").rstrip("/"),
            "max_posts": max_posts,
            "max_comments": max_comments,
            "download_media": download_media,
            "concurrency": concurrency,
            "pacing": pacing,
            "proxy": proxy,
            "cookies": cookies,
            "is_hashtag": is_hashtag,
            "all_posts": all_posts,
            "all_comments": all_comments,
            "scrape_stories": scrape_stories,
            "scrape_highlights": scrape_highlights,
            "max_followers": max_followers,
            "max_following": max_following
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            res = await client.post(url, json=payload)
            res.raise_for_status()
            return res.json()

    async def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get telemetry and stats for a specific scrape job."""
        url = f"{self.base_url}/api/jobs/{job_id}"
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                res = await client.get(url)
                if res.status_code == 200:
                    return res.json()
        except Exception as e:
            logger.debug(f"Error fetching job {job_id}: {e}")
        return None

    async def list_jobs(self) -> List[Dict[str, Any]]:
        """List all running and finished jobs."""
        url = f"{self.base_url}/api/jobs"
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                res = await client.get(url)
                if res.status_code == 200:
                    return res.json()
        except Exception as e:
            logger.debug(f"Error listing jobs: {e}")
        return []

    async def stop_job(self, job_id: str) -> bool:
        """Abort a running scrape job."""
        url = f"{self.base_url}/api/jobs/{job_id}/stop"
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                res = await client.post(url)
                return res.status_code == 200
        except Exception:
            return False

    async def stop_all_jobs(self) -> bool:
        """Abort all active scrape jobs."""
        url = f"{self.base_url}/api/jobs/stop-all"
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                res = await client.post(url)
                return res.status_code == 200
        except Exception:
            return False

    async def fetch_scraped_profile(self, platform: str, target: str) -> Optional[Dict[str, Any]]:
        """Fetch scraped profile metadata from Osam vault."""
        url = f"{self.base_url}/api/data/{platform}/{target}/profile"
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                res = await client.get(url)
                if res.status_code == 200:
                    return res.json()
        except Exception:
            pass
        return None

    async def fetch_scraped_posts(self, platform: str, target: str) -> List[Dict[str, Any]]:
        """Fetch scraped posts for a target from Osam vault."""
        url = f"{self.base_url}/api/data/{platform}/{target}/posts"
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                res = await client.get(url)
                if res.status_code == 200:
                    return res.json()
        except Exception:
            pass
        return []

    async def get_proxy_status(self) -> Dict[str, Any]:
        """Fetch Osam proxy inventory telemetry."""
        url = f"{self.base_url}/api/proxies"
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.get(url)
                if res.status_code == 200:
                    return res.json()
        except Exception:
            pass
        return {}

    async def get_cookie_status(self) -> Dict[str, Any]:
        """Fetch Osam cookie lease telemetry."""
        url = f"{self.base_url}/api/cookies/leases"
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.get(url)
                if res.status_code == 200:
                    return res.json()
        except Exception:
            pass
        return {}

    async def search_vault(self, query: str, platform: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
        """Query SQLite FTS5 index for posts, comments, profiles, and IOCs."""
        url = f"{self.base_url}/api/vault/search"
        params = {"q": query, "limit": limit}
        if platform:
            params["platform"] = platform
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.get(url, params=params)
                if res.status_code == 200:
                    return res.json().get("results", [])
        except Exception as e:
            logger.debug(f"Vault search failed: {e}")
        return []

    async def get_vault_entities_summary(self) -> Dict[str, Any]:
        """Fetch summary counts of extracted IOC entities across all platforms."""
        url = f"{self.base_url}/api/vault/entities/summary"
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.get(url)
                if res.status_code == 200:
                    return res.json()
        except Exception:
            pass
        return {}

    async def get_checkpoints(self) -> List[Dict[str, Any]]:
        """Fetch all scraping checkpoints and pagination watermarks."""
        url = f"{self.base_url}/api/checkpoints"
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.get(url)
                if res.status_code == 200:
                    return res.json()
        except Exception:
            pass
        return []

    async def get_network_graph(
        self,
        platform: Optional[str] = None,
        target: Optional[str] = None,
        max_nodes: int = 300,
        include_entities: bool = True
    ) -> Dict[str, Any]:
        """Fetch cross-target OSINT network correlation graph."""
        url = f"{self.base_url}/api/graph/network"
        params = {"max_nodes": max_nodes, "include_entities": str(include_entities).lower()}
        if platform:
            params["platform"] = platform
        if target:
            params["target"] = target
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                res = await client.get(url, params=params)
                if res.status_code == 200:
                    return res.json()
        except Exception as e:
            logger.debug(f"Failed to fetch network graph: {e}")
        return {"nodes": [], "edges": [], "metrics": {}}

    async def get_graph_stats(self) -> Dict[str, Any]:
        """Fetch global OSINT graph entity metrics."""
        url = f"{self.base_url}/api/graph/stats"
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.get(url)
                if res.status_code == 200:
                    return res.json()
        except Exception:
            pass
        return {}

    async def export_graph(self, export_format: str = "maltego", platform: Optional[str] = None) -> Optional[str]:
        """Export OSINT graph in standard forensic format (maltego, gephi_nodes, gephi_edges, gexf)."""
        url = f"{self.base_url}/api/export/graph/{export_format}"
        params = {}
        if platform:
            params["platform"] = platform
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                res = await client.get(url, params=params)
                if res.status_code == 200:
                    return res.text
        except Exception as e:
            logger.debug(f"Graph export failed: {e}")
        return None

    async def get_telemetry_stats(self) -> Dict[str, Any]:
        """Fetch scraping reliability telemetry metrics and success rates."""
        url = f"{self.base_url}/api/telemetry/stats"
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.get(url)
                if res.status_code == 200:
                    return res.json()
        except Exception:
            pass
        return {}

