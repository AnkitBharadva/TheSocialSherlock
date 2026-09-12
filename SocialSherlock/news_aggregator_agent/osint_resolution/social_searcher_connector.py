"""
Social Searcher OSINT Connector (https://www.social-searcher.com/).
Automated query connector to discover candidate social profiles and mentions across
Twitter/X, Facebook, YouTube, Instagram, Reddit, and web sources.
"""

from __future__ import annotations
import logging
import re
from typing import Dict, List, Optional, Any, Tuple
from urllib.parse import quote_plus, urlparse
import httpx

from news_aggregator_agent.config import config
from news_aggregator_agent.models.entity import CanonicalEntity
from news_aggregator_agent.models.handle import PlatformType, HandleScope, PlatformEvidence

logger = logging.getLogger(__name__)


class SocialSearcherConnector:
    """
    Automated connector for Social Searcher (https://www.social-searcher.com/).
    Queries Social Searcher API v2 (or web search endpoint) for social posts, user handles,
    and profile mentions for an entity.
    """

    NETWORK_MAP = {
        "twitter": PlatformType.X,
        "x": PlatformType.X,
        "facebook": PlatformType.FACEBOOK,
        "youtube": PlatformType.YOUTUBE,
        "instagram": PlatformType.INSTAGRAM,
        "reddit": PlatformType.REDDIT,
        "telegram": PlatformType.TELEGRAM,
    }

    def __init__(self, timeout: int = 12):
        self.timeout = timeout
        self.api_key = config.osint_handle.social_searcher_api_key
        self.base_url = config.osint_handle.social_searcher_base_url
        self.headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 "
                "(Trinetra OSINT Discovery Engine/2.0)"
            ),
            "Accept": "application/json, text/html, */*",
        }

    async def search_social_profiles(
        self,
        entity: CanonicalEntity,
        networks: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Search for candidate handles and social footprint using Social Searcher.
        Returns candidate dicts with Tier C evidence.
        """
        results: List[Dict[str, Any]] = []
        queries_to_run = [entity.canonical_name]
        
        # Include primary transliteration or top alias if available
        if entity.transliteration_variants:
            queries_to_run.append(entity.transliteration_variants[0])
        elif entity.aliases:
            queries_to_run.append(entity.aliases[0])

        seen_handles = set()

        async with httpx.AsyncClient(headers=self.headers, timeout=self.timeout, follow_redirects=True) as client:
            for q in set(queries_to_run):
                # 1. Try Social Searcher API if key configured
                if self.api_key:
                    api_candidates = await self._query_api(client, q, networks)
                    for c in api_candidates:
                        key = (c["platform"], c["handle_name"].lower())
                        if key not in seen_handles:
                            seen_handles.add(key)
                            results.append(c)

                # 2. Query web endpoint fallback
                web_candidates = await self._query_web_search(client, q)
                for c in web_candidates:
                    key = (c["platform"], c["handle_name"].lower())
                    if key not in seen_handles:
                        seen_handles.add(key)
                        results.append(c)

        logger.info(f"SocialSearcherConnector discovered {len(results)} candidate handles for '{entity.canonical_name}'")
        return results

    async def _query_api(
        self,
        client: httpx.AsyncClient,
        query: str,
        networks: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """Query Social Searcher API v2 endpoint."""
        candidates: List[Dict[str, Any]] = []
        target_networks = ",".join(networks or ["twitter", "facebook", "youtube", "instagram", "reddit"])
        endpoint = f"{self.base_url}/search"
        params = {
            "q": query,
            "key": self.api_key,
            "network": target_networks,
            "limit": 20
        }

        try:
            r = await client.get(endpoint, params=params)
            if r.status_code == 200:
                data = r.json()
                posts = data.get("posts", [])
                for post in posts:
                    network = str(post.get("network", "")).lower()
                    platform = self.NETWORK_MAP.get(network)
                    if not platform:
                        continue

                    user_info = post.get("user", {})
                    user_url = user_info.get("url", "")
                    user_name = user_info.get("name", "") or user_info.get("screenname", "")
                    handle_name = self._extract_handle_from_url_or_screenname(user_url, user_name, platform)

                    if handle_name and len(handle_name) >= 3:
                        text_snippet = post.get("text", "")[:200]
                        source_url = post.get("url") or user_url or f"https://www.social-searcher.com/search-users/?q={quote_plus(query)}"
                        
                        evidence = PlatformEvidence(
                            signal="SOCIAL_SEARCHER",
                            tier="C",
                            source_url=source_url,
                            snippet=f"Social Searcher post/profile match: {user_name} (@{handle_name}) - {text_snippet}"
                        )

                        candidates.append({
                            "platform": platform.value,
                            "handle_name": handle_name,
                            "profile_url": user_url or self._build_profile_url(platform, handle_name),
                            "scope": HandleScope.PERSONAL.value,
                            "source_url": "social_searcher_api",
                            "evidence": evidence,
                            "evidence_list": [evidence]
                        })
        except Exception as exc:
            logger.debug(f"Social Searcher API lookup exception: {exc}")

        return candidates

    async def _query_web_search(
        self,
        client: httpx.AsyncClient,
        query: str
    ) -> List[Dict[str, Any]]:
        """Query Social Searcher web user search interface."""
        candidates: List[Dict[str, Any]] = []
        search_url = f"https://www.social-searcher.com/search-users/?q={quote_plus(query)}"

        try:
            r = await client.get(search_url)
            if r.status_code == 200:
                # Extract social links from page
                text = r.text
                for pattern, platform in [
                    (r"(?:twitter\.com|x\.com)/([A-Za-z0-9_]{1,15})", PlatformType.X),
                    (r"instagram\.com/([A-Za-z0-9_.]{3,30})", PlatformType.INSTAGRAM),
                    (r"facebook\.com/([A-Za-z0-9_.]{3,50})", PlatformType.FACEBOOK),
                    (r"youtube\.com/@([A-Za-z0-9_.-]{3,40})", PlatformType.YOUTUBE),
                    (r"reddit\.com/u(?:ser)?/([A-Za-z0-9_-]{3,30})", PlatformType.REDDIT),
                    (r"t\.me/([A-Za-z0-9_]{3,32})", PlatformType.TELEGRAM),
                ]:
                    for match in re.finditer(pattern, text, re.IGNORECASE):
                        handle = match.group(1).strip().lstrip("@")
                        if handle.lower() in {"search", "home", "about", "contact", "login", "signup", "terms", "privacy", "users", "search-users"}:
                            continue

                        evidence = PlatformEvidence(
                            signal="SOCIAL_SEARCHER",
                            tier="C",
                            source_url=search_url,
                            snippet=f"Social Searcher user search result for query '{query}': {platform.value}/@{handle}"
                        )

                        candidates.append({
                            "platform": platform.value,
                            "handle_name": handle,
                            "profile_url": self._build_profile_url(platform, handle),
                            "scope": HandleScope.PERSONAL.value,
                            "source_url": "social_searcher_web",
                            "evidence": evidence,
                            "evidence_list": [evidence]
                        })
        except Exception as exc:
            logger.debug(f"Social Searcher web search exception: {exc}")

        return candidates

    def _extract_handle_from_url_or_screenname(self, url: str, name: str, platform: PlatformType) -> Optional[str]:
        """Extract clean handle from URL or screen name."""
        if url:
            parsed = urlparse(url)
            path = parsed.path.strip("/").split("/")
            if path and path[-1]:
                h = path[-1].lstrip("@")
                if len(h) >= 3 and not h.isdigit():
                    return h
        if name:
            clean_name = re.sub(r"[^\w.]", "", name).lstrip("@")
            if len(clean_name) >= 3:
                return clean_name
        return None

    def _build_profile_url(self, platform: PlatformType, handle: str) -> str:
        """Construct canonical profile URL."""
        if platform in {PlatformType.X, PlatformType.TWITTER}:
            return f"https://x.com/{handle}"
        elif platform == PlatformType.INSTAGRAM:
            return f"https://instagram.com/{handle}"
        elif platform == PlatformType.FACEBOOK:
            return f"https://facebook.com/{handle}"
        elif platform == PlatformType.YOUTUBE:
            return f"https://youtube.com/@{handle}"
        elif platform == PlatformType.REDDIT:
            return f"https://reddit.com/user/{handle}"
        elif platform == PlatformType.TELEGRAM:
            return f"https://t.me/{handle}"
        return f"https://{platform.value}.com/{handle}"
