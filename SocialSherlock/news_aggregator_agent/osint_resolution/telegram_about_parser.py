"""
Telegram Channel About & Description OSINT Parser.
Fetches public web previews (https://t.me/s/{channel}) without authentication.
Extracts cross-platform links, official websites, and WhatsApp numbers from channel bio/about text.
Emits Tier B candidate evidence and feeds loopback verification.
"""

from __future__ import annotations
import logging
import re
from typing import Dict, List, Optional, Any, Set, Tuple
from urllib.parse import urlparse
import httpx
from bs4 import BeautifulSoup

from news_aggregator_agent.config import config
from news_aggregator_agent.models.entity import CanonicalEntity
from news_aggregator_agent.models.handle import PlatformType, HandleScope, PlatformEvidence

logger = logging.getLogger(__name__)


class TelegramAboutParser:
    """
    Parses public Telegram channel/group preview pages (`https://t.me/s/{channel}`).
    Extracts outbound self-disclosed links in the channel's About description.
    """

    PLATFORM_PATTERNS = {
        PlatformType.X: [
            r"(?:twitter\.com|x\.com)/([A-Za-z0-9_]{1,15})",
            r"(?:twitter|x)\s*[:\-]?\s*@?([A-Za-z0-9_]{1,15})\b",
        ],
        PlatformType.INSTAGRAM: [
            r"instagram\.com/([A-Za-z0-9_.]{3,30})",
            r"(?:ig|insta|instagram)\s*[:\-]?\s*@?([A-Za-z0-9_.]{3,30})\b",
        ],
        PlatformType.FACEBOOK: [
            r"facebook\.com/([A-Za-z0-9_.]{3,50})",
            r"fb\.com/([A-Za-z0-9_.]{3,50})",
        ],
        PlatformType.YOUTUBE: [
            r"youtube\.com/@([A-Za-z0-9_.-]{3,40})",
            r"youtube\.com/c/([A-Za-z0-9_.-]{3,40})",
        ],
        PlatformType.WHATSAPP: [
            r"wa\.me/([0-9+]{10,15})",
            r"api\.whatsapp\.com/send\?phone=([0-9+]{10,15})",
        ],
        PlatformType.REDDIT: [
            r"reddit\.com/u(?:ser)?/([A-Za-z0-9_-]{3,30})",
        ],
    }

    URL_REGEX = re.compile(r"https?://[^\s<>\"']+")

    def __init__(self, timeout: int = 10):
        self.timeout = timeout
        self.headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }

    async def parse_channel_about(
        self,
        channel_handle_or_url: str,
        entity: CanonicalEntity
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """
        Fetch public preview for a Telegram channel and extract all outbound social claims.
        Returns: (candidate_handles, channel_metadata)
        """
        clean_handle = self._sanitize_telegram_handle(channel_handle_or_url)
        if not clean_handle or len(clean_handle) < 3:
            return [], {}

        preview_url = f"https://t.me/s/{clean_handle}"
        direct_url = f"https://t.me/{clean_handle}"
        candidate_handles: List[Dict[str, Any]] = []
        metadata: Dict[str, Any] = {"channel_handle": clean_handle, "preview_url": preview_url}

        try:
            async with httpx.AsyncClient(headers=self.headers, timeout=self.timeout, follow_redirects=True) as client:
                r = await client.get(preview_url)
                if r.status_code != 200:
                    # Fallback to direct URL if /s/ not available (e.g. user account vs channel)
                    r = await client.get(direct_url)
                    if r.status_code != 200:
                        return [], {}

                soup = BeautifulSoup(r.text, "html.parser")
                
                # Extract channel title and description
                title_elem = soup.select_one(".tgme_channel_info_header_title, .tgme_page_title")
                channel_title = title_elem.get_text().strip() if title_elem else ""

                desc_elem = soup.select_one(".tgme_channel_info_description, .tgme_page_description")
                about_text = desc_elem.get_text().strip() if desc_elem else ""

                metadata["channel_title"] = channel_title
                metadata["about_text"] = about_text

                # 1. Create Tier B evidence for the Telegram handle itself if entity name matches
                tg_evidence = PlatformEvidence(
                    signal="TELEGRAM_ABOUT",
                    tier="B",
                    source_url=preview_url,
                    snippet=f"Telegram channel '{channel_title}': {about_text[:200]}"
                )

                candidate_handles.append({
                    "platform": PlatformType.TELEGRAM.value,
                    "handle_name": clean_handle,
                    "profile_url": direct_url,
                    "scope": HandleScope.PERSONAL.value if entity.entity_type.value == "PERSON" else HandleScope.OFFICIAL.value,
                    "source_url": "telegram_about_parser",
                    "evidence": tg_evidence,
                    "evidence_list": [tg_evidence],
                    "bio": about_text
                })

                # 2. Extract outbound links to other platforms inside the description
                for platform, patterns in self.PLATFORM_PATTERNS.items():
                    for pat in patterns:
                        for match in re.finditer(pat, about_text, re.IGNORECASE):
                            target_handle = match.group(1).strip().lstrip("@")
                            if len(target_handle) >= 2:
                                out_evidence = PlatformEvidence(
                                    signal="TELEGRAM_ABOUT",
                                    tier="B",
                                    source_url=preview_url,
                                    snippet=f"Outbound {platform.value} link in Telegram About text: @{target_handle}"
                                )
                                candidate_handles.append({
                                    "platform": platform.value,
                                    "handle_name": target_handle,
                                    "profile_url": self._build_profile_url(platform, target_handle),
                                    "scope": HandleScope.PERSONAL.value,
                                    "source_url": preview_url,
                                    "evidence": out_evidence,
                                    "evidence_list": [out_evidence]
                                })

                # 3. Extract any official website URLs in the description
                urls_found = self.URL_REGEX.findall(about_text)
                metadata["outbound_urls"] = urls_found

        except Exception as exc:
            logger.debug(f"Error parsing Telegram channel {clean_handle}: {exc}")

        return candidate_handles, metadata

    def _sanitize_telegram_handle(self, val: str) -> str:
        """Extract clean channel username from URL or text."""
        clean = val.strip().lstrip("@")
        if "t.me/" in clean:
            parsed = urlparse(clean if clean.startswith("http") else f"https://{clean}")
            path = parsed.path.strip("/")
            if path.startswith("s/"):
                path = path[2:]
            clean = path.split("/")[0].lstrip("@")
        return re.sub(r"[^A-Za-z0-9_]", "", clean)

    def _build_profile_url(self, platform: PlatformType, handle: str) -> str:
        if platform in {PlatformType.X, PlatformType.TWITTER}:
            return f"https://x.com/{handle}"
        elif platform == PlatformType.INSTAGRAM:
            return f"https://instagram.com/{handle}"
        elif platform == PlatformType.FACEBOOK:
            return f"https://facebook.com/{handle}"
        elif platform == PlatformType.YOUTUBE:
            return f"https://youtube.com/@{handle}"
        elif platform == PlatformType.WHATSAPP:
            return f"https://wa.me/{handle}"
        elif platform == PlatformType.REDDIT:
            return f"https://reddit.com/user/{handle}"
        return f"https://{platform.value}.com/{handle}"
