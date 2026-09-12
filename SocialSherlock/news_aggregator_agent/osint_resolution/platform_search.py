"""
Multi-Platform OSINT Public Profile Discovery Engine.
Generates and extracts public handles for X, Facebook, Instagram, YouTube, Reddit, Discord, LinkedIn, Telegram, and Email.
"""

from __future__ import annotations
import re
import logging
from typing import List, Dict, Optional, Any
from urllib.parse import urlparse

from news_aggregator_agent.models.entity import CanonicalEntity
from news_aggregator_agent.models.handle import PlatformType, HandleScope

logger = logging.getLogger(__name__)


class PlatformSearchEngine:
    """
    Discovers candidate social profiles across 9+ platforms for personalities and organizations.
    """

    PLATFORM_PATTERNS = {
        PlatformType.X: [
            r"(?:twitter\.com|x\.com)/([A-Za-z0-9_]{1,15})",
            r"(?<![\w.+-])@([A-Za-z0-9_]{1,15})\b",
            r"(?:x|twitter)\s+(?:handle|account|page)\s*[:\-]?\s*['\"]?@?([A-Za-z0-9_]{1,15})['\"]?"
        ],
        PlatformType.INSTAGRAM: [
            r"instagram\.com/([A-Za-z0-9_.]+)",
            r"(?:ig:\s*@?|instagram:\s*@?)([A-Za-z0-9_.]+)",
            r"(?:on\s+instagram|instagram\s+page|insta\s+page|instagram\s+account|insta\s+account|instagram\s+handle|insta\s+post)\s*(?:named|called|of|handle)?\s*['\"]?@?([A-Za-z0-9_.]+)['\"]?",
            r"(?:handle|page|account)\s*['\"]?@([A-Za-z0-9_.]+)['\"]?\s*(?:on\s+instagram|on\s+insta)?"
        ],
        PlatformType.FACEBOOK: [
            r"facebook\.com/([A-Za-z0-9_.]+)",
            r"fb\.com/([A-Za-z0-9_.]+)"
        ],
        PlatformType.YOUTUBE: [
            r"youtube\.com/@([A-Za-z0-9_.-]+)",
            r"youtube\.com/c/([A-Za-z0-9_.-]+)",
            r"youtube\.com/user/([A-Za-z0-9_.-]+)"
        ],
        PlatformType.LINKEDIN: [
            r"linkedin\.com/in/([A-Za-z0-9_-]+)",
            r"linkedin\.com/company/([A-Za-z0-9_-]+)"
        ],
        PlatformType.TELEGRAM: [
            r"t\.me/([A-Za-z0-9_]+)",
            r"telegram\.me/([A-Za-z0-9_]+)"
        ],
        PlatformType.REDDIT: [
            r"reddit\.com/u(?:ser)?/([A-Za-z0-9_-]+)"
        ],
        PlatformType.DISCORD: [
            r"discord\.gg/([A-Za-z0-9_-]+)",
            r"discord\.com/invite/([A-Za-z0-9_-]+)"
        ]
    }

    GENERIC_STOPWORDS = {
        "share", "home", "about", "contact", "login", "signup", "terms", "privacy", "post", "posts",
        "video", "videos", "intent", "states", "has", "called", "named", "was", "had", "after", "before",
        "the", "and", "that", "this", "with", "from", "over", "for", "not", "but", "are", "were", "will",
        "would", "could", "should", "all", "any", "each", "every", "such", "more", "most", "many", "some",
        "few", "into", "onto", "upon", "against", "between", "through", "during", "above", "below",
        "under", "behind", "beyond", "inside", "outside", "page", "pages", "account", "accounts", "handle",
        "handles", "profile", "link", "links", "user", "users", "photo", "photos", "story", "stories",
        "reel", "reels", "feed", "timeline", "comment", "comments", "like", "likes", "follow", "followers",
        "following", "reads", "stated", "says", "spoke", "spokesperson", "article", "report", "news", "media",
        "sees", "name", "view", "also", "been", "have", "said", "just", "then", "them", "they", "here"
    }

    @classmethod
    def extract_handles_from_text(
        cls,
        text: str,
        entity: CanonicalEntity,
        source_url: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Extract explicit social profile links or @mentions appearing in article text,
        filtering out generic English stopwords and common nouns.
        """
        candidates: List[Dict[str, Any]] = []
        seen = set()

        for platform, patterns in cls.PLATFORM_PATTERNS.items():
            for pat in patterns:
                for match in re.finditer(pat, text, re.IGNORECASE):
                    handle_name = match.group(1).strip().lstrip("@").rstrip(".")
                    handle_lower = handle_name.lower()

                    # Ignore short tokens, punctuation, numbers, and generic stopwords
                    if len(handle_name) < 3 or handle_lower in cls.GENERIC_STOPWORDS or handle_name.isdigit():
                        continue

                    key = (platform.value, handle_lower)
                    if key in seen:
                        continue
                    seen.add(key)

                    # Determine scope: Corporate if org name in handle or entity is ORG, else Personal
                    scope = cls._determine_scope(handle_name, entity)

                    candidates.append({
                        "platform": platform.value,
                        "handle_name": handle_name,
                        "profile_url": cls._build_profile_url(platform, handle_name),
                        "scope": scope.value,
                        "bio": f"Profile for {entity.canonical_name} detected in news coverage.",
                        "source_url": source_url or "article_text_extraction",
                        "network_connections": entity.aliases,
                        "topics": [entity.canonical_name, entity.entity_type.value]
                    })

        return candidates



    @classmethod
    def _determine_scope(cls, handle_name: str, entity: CanonicalEntity) -> HandleScope:
        """Classify handle as Personal vs Corporate / Official."""
        if entity.entity_type.value != "PERSON":
            return HandleScope.CORPORATE
        
        handle_lower = handle_name.lower()
        if any(kw in handle_lower for kw in ["office", "bureau", "hq", "team", "press", "media", "dept", "official"]):
            return HandleScope.OFFICIAL
        return HandleScope.PERSONAL

    @classmethod
    def _build_profile_url(cls, platform: PlatformType, handle: str) -> str:
        """Construct full URL from platform and handle."""
        if platform in {PlatformType.X, PlatformType.TWITTER}:
            return f"https://x.com/{handle}"
        elif platform == PlatformType.INSTAGRAM:
            return f"https://instagram.com/{handle}"
        elif platform == PlatformType.FACEBOOK:
            return f"https://facebook.com/{handle}"
        elif platform == PlatformType.YOUTUBE:
            return f"https://youtube.com/@{handle}"
        elif platform == PlatformType.LINKEDIN:
            return f"https://linkedin.com/in/{handle}"
        elif platform == PlatformType.TELEGRAM:
            return f"https://t.me/{handle}"
        elif platform == PlatformType.REDDIT:
            return f"https://reddit.com/user/{handle}"
        elif platform == PlatformType.DISCORD:
            return f"https://discord.gg/{handle}"
        return f"https://{platform.value}.com/{handle}"
