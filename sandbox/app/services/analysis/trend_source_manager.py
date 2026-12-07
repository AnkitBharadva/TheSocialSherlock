"""
Trinetra // Dynamic Ingestion Source Configuration Manager.
Allows users to add, remove, toggle, and manage ingestion channels across:
  - Telegram (public news & intel channels)
  - YouTube (RSS channel IDs or search discovery queries)
  - Reddit (subreddits and multi-sub feeds)
  - X / Twitter (regional trending trackers & cities)
  - Google Trends (country geo codes)
  - News Wires (RSS feeds and topic sections)

Persists configurations to JSON store and provides dynamic feed lists
to trend_ingestion.py without requiring server restarts.
"""
import json
import logging
import os
import re
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional

logger = logging.getLogger("trinetra.source_manager")
logger.setLevel(logging.INFO)

DATA_FILE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data",
    "trend_ingestion_sources.json"
)

# Initial default fleet seeds
DEFAULT_SOURCES: List[Dict[str, Any]] = [
    # ─── Telegram ─────────────────────────────────────────────────────────────
    {"id": "tg_disclosetv", "platform": "telegram", "name": "Disclose.tv", "target": "disclosetv", "target_type": "channel", "category": "Global News", "enabled": True},
    {"id": "tg_spectatorindex", "platform": "telegram", "name": "The Spectator Index", "target": "spectatorindex", "target_type": "channel", "category": "Geopolitics", "enabled": True},
    {"id": "tg_rtnews", "platform": "telegram", "name": "RT News", "target": "rtnews", "target_type": "channel", "category": "Geopolitics", "enabled": True},
    {"id": "tg_militarysummary", "platform": "telegram", "name": "Military Summary", "target": "militarysummary", "target_type": "channel", "category": "Defense", "enabled": True},
    {"id": "tg_intelslava", "platform": "telegram", "name": "Intel Slava Z", "target": "intelslava", "target_type": "channel", "category": "Conflict Intel", "enabled": True},
    {"id": "tg_ddgeopolitics", "platform": "telegram", "name": "DD Geopolitics", "target": "DDGeopolitics", "target_type": "channel", "category": "Geopolitics", "enabled": True},
    {"id": "tg_geopolitics_live", "platform": "telegram", "name": "Geopolitics Live", "target": "geopolitics_live", "target_type": "channel", "category": "Geopolitics", "enabled": True},
    {"id": "tg_insiderpaper", "platform": "telegram", "name": "Insider Paper", "target": "insiderpaper", "target_type": "channel", "category": "Breaking News", "enabled": True},
    {"id": "tg_bellaboring", "platform": "telegram", "name": "Bella Boring", "target": "bellaboring", "target_type": "channel", "category": "Global Intel", "enabled": True},
    {"id": "tg_ukraine_now", "platform": "telegram", "name": "Ukraine Now", "target": "ukraine_now", "target_type": "channel", "category": "Eastern Europe", "enabled": True},

    # ─── YouTube RSS Channels ────────────────────────────────────────────────
    {"id": "yt_bbc", "platform": "youtube", "name": "BBC News", "target": "UC16niRr50-MSBwiO3YDb3RA", "target_type": "channel_id", "category": "Global News", "enabled": True},
    {"id": "yt_reuters", "platform": "youtube", "name": "Reuters", "target": "UChqUTb7kYRX8-EiaN3XFrSQ", "target_type": "channel_id", "category": "Financial & Global", "enabled": True},
    {"id": "yt_aljazeera", "platform": "youtube", "name": "Al Jazeera English", "target": "UCNye-wNBqNL5ZzHSJj3l8Bg", "target_type": "channel_id", "category": "Middle East & Global", "enabled": True},
    {"id": "yt_dw", "platform": "youtube", "name": "DW News", "target": "UCknLrEdhRCp1aegoMqRaCZg", "target_type": "channel_id", "category": "Europe & Global", "enabled": True},
    {"id": "yt_wion", "platform": "youtube", "name": "WION News", "target": "UC_gUM8rL-Lrg6O3adPW9K1g", "target_type": "channel_id", "category": "South Asia & World", "enabled": True},
    {"id": "yt_indiatoday", "platform": "youtube", "name": "India Today", "target": "UCYPvAwZP8pZhSMWnzuczdHA", "target_type": "channel_id", "category": "India National", "enabled": True},
    {"id": "yt_ndtv", "platform": "youtube", "name": "NDTV", "target": "UCZFMm1mMw0F81Z37aaSuT_Q", "target_type": "channel_id", "category": "India National", "enabled": True},
    {"id": "yt_hindustantimes", "platform": "youtube", "name": "Hindustan Times", "target": "UCm7lHFkt2C9_VUaeDHUp6sw", "target_type": "channel_id", "category": "India National", "enabled": True},
    {"id": "yt_theprint", "platform": "youtube", "name": "The Print", "target": "UC3pnp3sI0_V3fP5lU_qR47w", "target_type": "channel_id", "category": "India Governance & Policy", "enabled": True},
    {"id": "yt_skynews", "platform": "youtube", "name": "Sky News", "target": "UCoMdktPbSTixAyNGwb-UYkQ", "target_type": "channel_id", "category": "UK & Global", "enabled": True},
    {"id": "yt_cnn", "platform": "youtube", "name": "CNN", "target": "UCupvZG-5ko_eiXAupbDfxWw", "target_type": "channel_id", "category": "US & Global", "enabled": True},
    {"id": "yt_abc", "platform": "youtube", "name": "ABC News", "target": "UCBi2mrWuNuyYy4gbM6fU18Q", "target_type": "channel_id", "category": "US & Global", "enabled": True},

    # ─── YouTube Live Search Queries ─────────────────────────────────────────
    {"id": "yt_search_world", "platform": "youtube", "name": "World News Live", "target": "world news today", "target_type": "search_query", "category": "Live Global", "enabled": True},
    {"id": "yt_search_india", "platform": "youtube", "name": "India Breaking News", "target": "india breaking news today", "target_type": "search_query", "category": "Live India", "enabled": True},
    {"id": "yt_search_tech", "platform": "youtube", "name": "Tech News Today", "target": "technology news today", "target_type": "search_query", "category": "Tech & AI", "enabled": True},

    # ─── Reddit Multi-Sub Feeds ──────────────────────────────────────────────
    {
        "id": "reddit_tech_world",
        "platform": "reddit",
        "name": "Global & Technology Discourse",
        "target": "technology+worldnews+news+artificial+geopolitics+wallstreetbets+cybersecurity+science+space+entertainment",
        "target_type": "subreddits",
        "category": "Tech & Geopolitics",
        "enabled": True
    },
    {
        "id": "reddit_india_discourse",
        "platform": "reddit",
        "name": "India National & Defense Discourse",
        "target": "india+indiasocial+IndianDefense+indianews+CricketShitpost+IndianStreetBets",
        "target_type": "subreddits",
        "category": "India Specific",
        "enabled": True
    },
    {
        "id": "reddit_economics_business",
        "platform": "reddit",
        "name": "Economics & Future Tech",
        "target": "india+europe+economics+futurology+gadgets+business+investing",
        "target_type": "subreddits",
        "category": "Markets & Economy",
        "enabled": True
    },

    {
        "id": "reddit_india_new",
        "platform": "reddit",
        "name": "India Breaking Real-Time Discussions",
        "target": "india+indiasocial+IndianDefense+indianews+CricketShitpost/new",
        "target_type": "subreddits",
        "category": "India Breaking",
        "enabled": True
    },
    {
        "id": "reddit_world_new",
        "platform": "reddit",
        "name": "Global Breaking Real-Time Discussions",
        "target": "worldnews+news+technology+artificial+geopolitics/new",
        "target_type": "subreddits",
        "category": "Global Breaking",
        "enabled": True
    },

    # ─── Twitter / X Regional Trackers ───────────────────────────────────────
    {"id": "x_india", "platform": "x", "name": "India National", "target": "https://trends24.in/india/", "target_type": "tracker_url", "category": "India National", "enabled": True},
    {"id": "x_delhi", "platform": "x", "name": "Delhi Metro", "target": "https://trends24.in/india/delhi/", "target_type": "tracker_url", "category": "India Metro", "enabled": True},
    {"id": "x_mumbai", "platform": "x", "name": "Mumbai Metro", "target": "https://trends24.in/india/mumbai/", "target_type": "tracker_url", "category": "India Metro", "enabled": True},
    {"id": "x_bengaluru", "platform": "x", "name": "Bengaluru Metro", "target": "https://trends24.in/india/bengaluru/", "target_type": "tracker_url", "category": "India Tech Hub", "enabled": True},
    {"id": "x_us", "platform": "x", "name": "United States", "target": "https://trends24.in/united-states/", "target_type": "tracker_url", "category": "US National", "enabled": True},
    {"id": "x_uk", "platform": "x", "name": "United Kingdom", "target": "https://trends24.in/united-kingdom/", "target_type": "tracker_url", "category": "UK National", "enabled": True},

    # ─── Google Trends Geos ──────────────────────────────────────────────────
    {"id": "gt_in", "platform": "google_trends", "name": "Google Trends India", "target": "IN", "target_type": "geo_code", "category": "India Trends", "enabled": True},
    {"id": "gt_us", "platform": "google_trends", "name": "Google Trends US", "target": "US", "target_type": "geo_code", "category": "US Trends", "enabled": True},
    {"id": "gt_uk", "platform": "google_trends", "name": "Google Trends UK", "target": "GB", "target_type": "geo_code", "category": "UK Trends", "enabled": True},

    # ─── Global & Indian News Wires (Google News RSS & Wire Feeds) ───────────
    {"id": "nw_in_top", "platform": "press", "name": "India Top Stories", "target": "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en", "target_type": "rss_url", "category": "India Top", "enabled": True},
    {"id": "nw_in_nation", "platform": "press", "name": "India National News", "target": "https://news.google.com/rss/headlines/section/topic/NATION?hl=en-IN&gl=IN&ceid=IN:en", "target_type": "rss_url", "category": "India National", "enabled": True},
    {"id": "nw_in_sports", "platform": "press", "name": "India Sports & Cricket", "target": "https://news.google.com/rss/headlines/section/topic/SPORTS?hl=en-IN&gl=IN&ceid=IN:en", "target_type": "rss_url", "category": "Sports", "enabled": True},
    {"id": "nw_in_business", "platform": "press", "name": "India Business & Markets", "target": "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=en-IN&gl=IN&ceid=IN:en", "target_type": "rss_url", "category": "Markets & Finance", "enabled": True},
    {"id": "nw_in_tech", "platform": "press", "name": "India Tech & AI", "target": "https://news.google.com/rss/headlines/section/topic/TECHNOLOGY?hl=en-IN&gl=IN&ceid=IN:en", "target_type": "rss_url", "category": "Tech & AI", "enabled": True},
    {"id": "nw_in_entertainment", "platform": "press", "name": "Entertainment & Culture", "target": "https://news.google.com/rss/headlines/section/topic/ENTERTAINMENT?hl=en-IN&gl=IN&ceid=IN:en", "target_type": "rss_url", "category": "Entertainment & Culture", "enabled": True},
    {"id": "nw_ndtv_top", "platform": "press", "name": "NDTV National Top Stories", "target": "https://feeds.feedburner.com/ndtvnews-top-stories", "target_type": "rss_url", "category": "India National", "enabled": True},
    {"id": "nw_toi_top", "platform": "press", "name": "Times of India Breaking", "target": "https://timesofindia.indiatimes.com/rssfeedstopstories.cms", "target_type": "rss_url", "category": "India Breaking", "enabled": True},
    {"id": "nw_the_hindu", "platform": "press", "name": "The Hindu National", "target": "https://www.thehindu.com/news/national/feeder/default.rss", "target_type": "rss_url", "category": "India Governance", "enabled": True},
    {"id": "nw_global_break", "platform": "press", "name": "Breaking Global Wire", "target": "https://news.google.com/rss?hl=en-US&gl=US&ceid=US:en", "target_type": "rss_url", "category": "Global Wire", "enabled": True},
    {"id": "nw_global_world", "platform": "press", "name": "World Geopolitics & Defense", "target": "https://news.google.com/rss/headlines/section/topic/WORLD?hl=en-US&gl=US&ceid=US:en", "target_type": "rss_url", "category": "Geopolitics & Defense", "enabled": True},
    {"id": "nw_bbc_world", "platform": "press", "name": "BBC World News Wire", "target": "https://feeds.bbci.co.uk/news/world/rss.xml", "target_type": "rss_url", "category": "Global News", "enabled": True},
]


