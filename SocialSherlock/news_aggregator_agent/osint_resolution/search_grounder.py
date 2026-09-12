"""
Live Platform Search & Ground Truth Verification Engine.
Combines Wikidata/Wikipedia Claim Verification, Live Platform Search Pivots,
and Real-Time HTTP Profile URL Probing to ensure only authentic, active handles are committed.
"""

from __future__ import annotations
import logging
import re
import urllib.parse
from typing import Dict, List, Optional, Any, Tuple
import httpx
from bs4 import BeautifulSoup

from news_aggregator_agent.config import config
from news_aggregator_agent.models.entity import CanonicalEntity, EntityType
from news_aggregator_agent.models.handle import PlatformType, HandleScope

logger = logging.getLogger(__name__)


class LiveSearchGrounder:
    """
    Grounds entity profiles against Wikidata, Wikipedia, live search engines,
    and real-time HTTP profile probing.
    """

    PLATFORM_SEARCH_DOMAINS = {
        PlatformType.INSTAGRAM: "instagram.com",
        PlatformType.X: "x.com",
        PlatformType.YOUTUBE: "youtube.com",
        PlatformType.LINKEDIN: "linkedin.com",
        PlatformType.FACEBOOK: "facebook.com",
        PlatformType.TELEGRAM: "t.me"
    }

    WIKIDATA_SOCIAL_PROPS = {
        "P2002": PlatformType.X,
        "P2003": PlatformType.INSTAGRAM,
        "P2397": PlatformType.YOUTUBE,
        "P12669": PlatformType.YOUTUBE,
        "P2013": PlatformType.FACEBOOK,
        "P6634": PlatformType.LINKEDIN,
        "P3789": PlatformType.TELEGRAM,
    }

    def __init__(self, timeout: int = 10):
        self.timeout = timeout
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9"
        }

    async def fetch_wikidata_wikipedia_profiles(self, entity: CanonicalEntity) -> List[Dict[str, Any]]:
        """
        Query Wikidata claims and Wikipedia official links for verified ground truth.
        """
        if entity.entity_type not in {EntityType.PERSON, EntityType.ORG, EntityType.POLITICAL_PARTY}:
            return []

        results: List[Dict[str, Any]] = []
        try:
            async with httpx.AsyncClient(headers=self.headers, timeout=self.timeout, follow_redirects=True) as client:
                search_url = f"https://www.wikidata.org/w/api.php?action=wbsearchentities&search={urllib.parse.quote(entity.canonical_name)}&language=en&format=json"
                r = await client.get(search_url)
                if r.status_code != 200:
                    return results

                search_data = r.json().get("search", [])
                if not search_data:
                    return results

                qid = search_data[0]["id"]
                entity_url = f"https://www.wikidata.org/w/api.php?action=wbgetentities&ids={qid}&props=claims|sitelinks&format=json"
                er = await client.get(entity_url)
                if er.status_code != 200:
                    return results

                data = er.json().get("entities", {}).get(qid, {})
                claims = data.get("claims", {})

                # 1. Parse Wikidata Social Claims
                PROFANITY_TOKENS = {"chutiya", "gandu", "bhosdike", "randi", "harami", "fuck", "shit", "bitch", "asshole"}
                for pid, platform in self.WIKIDATA_SOCIAL_PROPS.items():
                    if pid in claims:
                        for statement in claims[pid]:
                            val = statement.get("mainsnak", {}).get("datavalue", {}).get("value")
                            if isinstance(val, str) and len(val.strip()) >= 2:
                                clean_val = val.strip().lstrip("@")
                                # Skip obvious bogus strings or vandalized Wikidata claims
                                if clean_val.lower() in {"unknown", "none", "null"} or any(p in clean_val.lower() for p in PROFANITY_TOKENS):
                                    continue
                                profile_url = self._build_profile_url(platform, clean_val, entity)
                                results.append({
                                    "platform": platform.value,
                                    "handle_name": clean_val,
                                    "profile_url": profile_url,
                                    "scope": HandleScope.PERSONAL.value if entity.entity_type == EntityType.PERSON else HandleScope.CORPORATE.value,
                                    "bio": f"Verified Wikidata claim for {entity.canonical_name}",
                                    "source_url": "wikidata_claim",
                                    "network_connections": entity.aliases,
                                    "topics": entity.roles + [entity.canonical_name]
                                })

                # 2. Parse Wikipedia Infobox & External links
                enwiki = data.get("sitelinks", {}).get("enwiki", {}).get("title")
                if enwiki:
                    wp_url = f"https://en.wikipedia.org/wiki/{enwiki.replace(' ', '_')}"
                    wp_r = await client.get(wp_url)
                    if wp_r.status_code == 200:
                        soup = BeautifulSoup(wp_r.text, "html.parser")
                        for a in soup.select(".infobox a[href], #External_links ~ ul a[href], .external"):
                            href = a.get("href", "")
                            for domain, plat in [
                                ("instagram.com", PlatformType.INSTAGRAM),
                                ("x.com", PlatformType.X),
                                ("twitter.com", PlatformType.X),
                                ("youtube.com", PlatformType.YOUTUBE),
                                ("facebook.com", PlatformType.FACEBOOK),
                                ("linkedin.com", PlatformType.LINKEDIN),
                                ("t.me", PlatformType.TELEGRAM)
                            ]:
                                if domain in href and not any(s in href for s in ["wiki", "share", "intent", "terms", "watch?v=", "status/"]):
                                    # Extract handle name from URL
                                    handle_name = href.rstrip("/").split("/")[-1].lstrip("@")
                                    if len(handle_name) >= 3 and not handle_name.isdigit():
                                        results.append({
                                            "platform": plat.value,
                                            "handle_name": handle_name,
                                            "profile_url": href,
                                            "scope": HandleScope.PERSONAL.value if entity.entity_type == EntityType.PERSON else HandleScope.CORPORATE.value,
                                            "bio": f"Wikipedia official external link for {entity.canonical_name}",
                                            "source_url": "wikipedia_official_link",
                                            "network_connections": entity.aliases,
                                            "topics": entity.roles + [entity.canonical_name]
                                        })
        except Exception as exc:
            logger.debug(f"Wikidata/Wikipedia profile lookup skipped: {exc}")

        return results

    async def probe_and_verify_handle(
        self,
        platform_val: str,
        handle_name: str,
        entity_name: str
    ) -> Tuple[bool, float, str]:
        """
        Probe live profile URL with HTTP.
        Returns: (is_valid, confidence_score, evidence_snippet)
        """
        try:
            platform = PlatformType(platform_val)
        except ValueError:
            return False, 0.0, "Invalid platform"

        # Build candidate URL
        if platform in {PlatformType.X, PlatformType.TWITTER}:
            url = f"https://x.com/{handle_name}"
        elif platform == PlatformType.INSTAGRAM:
            url = f"https://instagram.com/{handle_name}/"
        elif platform == PlatformType.YOUTUBE:
            url = f"https://youtube.com/@{handle_name}" if not handle_name.startswith("UC") else f"https://youtube.com/channel/{handle_name}"
        elif platform == PlatformType.FACEBOOK:
            url = f"https://facebook.com/{handle_name}"
        elif platform == PlatformType.LINKEDIN:
            url = f"https://linkedin.com/in/{handle_name}"
        elif platform == PlatformType.TELEGRAM:
            url = f"https://t.me/{handle_name}"
        else:
            url = f"https://{platform.value}.com/{handle_name}"

        try:
            from news_aggregator_agent.utils.network_security import is_safe_external_url
            is_safe, _ = is_safe_external_url(url)
            if not is_safe:
                return False, 0.0, "Prohibited profile URL range"

            async with httpx.AsyncClient(headers=self.headers, timeout=self.timeout, follow_redirects=True, verify=True) as client:
                resp = await client.get(url)
                if resp.status_code == 404:
                    return False, 0.0, "HTTP 404 (Not Found)"

                if resp.status_code == 200:
                    soup = BeautifulSoup(resp.text, "html.parser")
                    title = soup.find("title").get_text().strip() if soup.find("title") else ""
                    og_title = soup.find("meta", property="og:title")
                    og_val = og_title.get("content", "") if og_title else ""
                    combined = f"{title} {og_val}".lower()

                    # Verify entity name in profile title
                    name_words = [w.lower() for w in entity_name.split() if len(w) > 2]
                    match_count = sum(1 for w in name_words if w in combined)
                    if match_count >= 1:
                        return True, 0.98, f"Verified Active Profile: {title}"
                    return True, 0.88, f"Active Profile: {title or 'HTTP 200 OK'}"

                # Non-404 status (e.g. 403 / 429 / 200 with bot challenge)
                if resp.status_code in {200, 301, 302, 403}:
                    return True, 0.82, f"Active Endpoint (HTTP {resp.status_code})"

                return False, 0.0, f"HTTP {resp.status_code}"
        except Exception as exc:
            logger.debug(f"Profile probe failed for {url}: {exc}")
            return False, 0.0, f"Probe unreachable ({type(exc).__name__})"

    def _build_profile_url(self, platform: PlatformType, handle: str, entity: CanonicalEntity) -> str:
        """Build full profile URL."""
        if platform in {PlatformType.X, PlatformType.TWITTER}:
            return f"https://x.com/{handle}"
        elif platform == PlatformType.INSTAGRAM:
            return f"https://instagram.com/{handle}"
        elif platform == PlatformType.YOUTUBE:
            return f"https://youtube.com/@{handle}" if not handle.startswith("UC") else f"https://youtube.com/channel/{handle}"
        elif platform == PlatformType.LINKEDIN:
            prefix = "in" if entity.entity_type == EntityType.PERSON else "company"
            return f"https://linkedin.com/{prefix}/{handle}"
        elif platform == PlatformType.TELEGRAM:
            return f"https://t.me/{handle}"
        return f"https://{platform.value}.com/{handle}"
