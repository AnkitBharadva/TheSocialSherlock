"""
PIB & Ministry Directory OSINT Connector.
Scrapes Press Information Bureau (PIB / pib.gov.in) and Government of India official directories
for sitting ministers, departments, and government spokespersons.
Emits Tier A candidates with official government directory provenance.
"""

from __future__ import annotations
import logging
import re
from typing import Dict, List, Optional, Any, Set, Tuple
from urllib.parse import urlparse, quote_plus
import httpx
from bs4 import BeautifulSoup

from news_aggregator_agent.config import config
from news_aggregator_agent.models.entity import CanonicalEntity, EntityType
from news_aggregator_agent.models.handle import PlatformType, HandleScope, PlatformEvidence

logger = logging.getLogger(__name__)


class PIBDirectoryConnector:
    """
    Connects to PIB and Government of India ministry directories to extract official handles.
    """

    DIRECTORY_URLS = [
        "https://pib.gov.in/allRel.aspx",
        "https://india.gov.in/my-government/whos-who/council-ministers",
    ]

    PLATFORM_DOMAINS = {
        "twitter.com": PlatformType.X,
        "x.com": PlatformType.X,
        "facebook.com": PlatformType.FACEBOOK,
        "youtube.com": PlatformType.YOUTUBE,
        "instagram.com": PlatformType.INSTAGRAM,
        "t.me": PlatformType.TELEGRAM,
    }

    def __init__(self, timeout: int = 12):
        self.timeout = timeout
        self.headers = {
            "User-Agent": config.ingestion.user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }

    async def fetch_pib_handles(self, entity: CanonicalEntity) -> List[Dict[str, Any]]:
        """
        Search official government and PIB directory pages for the entity.
        Returns candidate dicts with Tier A evidence.
        """
        # Only relevant for Person/Org with government roles or affiliations
        gov_keywords = {"minister", "ministry", "secretary", "government", "mp", "mla", "pib", "spokesperson", "india"}
        is_gov_actor = (
            any(any(k in r.lower() for k in gov_keywords) for r in entity.roles) or
            any(any(k in o.lower() for k in gov_keywords) for o in entity.parent_organizations) or
            any(any(k in loc.lower() for k in gov_keywords) for loc in entity.jurisdiction_regions)
        )
        if not is_gov_actor and entity.entity_type not in {EntityType.PERSON, EntityType.ORG, EntityType.POLITICAL_PARTY}:
            return []

        candidates: List[Dict[str, Any]] = []
        name_tokens = [w.lower() for w in entity.canonical_name.split() if len(w) > 2]

        async with httpx.AsyncClient(headers=self.headers, timeout=self.timeout, follow_redirects=True, verify=False) as client:
            for dir_url in self.DIRECTORY_URLS:
                try:
                    r = await client.get(dir_url)
                    if r.status_code == 200:
                        soup = BeautifulSoup(r.text, "html.parser")
                        # Search for text matching entity's name
                        for tag in soup.find_all(["tr", "div", "li", "p"]):
                            tag_text = tag.get_text().lower()
                            if all(tok in tag_text for tok in name_tokens):
                                # Found matching row / container, extract outbound links
                                for a in tag.find_all("a", href=True):
                                    href = a["href"].strip()
                                    parsed = urlparse(href)
                                    domain = parsed.netloc.lower().lstrip("www.")
                                    for p_domain, platform in self.PLATFORM_DOMAINS.items():
                                        if p_domain in domain:
                                            handle = parsed.path.strip("/").split("/")[-1].lstrip("@")
                                            if len(handle) >= 3 and not handle.isdigit():
                                                evidence = PlatformEvidence(
                                                    signal="PIB_DIRECTORY",
                                                    tier="A",
                                                    source_url=dir_url,
                                                    snippet=f"PIB / Ministry Directory listing for {entity.canonical_name}: {platform.value}/@{handle}"
                                                )
                                                candidates.append({
                                                    "platform": platform.value,
                                                    "handle_name": handle,
                                                    "profile_url": href,
                                                    "scope": HandleScope.OFFICIAL.value,
                                                    "source_url": "pib_ministry_directory",
                                                    "evidence": evidence,
                                                    "evidence_list": [evidence]
                                                })
                except Exception as exc:
                    logger.debug(f"PIB directory fetch skipped for {dir_url}: {exc}")

        logger.info(f"PIBDirectoryConnector resolved {len(candidates)} Tier A handles for '{entity.canonical_name}'")
        return candidates
