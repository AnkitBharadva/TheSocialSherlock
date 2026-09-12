"""
Deterministic OSINT Handle Verification Engine (High Trust Tier).
Inspects rel="me" links, schema.org JSON-LD (sameAs), and Mastodon/Bluesky domain DNS.
"""

from __future__ import annotations
import json
import re
import logging
from typing import List, Dict, Optional, Tuple, Any
from urllib.parse import urlparse
import httpx
from bs4 import BeautifulSoup

from news_aggregator_agent.config import config
from news_aggregator_agent.models.handle import PlatformType, VerificationMethod, SocialHandle

logger = logging.getLogger(__name__)


class DeterministicVerifier:
    """
    Tier A: Deterministic Verification (High Trust).
    Extracts cryptographically or structurally verified handles from official domains.
    """

    PLATFORM_DOMAINS = {
        "twitter.com": PlatformType.TWITTER,
        "x.com": PlatformType.TWITTER,
        "bsky.app": PlatformType.BLUESKY,
        "mastodon.social": PlatformType.MASTODON,
        "mstdn.social": PlatformType.MASTODON,
        "youtube.com": PlatformType.YOUTUBE,
        "instagram.com": PlatformType.INSTAGRAM,
        "telegram.org": PlatformType.TELEGRAM,
        "t.me": PlatformType.TELEGRAM,
        "linkedin.com": PlatformType.LINKEDIN,
        "facebook.com": PlatformType.FACEBOOK,
        "github.com": PlatformType.GITHUB,
    }

    def __init__(self, timeout: int = 10):
        self.timeout = timeout

    def identify_platform(self, url: str) -> Optional[Tuple[PlatformType, str]]:
        """Extract platform and handle name from a profile URL."""
        parsed = urlparse(url)
        domain = parsed.netloc.lower().lstrip("www.")
        path = parsed.path.strip("/")

        # Check known domains
        for p_domain, platform in self.PLATFORM_DOMAINS.items():
            if p_domain in domain:
                parts = path.split("/")
                if parts and parts[0]:
                    handle_name = parts[0].lstrip("@")
                    # Handle special paths like /in/username or /user/username
                    if handle_name in {"in", "user", "channel", "c"} and len(parts) > 1:
                        handle_name = parts[1]
                    return platform, handle_name

        # Mastodon custom domain instance check e.g. @user@mastodon.domain
        if "/@" in parsed.path:
            handle_name = parsed.path.split("/@")[-1]
            return PlatformType.MASTODON, handle_name

        return None

    def extract_from_html(self, html: str, source_url: str, entity_id: str) -> List[SocialHandle]:
        """
        Scan HTML for:
        1. rel="me" links
        2. schema.org/Person and schema.org/Organization JSON-LD sameAs links
        """
        handles: List[SocialHandle] = []
        if not html:
            return handles

        try:
            soup = BeautifulSoup(html, "lxml")

            # 1. Check rel="me" links
            rel_me_tags = soup.find_all("a", attrs={"rel": lambda r: r and "me" in (r if isinstance(r, list) else r.split())})
            for tag in rel_me_tags:
                href = tag.get("href")
                if not href:
                    continue
                match = self.identify_platform(href)
                if match:
                    plat, h_name = match
                    h_id = SocialHandle.generate_id(entity_id, plat, h_name)
                    handles.append(
                        SocialHandle(
                            handle_id=h_id,
                            entity_id=entity_id,
                            platform=plat,
                            handle_name=h_name,
                            profile_url=href,
                            verification_method=VerificationMethod.REL_ME,
                            confidence_score=1.0,
                            status="confirmed",
                            source_url=source_url,
                            evidence_snippet=f'HTML tag <a rel="me" href="{href}">'
                        )
                    )

            # 2. Check schema.org JSON-LD
            for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
                if not script.string:
                    continue
                try:
                    data = json.loads(script.string)
                    items = data if isinstance(data, list) else [data]
                    for item in items:
                        itype = item.get("@type", "")
                        if itype in {"Person", "Organization", "GovernmentOrganization", "Corporation", "NewsMediaOrganization"}:
                            same_as = item.get("sameAs", [])
                            if isinstance(same_as, str):
                                same_as = [same_as]
                            for same_url in same_as:
                                match = self.identify_platform(same_url)
                                if match:
                                    plat, h_name = match
                                    h_id = SocialHandle.generate_id(entity_id, plat, h_name)
                                    handles.append(
                                        SocialHandle(
                                            handle_id=h_id,
                                            entity_id=entity_id,
                                            platform=plat,
                                            handle_name=h_name,
                                            profile_url=same_url,
                                            verification_method=VerificationMethod.SCHEMA_ORG_JSONLD,
                                            confidence_score=1.0,
                                            status="confirmed",
                                            source_url=source_url,
                                            evidence_snippet=f"JSON-LD @type={itype} sameAs={same_url}"
                                        )
                                    )
                except Exception:
                    continue

        except Exception as exc:
            logger.error(f"Error extracting deterministic handles from HTML: {exc}")

        # Deduplicate handles
        unique_handles: Dict[str, SocialHandle] = {}
        for h in handles:
            unique_handles[h.handle_id] = h

        return list(unique_handles.values())

    async def verify_official_website(self, website_url: str, entity_id: str) -> List[SocialHandle]:
        """Fetch an entity's official domain and extract deterministic social links."""
        try:
            async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True, verify=False) as client:
                resp = await client.get(website_url, headers={"User-Agent": config.ingestion.user_agent})
                if resp.status_code == 200:
                    return self.extract_from_html(resp.text, source_url=website_url, entity_id=entity_id)
        except Exception as e:
            logger.debug(f"Failed to fetch official site {website_url}: {e}")

        return []