class TrendSourceManager:
    """Manages configurable ingestion feeds with persistence."""

    def __init__(self, data_path: str = DATA_FILE_PATH):
        self.data_path = data_path
        self._sources: List[Dict[str, Any]] = []
        self._load_sources()

    def _ensure_dir(self):
        dir_name = os.path.dirname(self.data_path)
        if not os.path.exists(dir_name):
            try:
                os.makedirs(dir_name, exist_ok=True)
            except Exception as e:
                logger.error("Failed to create directory %s: %e", dir_name, e)

    def _load_sources(self):
        """Load sources from persistent JSON file, seeding defaults if missing."""
        self._ensure_dir()
        if os.path.exists(self.data_path):
            try:
                with open(self.data_path, "r", encoding="utf-8") as f:
                    self._sources = json.load(f)
                    logger.info("Loaded %d dynamic ingestion sources from %s", len(self._sources), self.data_path)
                    return
            except Exception as e:
                logger.warning("Failed loading sources from %s, re-initializing defaults: %s", self.data_path, e)

        # Fallback / Initial Seed
        self._sources = [dict(s) for s in DEFAULT_SOURCES]
        self._save_sources()

    def _save_sources(self):
        """Save current sources to JSON file atomically."""
        self._ensure_dir()
        tmp_path = f"{self.data_path}.tmp"
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(self._sources, f, indent=2, ensure_ascii=False)
            if os.path.exists(self.data_path):
                os.replace(tmp_path, self.data_path)
            else:
                os.rename(tmp_path, self.data_path)
        except Exception as e:
            logger.error("Failed saving sources to %s: %s", self.data_path, e)
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass

    def get_sources(self, platform: Optional[str] = None, enabled_only: bool = False) -> List[Dict[str, Any]]:
        """Get all or platform-filtered sources."""
        sources = self._sources
        if platform and platform.lower() != "all":
            plat = platform.lower()
            sources = [s for s in sources if s.get("platform", "").lower() == plat]
        if enabled_only:
            sources = [s for s in sources if s.get("enabled", True)]
        return sources

    def add_source(
        self,
        platform: str,
        name: str,
        target: str,
        target_type: str = "channel",
        category: str = "General",
        enabled: bool = True
    ) -> Dict[str, Any]:
        """Add a new source with auto-normalized target values."""
        clean_platform = platform.strip().lower()
        clean_name = name.strip()
        clean_target = target.strip()
        clean_type = target_type.strip().lower()

        # Sanitize targets based on platform
        if clean_platform == "telegram":
            # Strip @ or https://t.me/
            clean_target = re.sub(r'^(https?://)?t\.me/(s/)?', '', clean_target).lstrip('@').strip().strip('/')
            clean_type = "channel"
        elif clean_platform == "youtube":
            if clean_target.startswith("UC") and len(clean_target) == 24:
                clean_type = "channel_id"
            elif "search" in clean_type or not clean_target.startswith("UC"):
                clean_type = "search_query"
        elif clean_platform == "reddit":
            # Strip r/ prefix
            clean_target = re.sub(r'^/?r/', '', clean_target).strip('/')
            clean_type = "subreddits"
        elif clean_platform == "google_trends":
            clean_target = clean_target.upper()[:2]
            clean_type = "geo_code"
        elif clean_platform == "x":
            if not clean_target.startswith("http"):
                clean_type = "city_region"
            else:
                clean_type = "tracker_url"

        # Unique ID
        uid = f"{clean_platform[:2]}_{uuid.uuid4().hex[:8]}"

        new_source = {
            "id": uid,
            "platform": clean_platform,
            "name": clean_name or clean_target,
            "target": clean_target,
            "target_type": clean_type,
            "category": category.strip() or "General",
            "enabled": enabled,
            "created_at": datetime.now(timezone.utc).isoformat()
        }

        self._sources.append(new_source)
        self._save_sources()
        logger.info("Added new %s source: %s (%s)", clean_platform, clean_name, clean_target)
        return new_source

    def toggle_source(self, source_id: str, enabled: Optional[bool] = None) -> Optional[Dict[str, Any]]:
        """Toggle or explicitly set enabled status for a source."""
        for s in self._sources:
            if s.get("id") == source_id:
                if enabled is None:
                    s["enabled"] = not s.get("enabled", True)
                else:
                    s["enabled"] = bool(enabled)
                self._save_sources()
                logger.info("Toggled source %s enabled=%s", source_id, s["enabled"])
                return s
        return None

    def delete_source(self, source_id: str) -> bool:
        """Remove a source by ID."""
        initial_len = len(self._sources)
        self._sources = [s for s in self._sources if s.get("id") != source_id]
        if len(self._sources) < initial_len:
            self._save_sources()
            logger.info("Deleted source %s", source_id)
            return True
        return False

    def reset_to_defaults(self) -> List[Dict[str, Any]]:
        """Reset source list back to default fleet."""
        self._sources = [dict(s) for s in DEFAULT_SOURCES]
        self._save_sources()
        logger.info("Reset all ingestion sources to default fleet.")
        return self._sources


# Global singleton
global_source_manager = TrendSourceManager()
