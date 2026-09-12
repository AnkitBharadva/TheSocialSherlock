"""
Wikidata Structured Claims OSINT Connector.
Resolves entity name or Wikipedia URL to a Wikidata QID.
Fetches structured claims for verified social media properties (P2002, P2003, P2397, P2013, P3789, P4264).
Emits Tier A candidates with authoritative knowledge graph provenance.
"""

from __future__ import annotations
import logging
import re
from typing import Dict, List, Optional, Any, Set, Tuple
from urllib.parse import quote_plus, urlparse
import httpx

from news_aggregator_agent.config import config
from news_aggregator_agent.models.entity import CanonicalEntity, EntityType
from news_aggregator_agent.models.handle import PlatformType, HandleScope, PlatformEvidence

logger = logging.getLogger(__name__)


class WikidataConnector:
    """
    Extracts structured social claims from Wikidata entity JSON.
    """

    WIKIDATA_PROPERTIES = {
        "P2002": PlatformType.X,
        "P2003": PlatformType.INSTAGRAM,
        "P2397": PlatformType.YOUTUBE,
        "P12669": PlatformType.YOUTUBE,
        "P2013": PlatformType.FACEBOOK,
        "P3789": PlatformType.TELEGRAM,
        "P4264": PlatformType.LINKEDIN,
        "P6634": PlatformType.LINKEDIN,
        "P7085": PlatformType.TIKTOK,
    }

    def __init__(self, timeout: int = 10):
        self.timeout = timeout
        self.headers = {
            "User-Agent": config.ingestion.user_agent,
            "Accept": "application/json",
        }

    async def fetch_wikidata_handles(
        self,
        entity: CanonicalEntity,
        wikipedia_url: Optional[str] = None
    ) -> Tuple[List[Dict[str, Any]], Optional[str], Optional[str]]:
        """
        Query Wikidata for structured claims.
        Returns: (candidate_handles, official_website_url, wikidata_qid)
        """
        candidates: List[Dict[str, Any]] = []
        official_website: Optional[str] = None
        qid = entity.qid

        async with httpx.AsyncClient(headers=self.headers, timeout=self.timeout, follow_redirects=True) as client:
            # 1. If QID not known, resolve via Wikipedia URL or entity name
            if not qid and wikipedia_url:
                qid = await self._resolve_qid_from_wikipedia(client, wikipedia_url)

            if not qid:
                qid = await self._search_qid_by_name(client, entity.canonical_name)

            if not qid:
                return candidates, official_website, None

            # 2. Fetch Entity JSON from Wikidata
            entity_data_url = f"https://www.wikidata.org/wiki/Special:EntityData/{qid}.json"
            try:
                r = await client.get(entity_data_url)
                if r.status_code == 200:
                    data = r.json().get("entities", {}).get(qid, {})
                    claims = data.get("claims", {})

                    # Extract official website (P856) if present
                    if "P856" in claims:
                        for stmt in claims["P856"]:
                            web_val = stmt.get("mainsnak", {}).get("datavalue", {}).get("value")
                            if isinstance(web_val, str) and web_val.startswith("http"):
                                official_website = web_val
                                break

                    # Extract social media properties
                    for pid, platform in self.WIKIDATA_PROPERTIES.items():
                        if pid in claims:
                            for stmt in claims[pid]:
                                val = stmt.get("mainsnak", {}).get("datavalue", {}).get("value")
                                if isinstance(val, str) and len(val.strip()) >= 2:
                                    clean_handle = val.strip().lstrip("@")
                                    if clean_handle.lower() in {"unknown", "none", "null", "n/a"}:
                                        continue

                                    profile_url = self._build_profile_url(platform, clean_handle)
                                    evidence = PlatformEvidence(
                                        signal="WIKIDATA_CLAIM",
                                        tier="A",
                                        source_url=f"https://www.wikidata.org/wiki/{qid}#{pid}",
                                        snippet=f"Wikidata structured property claim {pid} ({platform.value}): @{clean_handle}"
                                    )

                                    candidates.append({
                                        "platform": platform.value,
                                        "handle_name": clean_handle,
                                        "profile_url": profile_url,
                                        "scope": HandleScope.PERSONAL.value if entity.entity_type == EntityType.PERSON else HandleScope.OFFICIAL.value,
                                        "source_url": "wikidata_claim",
                                        "evidence": evidence,
                                        "evidence_list": [evidence]
                                    })
            except Exception as exc:
                logger.debug(f"Error fetching Wikidata entity {qid}: {exc}")

        logger.info(f"WikidataConnector resolved {len(candidates)} Tier A handles for '{entity.canonical_name}' (QID: {qid})")
        return candidates, official_website, qid

    async def _resolve_qid_from_wikipedia(self, client: httpx.AsyncClient, wp_url: str) -> Optional[str]:
        """Extract Wikidata QID from a Wikipedia URL via pageprops API."""
        try:
            parsed = urlparse(wp_url)
            title = parsed.path.split("/")[-1]
            lang = parsed.netloc.split(".")[0] or "en"
            api_url = f"https://{lang}.wikipedia.org/w/api.php?action=query&prop=pageprops&titles={title}&format=json"
            r = await client.get(api_url)
            if r.status_code == 200:
                pages = r.json().get("query", {}).get("pages", {})
                for page_id, page_info in pages.items():
                    wikibase_item = page_info.get("pageprops", {}).get("wikibase_item")
                    if wikibase_item:
                        return wikibase_item
        except Exception as exc:
            logger.debug(f"Failed resolving QID from Wikipedia URL: {exc}")
        return None

    async def _search_qid_by_name(self, client: httpx.AsyncClient, name: str) -> Optional[str]:
        """Search Wikidata entities by name to find primary QID."""
        try:
            search_url = f"https://www.wikidata.org/w/api.php?action=wbsearchentities&search={quote_plus(name)}&language=en&format=json&limit=1"
            r = await client.get(search_url)
            if r.status_code == 200:
                search_data = r.json().get("search", [])
                if search_data:
                    return search_data[0].get("id")
        except Exception as exc:
            logger.debug(f"Wikidata search by name failed: {exc}")
        return None

    def _build_profile_url(self, platform: PlatformType, handle: str) -> str:
        if platform in {PlatformType.X, PlatformType.TWITTER}:
            return f"https://x.com/{handle}"
        elif platform == PlatformType.INSTAGRAM:
            return f"https://instagram.com/{handle}"
        elif platform == PlatformType.FACEBOOK:
            return f"https://facebook.com/{handle}"
        elif platform == PlatformType.YOUTUBE:
            return f"https://youtube.com/@{handle}"
        elif platform == PlatformType.TELEGRAM:
            return f"https://t.me/{handle}"
        elif platform == PlatformType.LINKEDIN:
            return f"https://linkedin.com/in/{handle}"
        elif platform == PlatformType.TIKTOK:
            return f"https://tiktok.com/@{handle}"
        return f"https://{platform.value}.com/{handle}"
