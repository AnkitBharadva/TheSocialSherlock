"""
Official Website Footer & Contact Page Crawler.
Crawls official domains (homepage, footer, header, /contact, /about, /press) for self-disclosed social handles.
Emits Tier B candidates with structured evidence.
"""

from __future__ import annotations
import logging
import re
from typing import Dict, List, Optional, Any, Set, Tuple
from urllib.parse import urljoin, urlparse
import httpx
from bs4 import BeautifulSoup

from news_aggregator_agent.config import config
from news_aggregator_agent.models.entity import CanonicalEntity
from news_aggregator_agent.models.handle import PlatformType, HandleScope, PlatformEvidence

logger = logging.getLogger(__name__)


class WebsiteFooterParser:
    """
    Crawls an entity's official website pages to extract outbound official social media links.
    Emits Tier B candidates with verbatim evidence snippets.
    """

    PLATFORM_DOMAINS = {
        "twitter.com": PlatformType.X,
        "x.com": PlatformType.X,
        "t.me": PlatformType.TELEGRAM,
        "telegram.me": PlatformType.TELEGRAM,
        "instagram.com": PlatformType.INSTAGRAM,
        "facebook.com": PlatformType.FACEBOOK,
        "fb.com": PlatformType.FACEBOOK,
        "youtube.com": PlatformType.YOUTUBE,
        "reddit.com": PlatformType.REDDIT,
        "linkedin.com": PlatformType.LINKEDIN,
        "wa.me": PlatformType.WHATSAPP,
        "api.whatsapp.com": PlatformType.WHATSAPP,
    }

    CRAWL_PATHS = ["", "/contact", "/contact-us", "/about", "/about-us", "/press", "/media", "/follow-us"]

    def __init__(self, timeout: int = 10):
        self.timeout = timeout
        self.headers = {
            "User-Agent": config.ingestion.user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }

    async def extract_social_links_from_website(
        self,
        website_url: str,
        entity: CanonicalEntity
    ) -> List[Dict[str, Any]]:
        """
        Crawl website homepage and common contact/footer pages to extract social handles.
        Returns a list of candidate dictionaries with Tier B evidence.
        """
        if not website_url or not website_url.startswith("http"):
            return []

        from news_aggregator_agent.utils.network_security import is_safe_external_url
        is_safe, _ = is_safe_external_url(website_url)
        if not is_safe:
            logger.warning(f"Blocked unsafe website URL for crawling: {website_url}")
            return []

        base_parsed = urlparse(website_url)
        base_origin = f"{base_parsed.scheme}://{base_parsed.netloc}"
        candidates: List[Dict[str, Any]] = []
        seen_handles: Set[Tuple[str, str]] = set()

        import asyncio

        async def fetch_path(client: httpx.AsyncClient, path: str):
            target_url = urljoin(base_origin, path) if path else website_url
            try:
                r = await client.get(target_url)
                if r.status_code == 200:
                    return self._parse_html_for_social_links(r.text, target_url, entity)
            except Exception as exc:
                logger.debug(f"Failed to crawl website path {target_url}: {exc}")
            return []

        async with httpx.AsyncClient(headers=self.headers, timeout=self.timeout, follow_redirects=True, verify=True) as client:
            results = await asyncio.gather(*[fetch_path(client, p) for p in self.CRAWL_PATHS])
            for page_candidates in results:
                for c in page_candidates:
                    key = (c["platform"], c["handle_name"].lower())
                    if key not in seen_handles:
                        seen_handles.add(key)
                        candidates.append(c)

        logger.info(f"WebsiteFooterParser extracted {len(candidates)} social links from {website_url}")
        return candidates

    def _parse_html_for_social_links(
        self,
        html: str,
        source_url: str,
        entity: CanonicalEntity
    ) -> List[Dict[str, Any]]:
        """Parse HTML DOM for outbound links matching supported social platforms."""
        candidates: List[Dict[str, Any]] = []
        if not html:
            return candidates

        soup = BeautifulSoup(html, "html.parser")
        # Target headers, footers, social icons, and general links
        links = soup.find_all("a", href=True)

        for a in links:
            href = a.get("href", "").strip()
            if not href:
                continue

            parsed_href = urlparse(href)
            domain = parsed_href.netloc.lower().lstrip("www.")

            for plat_domain, platform in self.PLATFORM_DOMAINS.items():
                if plat_domain in domain:
                    handle = self._extract_handle_from_href(parsed_href, platform)
                    if handle and len(handle) >= 2:
                        link_text = a.get_text().strip() or a.get("title", "") or a.get("aria-label", "")
                        snippet = f"Website link in {source_url}: <a href='{href}'>{link_text}</a>"
                        
                        evidence = PlatformEvidence(
                            signal="WEBSITE_FOOTER",
                            tier="B",
                            source_url=source_url,
                            snippet=snippet
                        )

                        candidates.append({
                            "platform": platform.value,
                            "handle_name": handle,
                            "profile_url": href,
                            "scope": HandleScope.PERSONAL.value if entity.entity_type.value == "PERSON" else HandleScope.OFFICIAL.value,
                            "source_url": "website_footer_parser",
                            "evidence": evidence,
                            "evidence_list": [evidence]
                        })

        return candidates

    def _extract_handle_from_href(self, parsed: Any, platform: PlatformType) -> Optional[str]:
        """Extract username or channel handle from parsed URL."""
        path = parsed.path.strip("/")
        parts = [p for p in path.split("/") if p]

        if not parts and platform != PlatformType.WHATSAPP:
            return None

        if platform == PlatformType.WHATSAPP:
            # check query params or path e.g. wa.me/919876543210 or ?phone=91...
            if parts:
                return parts[0].lstrip("+")
            query = parsed.query
            m = re.search(r"phone=([0-9+]+)", query)
            return m.group(1).lstrip("+") if m else None

        handle = parts[-1].lstrip("@")
        # Filter special path prefixes
        if handle in {"in", "user", "channel", "c", "pages", "group", "intent", "share", "post", "status"}:
            if len(parts) >= 2:
                handle = parts[-2].lstrip("@")
            else:
                return None

        # Filter generic non-handle names
        if handle.lower() in {"home", "share", "sharer", "intent", "tweet", "login", "signup", "terms", "privacy", "explore"}:
            return None

        return handle
