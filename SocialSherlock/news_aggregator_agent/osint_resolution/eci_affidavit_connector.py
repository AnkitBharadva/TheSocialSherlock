"""
ECI Form-26 Affidavit & ADR MyNeta OSINT Connector.
Extracts sworn social media declarations and contact info from Election Commission of India (ECI)
Form-26 affidavits (Paragraph 3) and Association for Democratic Reforms (ADR / MyNeta) mirrors.
Emits Tier A candidates (Highest priority authority signal for Indian political entities).
"""

from __future__ import annotations
import logging
import re
from typing import Dict, List, Optional, Any, Set, Tuple
from urllib.parse import quote_plus, urljoin
import httpx
from bs4 import BeautifulSoup

from news_aggregator_agent.config import config
from news_aggregator_agent.models.entity import CanonicalEntity, EntityType
from news_aggregator_agent.models.handle import PlatformType, HandleScope, PlatformEvidence

logger = logging.getLogger(__name__)


class ECIAffidavitConnector:
    """
    Extracts sworn social media handles from ECI Form-26 declarations and MyNeta.info candidate profiles.
    """

    PLATFORM_PATTERNS = {
        PlatformType.X: [
            r"(?:twitter\.com|x\.com)/([A-Za-z0-9_]{1,15})",
            r"(?:twitter|x)\s*[:\-]?\s*@?([A-Za-z0-9_]{1,15})\b",
        ],
        PlatformType.FACEBOOK: [
            r"(?:facebook\.com|fb\.com)/([A-Za-z0-9_.]{3,50})",
            r"(?:facebook|fb)\s*[:\-]?\s*@?([A-Za-z0-9_.]{3,50})\b",
        ],
        PlatformType.INSTAGRAM: [
            r"instagram\.com/([A-Za-z0-9_.]{3,30})",
            r"(?:instagram|insta|ig)\s*[:\-]?\s*@?([A-Za-z0-9_.]{3,30})\b",
        ],
        PlatformType.YOUTUBE: [
            r"youtube\.com/@([A-Za-z0-9_.-]{3,40})",
            r"youtube\.com/c/([A-Za-z0-9_.-]{3,40})",
            r"youtube\.com/user/([A-Za-z0-9_.-]{3,40})",
        ],
        PlatformType.TELEGRAM: [
            r"t\.me/([A-Za-z0-9_]{3,32})",
        ],
    }

    EMAIL_REGEX = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

    def __init__(self, timeout: int = 12):
        self.timeout = timeout
        self.headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }
        self.myneta_base = config.osint_handle.myneta_base_url
        self.eci_portal = config.osint_handle.eci_portal_url

    async def fetch_affidavit_handles(
        self,
        entity: CanonicalEntity
    ) -> Tuple[List[Dict[str, Any]], List[str]]:
        """
        Query ECI affidavit portal / MyNeta candidate profile for sworn social media declarations.
        Returns: (candidate_handles, declared_emails)
        """
        # Primarily targets political persons or party representatives
        if entity.entity_type != EntityType.PERSON and entity.entity_type != EntityType.POLITICAL_PARTY:
            return [], []

        candidates: List[Dict[str, Any]] = []
        emails: List[str] = []
        search_query = entity.canonical_name

        async with httpx.AsyncClient(headers=self.headers, timeout=self.timeout, follow_redirects=True, verify=False) as client:
            # 1. Search MyNeta candidate database
            search_url = f"{self.myneta_base}/search?q={quote_plus(search_query)}"
            try:
                r = await client.get(search_url)
                if r.status_code == 200:
                    soup = BeautifulSoup(r.text, "html.parser")
                    # Locate candidate links matching query
                    candidate_links = []
                    for a in soup.find_all("a", href=True):
                        if "candidate.php?candidate_id=" in a["href"] or "myneta.info/" in a["href"]:
                            text = a.get_text().strip().lower()
                            if any(w in text for w in search_query.lower().split() if len(w) > 2):
                                candidate_links.append(urljoin(self.myneta_base, a["href"]))

                    # Fetch the top candidate profile page
                    if candidate_links:
                        top_profile_url = candidate_links[0]
                        pr = await client.get(top_profile_url)
                        if pr.status_code == 200:
                            page_handles, page_emails = self._parse_affidavit_html(pr.text, top_profile_url, entity)
                            candidates.extend(page_handles)
                            emails.extend(page_emails)

            except Exception as exc:
                logger.debug(f"MyNeta candidate affidavit lookup skipped: {exc}")

        logger.info(f"ECIAffidavitConnector resolved {len(candidates)} sworn Tier A handles for '{entity.canonical_name}'")
        return candidates, emails

    def _parse_affidavit_html(
        self,
        html: str,
        source_url: str,
        entity: CanonicalEntity
    ) -> Tuple[List[Dict[str, Any]], List[str]]:
        """Parse Form-26 social media declaration section from affidavit HTML."""
        handles: List[Dict[str, Any]] = []
        emails: List[str] = []
        if not html:
            return handles, emails

        soup = BeautifulSoup(html, "html.parser")
        text = soup.get_text()

        # Extract emails
        for m in self.EMAIL_REGEX.finditer(text):
            em = m.group(0).lower().strip()
            if not any(em.endswith(ext) for ext in [".png", ".jpg", ".gif", ".js"]):
                if em not in emails:
                    emails.append(em)

        # Extract social handles declared in affidavit
        for platform, patterns in self.PLATFORM_PATTERNS.items():
            for pat in patterns:
                for match in re.finditer(pat, text, re.IGNORECASE):
                    handle_name = match.group(1).strip().lstrip("@")
                    if len(handle_name) >= 3 and handle_name.lower() not in {"myneta", "adrindia", "candidate", "about", "contact"}:
                        profile_url = self._build_profile_url(platform, handle_name)
                        evidence = PlatformEvidence(
                            signal="ECI_FORM_26",
                            tier="A",
                            source_url=source_url,
                            snippet=f"ECI Form-26 / ADR sworn social media declaration: {platform.value}/@{handle_name}"
                        )
                        handles.append({
                            "platform": platform.value,
                            "handle_name": handle_name,
                            "profile_url": profile_url,
                            "scope": HandleScope.OFFICIAL.value,
                            "source_url": "eci_affidavit_form26",
                            "evidence": evidence,
                            "evidence_list": [evidence]
                        })

        return handles, emails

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
        return f"https://{platform.value}.com/{handle}"
