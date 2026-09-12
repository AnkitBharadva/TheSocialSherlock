"""
Bidirectional Loopback Verification Engine.
Given a candidate link A -> B, checks whether B's own public profile/bio/footer links back to A (or official site).
On confirmed bidirectional loopback, boosts combined confidence to 1.0.
"""

from __future__ import annotations
import logging
import re
from typing import Dict, List, Optional, Any, Tuple
from urllib.parse import urlparse
import httpx
from bs4 import BeautifulSoup

from news_aggregator_agent.config import config
from news_aggregator_agent.models.entity import CanonicalEntity
from news_aggregator_agent.models.handle import PlatformType, PlatformEvidence

logger = logging.getLogger(__name__)


class LoopbackVerifier:
    """
    Verifies bidirectional link loopback across web domains and social platforms.
    """

    def __init__(self, timeout: int = 10):
        self.timeout = timeout
        self.headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }

    async def verify_loopback(
        self,
        candidate_handle: Dict[str, Any],
        entity: CanonicalEntity,
        official_website: Optional[str] = None,
        known_handles: Optional[List[Dict[str, Any]]] = None
    ) -> Tuple[bool, Optional[PlatformEvidence]]:
        """
        Probe candidate profile URL to check if its public page links back to the official website or another known profile.
        Returns: (is_confirmed, evidence_obj)
        """
        profile_url = candidate_handle.get("profile_url")
        handle_name = candidate_handle.get("handle_name", "")
        platform = candidate_handle.get("platform", "")

        if not profile_url or not profile_url.startswith("http"):
            return False, None

        parsed_profile = urlparse(profile_url)
        profile_domain = parsed_profile.netloc.lower().lstrip("www.")
        clean_handle_lower = handle_name.lower().strip().lstrip("@")

        # Build list of external target domains and distinct cross-platform handles
        target_domains = set()
        cross_platform_handles = set()

        if official_website:
            parsed_site = urlparse(official_website)
            site_domain = parsed_site.netloc.lower().lstrip("www.")
            if site_domain and site_domain != profile_domain:
                target_domains.add(site_domain)

        if known_handles:
            for kh in known_handles:
                kh_name = kh.get("handle_name", "").lower().strip().lstrip("@")
                kh_plat = kh.get("platform", "")
                if kh_name and kh_name != clean_handle_lower and kh_plat != platform:
                    cross_platform_handles.add(kh_name)

        if not target_domains and not cross_platform_handles:
            # Nothing external to loop back to
            return False, None

        try:
            from news_aggregator_agent.utils.network_security import is_safe_external_url
            is_safe, _ = is_safe_external_url(profile_url)
            if not is_safe:
                return False, None

            async with httpx.AsyncClient(headers=self.headers, timeout=self.timeout, follow_redirects=True, verify=True) as client:
                r = await client.get(profile_url)
                if r.status_code == 200:
                    html_text = r.text.lower()
                    soup = BeautifulSoup(r.text, "html.parser")

                    # Check outbound links in page
                    for a in soup.find_all("a", href=True):
                        href = a.get("href", "").lower().strip()
                        if not href.startswith("http"):
                            continue

                        parsed_href = urlparse(href)
                        href_domain = parsed_href.netloc.lower().lstrip("www.")

                        # Skip self-domain links
                        if href_domain == profile_domain:
                            continue

                        # Check if link points to official website domain
                        for domain in target_domains:
                            if domain in href_domain:
                                evidence = PlatformEvidence(
                                    signal="LOOPBACK_CONFIRM",
                                    tier="B",
                                    source_url=profile_url,
                                    snippet=f"Confirmed Bidirectional Loopback: {platform}/@{handle_name} links directly to official domain '{domain}' (<a href='{href}'>)"
                                )
                                logger.info(f"Loopback confirmed for {platform}/@{handle_name} -> {domain}")
                                return True, evidence

                        # Check if link points to another verified cross-platform profile
                        for kh_handle in cross_platform_handles:
                            if kh_handle in parsed_href.path.lower():
                                evidence = PlatformEvidence(
                                    signal="LOOPBACK_CONFIRM",
                                    tier="B",
                                    source_url=profile_url,
                                    snippet=f"Confirmed Cross-Platform Loopback: {platform}/@{handle_name} links to cross-platform handle '@{kh_handle}' (<a href='{href}'>)"
                                )
                                logger.info(f"Loopback confirmed for {platform}/@{handle_name} -> @{kh_handle}")
                                return True, evidence

                    # Check bio text / description text for official domain mention
                    for domain in target_domains:
                        if domain in html_text:
                            evidence = PlatformEvidence(
                                signal="LOOPBACK_CONFIRM",
                                tier="B",
                                source_url=profile_url,
                                snippet=f"Confirmed Bidirectional Loopback: {platform}/@{handle_name} bio explicitly asserts domain '{domain}'"
                            )
                            return True, evidence

        except Exception as exc:
            logger.debug(f"Loopback probe exception for {profile_url}: {exc}")

        return False, None
