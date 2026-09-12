"""
Compliant Search Engine Dork Query Generator & Executor.
Builds platform-specific 'site:' search queries and executes via compliant APIs
(Brave Search API, Bing Web Search API, Google CSE) to generate Tier C candidate handles.
Never scrapes Google SERP HTML directly.
"""

from __future__ import annotations
import logging
import re
from typing import Dict, List, Optional, Any, Set, Tuple
from urllib.parse import quote_plus, urlparse
import httpx

from news_aggregator_agent.config import config
from news_aggregator_agent.models.entity import CanonicalEntity
from news_aggregator_agent.models.handle import PlatformType, HandleScope, PlatformEvidence

logger = logging.getLogger(__name__)


class SearchDorkGenerator:
    """
    Generates and executes platform-specific site: dorks using compliant search APIs.
    """

    PLATFORMS_CONFIG = [
        (PlatformType.TELEGRAM, ["site:t.me", "site:telegram.me"]),
        (PlatformType.X, ["site:x.com", "site:twitter.com"]),
        (PlatformType.INSTAGRAM, ["site:instagram.com"]),
        (PlatformType.FACEBOOK, ["site:facebook.com"]),
        (PlatformType.YOUTUBE, ["site:youtube.com"]),
        (PlatformType.REDDIT, ["site:reddit.com/user", "site:reddit.com/u"]),
    ]

    def __init__(self, timeout: int = 12):
        self.timeout = timeout
        self.brave_key = config.osint_handle.brave_search_api_key
        self.bing_key = config.osint_handle.bing_search_api_key
        self.google_cse_key = config.osint_handle.google_cse_api_key
        self.google_cse_cx = config.osint_handle.google_cse_cx

    def generate_dork_queries(self, entity: CanonicalEntity) -> List[Tuple[PlatformType, str]]:
        """Generate targeted platform dork queries incorporating entity name, transliterations, and roles."""
        queries: List[Tuple[PlatformType, str]] = []
        name = entity.canonical_name
        role_or_aff = entity.roles[0] if entity.roles else (entity.parent_organizations[0] if entity.parent_organizations else "")

        names_to_query = [name]
        if entity.transliteration_variants:
            names_to_query.extend(entity.transliteration_variants[:2])

        for platform, site_prefixes in self.PLATFORMS_CONFIG:
            site_part = " OR ".join(site_prefixes)
            for n in set(names_to_query):
                if role_or_aff and platform in {PlatformType.X, PlatformType.FACEBOOK, PlatformType.TELEGRAM}:
                    q = f'({site_part}) "{n}" ("{role_or_aff}")'
                else:
                    q = f'({site_part}) "{n}"'
                queries.append((platform, q))

        return queries

    async def execute_dorks(self, entity: CanonicalEntity) -> List[Dict[str, Any]]:
        """
        Execute generated dork queries across compliant search APIs.
        Returns candidate dicts with Tier C evidence.
        """
        has_api_key = bool(self.brave_key or (self.google_cse_key and self.google_cse_cx) or self.bing_key)
        if not has_api_key:
            logger.info(f"No external search API keys configured (Brave/Google CSE/Bing); skipping site dorks for '{entity.canonical_name}'.")
            return []

        queries = self.generate_dork_queries(entity)
        results: List[Dict[str, Any]] = []
        seen_handles = set()

        import asyncio
        sem = asyncio.Semaphore(4)

        async def _run_query(client: httpx.AsyncClient, plat: PlatformType, q_str: str):
            async with sem:
                try:
                    return await self._query_search_provider(client, plat, q_str)
                except Exception as exc:
                    logger.debug(f"Search dork error ({q_str}): {exc}")
                    return []

        async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True, verify=True) as client:
            batch_results = await asyncio.gather(*[_run_query(client, p, q) for p, q in queries[:8]])
            for candidates in batch_results:
                for c in candidates:
                    key = (c["platform"], c["handle_name"].lower())
                    if key not in seen_handles:
                        seen_handles.add(key)
                        results.append(c)

        logger.info(f"SearchDorkGenerator discovered {len(results)} candidate handles for '{entity.canonical_name}'")
        return results

    async def _query_search_provider(
        self,
        client: httpx.AsyncClient,
        platform: PlatformType,
        query: str
    ) -> List[Dict[str, Any]]:
        """Query configured search API (Brave -> Google CSE -> Bing)."""
        # 1. Brave Search API
        if self.brave_key:
            return await self._query_brave(client, platform, query)

        # 2. Google Custom Search Engine
        if self.google_cse_key and self.google_cse_cx:
            return await self._query_google_cse(client, platform, query)

        # 3. Bing Web Search API
        if self.bing_key:
            return await self._query_bing(client, platform, query)

        return []

    async def _query_brave(
        self,
        client: httpx.AsyncClient,
        platform: PlatformType,
        query: str
    ) -> List[Dict[str, Any]]:
        """Query Brave Search API."""
        candidates = []
        url = "https://api.search.brave.com/res/v1/web/search"
        headers = {"X-Subscription-Token": self.brave_key, "Accept": "application/json"}
        try:
            r = await client.get(url, params={"q": query, "count": 5}, headers=headers)
            if r.status_code == 200:
                data = r.json()
                for item in data.get("web", {}).get("results", []):
                    res_url = item.get("url", "")
                    title = item.get("title", "")
                    desc = item.get("description", "")
                    h = self._extract_handle_from_url(res_url, platform)
                    if h:
                        evidence = PlatformEvidence(
                            signal="SITE_DORK",
                            tier="C",
                            source_url=res_url,
                            snippet=f"Brave Search Dork match ({query}): {title} - {desc[:150]}"
                        )
                        candidates.append({
                            "platform": platform.value,
                            "handle_name": h,
                            "profile_url": res_url,
                            "scope": HandleScope.PERSONAL.value,
                            "source_url": "brave_search_dork",
                            "evidence": evidence,
                            "evidence_list": [evidence]
                        })
        except Exception as exc:
            logger.debug(f"Brave search dork error: {exc}")
        return candidates

    async def _query_google_cse(
        self,
        client: httpx.AsyncClient,
        platform: PlatformType,
        query: str
    ) -> List[Dict[str, Any]]:
        """Query Google Programmable Search Engine API."""
        candidates = []
        url = "https://www.googleapis.com/customsearch/v1"
        params = {"key": self.google_cse_key, "cx": self.google_cse_cx, "q": query, "num": 5}
        try:
            r = await client.get(url, params=params)
            if r.status_code == 200:
                data = r.json()
                for item in data.get("items", []):
                    res_url = item.get("link", "")
                    title = item.get("title", "")
                    snippet = item.get("snippet", "")
                    h = self._extract_handle_from_url(res_url, platform)
                    if h:
                        evidence = PlatformEvidence(
                            signal="SITE_DORK",
                            tier="C",
                            source_url=res_url,
                            snippet=f"Google CSE Dork match ({query}): {title} - {snippet[:150]}"
                        )
                        candidates.append({
                            "platform": platform.value,
                            "handle_name": h,
                            "profile_url": res_url,
                            "scope": HandleScope.PERSONAL.value,
                            "source_url": "google_cse_dork",
                            "evidence": evidence,
                            "evidence_list": [evidence]
                        })
        except Exception as exc:
            logger.debug(f"Google CSE dork error: {exc}")
        return candidates

    async def _query_bing(
        self,
        client: httpx.AsyncClient,
        platform: PlatformType,
        query: str
    ) -> List[Dict[str, Any]]:
        """Query Bing Web Search API."""
        candidates = []
        url = "https://api.bing.microsoft.com/v7.0/search"
        headers = {"Ocp-Apim-Subscription-Key": self.bing_key}
        try:
            r = await client.get(url, params={"q": query, "count": 5}, headers=headers)
            if r.status_code == 200:
                data = r.json()
                for item in data.get("webPages", {}).get("value", []):
                    res_url = item.get("url", "")
                    name = item.get("name", "")
                    snippet = item.get("snippet", "")
                    h = self._extract_handle_from_url(res_url, platform)
                    if h:
                        evidence = PlatformEvidence(
                            signal="SITE_DORK",
                            tier="C",
                            source_url=res_url,
                            snippet=f"Bing Search Dork match ({query}): {name} - {snippet[:150]}"
                        )
                        candidates.append({
                            "platform": platform.value,
                            "handle_name": h,
                            "profile_url": res_url,
                            "scope": HandleScope.PERSONAL.value,
                            "source_url": "bing_search_dork",
                            "evidence": evidence,
                            "evidence_list": [evidence]
                        })
        except Exception as exc:
            logger.debug(f"Bing search dork error: {exc}")
        return candidates

    async def _query_ddg_fallback(
        self,
        client: httpx.AsyncClient,
        platform: PlatformType,
        query: str
    ) -> List[Dict[str, Any]]:
        """Query DuckDuckGo Instant Answer / HTML fallback."""
        candidates = []
        url = f"https://api.duckduckgo.com/?q={quote_plus(query)}&format=json"
        try:
            r = await client.get(url)
            if r.status_code == 200:
                data = r.json()
                results = data.get("Results", []) + data.get("RelatedTopics", [])
                for item in results:
                    first_url = item.get("FirstURL", "")
                    text = item.get("Text", "")
                    h = self._extract_handle_from_url(first_url, platform)
                    if h:
                        evidence = PlatformEvidence(
                            signal="SITE_DORK",
                            tier="C",
                            source_url=first_url,
                            snippet=f"Search match: {text[:150]}"
                        )
                        candidates.append({
                            "platform": platform.value,
                            "handle_name": h,
                            "profile_url": first_url,
                            "scope": HandleScope.PERSONAL.value,
                            "source_url": "search_dork_fallback",
                            "evidence": evidence,
                            "evidence_list": [evidence]
                        })
        except Exception as exc:
            logger.debug(f"Search dork fallback error: {exc}")
        return candidates

    def _extract_handle_from_url(self, url: str, platform: PlatformType) -> Optional[str]:
        """Extract clean handle from search result URL."""
        if not url:
            return None
        parsed = urlparse(url)
        path = parsed.path.strip("/").split("/")
        if not path or not path[-1]:
            return None

        handle = path[-1].lstrip("@")
        if handle in {"in", "user", "channel", "c", "pages", "group", "intent", "share", "post", "status", "explore"}:
            if len(path) >= 2:
                handle = path[-2].lstrip("@")
            else:
                return None

        if len(handle) < 3 or handle.lower() in {"home", "share", "terms", "privacy", "about", "contact", "login"}:
            return None

        return handle
