"""
Trinetra // Multi-Platform Real-Time Signal Ingestion Fleet.
Modular feed fetchers for Reddit, Google Trends, Hacker News, and News Wires.
Each fetcher returns standardized RawSignal objects for the semantic clustering engine.
"""
import asyncio
import logging
import re
import urllib.parse
import xml.etree.ElementTree as ET
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import List, Tuple, Optional, Set

import feedparser
import httpx
from bs4 import BeautifulSoup
from app.services.analysis.indic_normalizer import normalize_indic_text, transliterate_devanagari

logger = logging.getLogger("trinetra.ingestion")
logger.setLevel(logging.INFO)

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    )
}
_TIMEOUT = 12.0


# ─── Standardised Signal Container ───────────────────────────────────────────

@dataclass
class RawSignal:
    """Platform-agnostic raw signal from any ingestion source."""
    platform: str       # "reddit", "google_trends", "hacker_news", "press"
    source: str         # "r/technology", "Google Trends US", etc.
    title: str
    text: str           # Full concatenated text for embedding
    url: str
    timestamp: datetime
    author: str
    engagement: int = 0


# ─── Helper ──────────────────────────────────────────────────────────────────

def _parse_datetime(raw: str, fallback: datetime) -> datetime:
    """Safely parse a date string, returning *fallback* on any failure."""
    if not raw:
        return fallback
    try:
        from dateutil import parser as dparser
        dt = dparser.parse(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return fallback


def _clean_html(raw: str) -> str:
    """Strip HTML tags and entities from a string."""
    if not raw:
        return ""
    text = re.sub(r"<[^>]+>", " ", raw)
    text = re.sub(r"&[a-z]+;", " ", text)
    return re.sub(r"\s+", " ", text).strip()


from app.services.analysis.trend_source_manager import global_source_manager

# ─── Reddit RSS ──────────────────────────────────────────────────────────────

async def fetch_reddit_feeds() -> List[RawSignal]:
    """Fetch from configurable multi-subreddit Atom/RSS feeds with zero bot-blocking and high density."""
    signals: List[RawSignal] = []
    now = datetime.now(timezone.utc)

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        )
    }

    sources = global_source_manager.get_sources(platform="reddit", enabled_only=True)
    if not sources:
        return signals

    async with httpx.AsyncClient(
        headers=headers, timeout=_TIMEOUT, follow_redirects=True
    ) as client:
        for src in sources:
            feed_name = src.get("name", "Reddit Feed")
            target = src.get("target", "").strip()
            if target.startswith("http"):
                feed_url = target
            else:
                clean_subs = target.replace("r/", "").strip()
                feed_url = f"https://www.reddit.com/r/{clean_subs}/hot.rss?limit=50"

            try:
                resp = await client.get(feed_url)
                if resp.status_code != 200:
                    logger.debug("Reddit feed %s returned HTTP %s", feed_name, resp.status_code)
                    continue
                parsed = feedparser.parse(resp.content)
                for entry in parsed.entries:
                    title = entry.get("title", "").strip()
                    if not title:
                        continue
                    summary = _clean_html(entry.get("summary", ""))
                    dt = _parse_datetime(entry.get("updated"), now)

                    # Determine subreddit if present in link or tags
                    link = entry.get("link", "")
                    sub_match = re.search(r"reddit\.com/r/([^/]+)/", link)
                    sub_name = f"r/{sub_match.group(1)}" if sub_match else "r/reddit"

                    signals.append(RawSignal(
                        platform="reddit",
                        source=sub_name,
                        title=title,
                        text=f"{title} {summary}".strip(),
                        url=link,
                        timestamp=dt,
                        author=entry.get("author", "u/community"),
                        engagement=180,
                    ))
            except Exception as exc:
                logger.debug("Reddit feed %s fetch error: %s", feed_name, exc)

    logger.info("Fetched %d real-time Reddit signals across %d active feeds.", len(signals), len(sources))
    return signals


# ─── Google Trends RSS (Dynamic Geos) ────────────────────────────────────────

async def fetch_google_trends() -> List[RawSignal]:
    """Fetch trending search queries from Google Trends RSS across dynamic enabled geos."""
    signals: List[RawSignal] = []
    now = datetime.now(timezone.utc)

    sources = global_source_manager.get_sources(platform="google_trends", enabled_only=True)
    if not sources:
        return signals

    async with httpx.AsyncClient(
        headers=_HEADERS, timeout=_TIMEOUT, follow_redirects=True
    ) as client:
        for src in sources:
            label = src.get("name", "Google Trends")
            geo = src.get("target", "US").strip().upper()
            url = f"https://trends.google.com/trending/rss?geo={geo}"

            try:
                resp = await client.get(url)
                if resp.status_code != 200:
                    continue

                root = ET.fromstring(resp.text)
                ns = "{https://trends.google.com/trending/rss}"

                for item in root.findall(".//item")[:15]:
                    title = item.findtext("title", "")
                    if not title:
                        continue
                    traffic_raw = item.findtext(f"{ns}approx_traffic", "10000+")
                    dt = _parse_datetime(item.findtext("pubDate", ""), now)

                    traffic = 10_000
                    try:
                        traffic = int(traffic_raw.replace("+", "").replace(",", "").strip())
                    except (ValueError, AttributeError):
                        pass

                    signals.append(RawSignal(
                        platform="google_trends",
                        source=label,
                        title=title,
                        text=title,
                        url=f"https://www.google.com/search?q={urllib.parse.quote(title)}",
                        timestamp=dt,
                        author="Google Search Index",
                        engagement=min(500, max(60, traffic // 150)),
                    ))
            except Exception as exc:
                logger.debug("Google Trends %s fetch error: %s", label, exc)

    return signals


# ─── Hacker News Algolia ─────────────────────────────────────────────────────

async def fetch_hacker_news() -> List[RawSignal]:
    """Fetch latest stories from Hacker News via the Algolia real-time API."""
    signals: List[RawSignal] = []
    now = datetime.now(timezone.utc)

    try:
        async with httpx.AsyncClient(headers=_HEADERS, timeout=_TIMEOUT) as client:
            resp = await client.get(
                "https://hn.algolia.com/api/v1/search_by_date",
                params={"tags": "story", "hitsPerPage": 30},
            )
            if resp.status_code != 200:
                return signals

            for hit in resp.json().get("hits", []):
                title = hit.get("title", "")
                if not title:
                    continue

                url = hit.get("url") or (
                    f"https://news.ycombinator.com/item?id={hit.get('objectID', '')}"
                )
                dt = _parse_datetime(hit.get("created_at"), now)
                points = hit.get("points") or 0
                comments = hit.get("num_comments") or 0

                signals.append(RawSignal(
                    platform="hacker_news",
                    source="Hacker News",
                    title=title,
                    text=title,
                    url=url,
                    timestamp=dt,
                    author=hit.get("author", "hn_user"),
                    engagement=min(500, points + comments),
                ))
    except Exception as exc:
        logger.debug("Hacker News fetch error: %s", exc)

    return signals


# ─── Global & Indian News Wires (Google News RSS) ────────────────────────────

async def fetch_news_wires() -> List[RawSignal]:
    """Fetch breaking news wires from dynamically configured Google News RSS and custom wires."""
    signals: List[RawSignal] = []
    now = datetime.now(timezone.utc)

    sources = global_source_manager.get_sources(platform="press", enabled_only=True)
    if not sources:
        return signals

    async with httpx.AsyncClient(
        headers=_HEADERS, timeout=_TIMEOUT, follow_redirects=True
    ) as client:
        for src in sources:
            label = src.get("name", "News Wire")
            url = src.get("target", "").strip()
            if not url.startswith("http"):
                url = f"https://news.google.com/rss/search?q={urllib.parse.quote(url)}&hl=en-US&gl=US&ceid=US:en"

            try:
                resp = await client.get(url)
                if resp.status_code != 200:
                    continue
                parsed = feedparser.parse(resp.content)
                for entry in parsed.entries[:12]:
                    title = entry.get("title", "")
                    link = entry.get("link", "")
                    dt = _parse_datetime(entry.get("published", ""), now)

                    source_obj = entry.get("source", {})
                    source_name = (
                        source_obj.get("title", "News Wire")
                        if isinstance(source_obj, dict)
                        else (source_obj or "News Wire")
                    )

                    summary = _clean_html(entry.get("summary", "")).strip()
                    signals.append(RawSignal(
                        platform="press",
                        source=label,
                        title=title,
                        text=f"{title}. {summary}" if summary else title,
                        url=link,
                        timestamp=dt,
                        author=str(source_name),
                        engagement=100,
                    ))
            except Exception as exc:
                logger.debug("News feed '%s' error: %s", label, exc)

    return signals


# ─── Twitter / X Authenticated & Live Regional Trending Ingestion ─────────────

_X_BEARER = "AAAAAAAAAAAAAAAAAAAAANRILgAAAAAAnNwIzUejRCOuH5E6I8xnZz4puTs%3D1Zv7ttfk8LF81IUq16cHjhLTvJu4FA33AGWWjCpTnA"
_OSAM_X_COOKIES_DIR = r"E:\social_sherlock\scrapper\Osam\cookies\x"


def _extract_x_credentials() -> List[Tuple[str, str]]:
    """Extract auth_token and ct0 from Osam Netscape cookie files."""
    import glob
    creds = []
    cookie_files = glob.glob(os.path.join(_OSAM_X_COOKIES_DIR, "*.txt"))
    for cf in cookie_files:
        try:
            with open(cf, "r", encoding="utf-8", errors="ignore") as f:
                auth_token, ct0 = None, None
                for line in f:
                    if "\tauth_token\t" in line:
                        auth_token = line.strip().split("\t")[-1]
                    elif "\tct0\t" in line:
                        ct0 = line.strip().split("\t")[-1]
                if auth_token and ct0:
                    creds.append((auth_token, ct0))
        except Exception as e:
            logger.debug("Failed reading cookie file %s: %s", cf, e)
    return creds


async def fetch_x_trending() -> List[RawSignal]:
    """
    Fetch high-velocity trending topics from Twitter/X using configured regional trackers.
    Combines:
      1. Live public hourly trend telemetry with verified post counts.
      2. Authenticated Osam X session cookies if available.
    """
    signals: List[RawSignal] = []
    now = datetime.now(timezone.utc)
    seen_trends: Set[str] = set()

    sources = global_source_manager.get_sources(platform="x", enabled_only=True)

    async with httpx.AsyncClient(headers=_HEADERS, timeout=_TIMEOUT, follow_redirects=True) as client:
        # 1. Configured regional live trending trackers
        for src in sources:
            region = src.get("name", "X Trending")
            target = src.get("target", "").strip()
            if target.startswith("http"):
                url = target
            else:
                clean_loc = target.lower().strip().replace(" ", "-")
                url = f"https://trends24.in/{clean_loc}/"

            try:
                resp = await client.get(url)
                if resp.status_code != 200:
                    continue
                soup = BeautifulSoup(resp.text, "html.parser")
                trend_cards = soup.find_all("ol", class_="trend-card__list")
                if not trend_cards:
                    continue
                latest_card = trend_cards[0]
                items = latest_card.find_all("li")

                for li in items[:25]:
                    link_el = li.find("a")
                    if not link_el:
                        continue
                    name = link_el.get_text(strip=True)
                    if not name or len(name) < 2:
                        continue
                    norm = name.lower()
                    if norm in seen_trends:
                        continue
                    seen_trends.add(norm)

                    # Extract tweet volume if available e.g. "124K"
                    count_el = li.find("span", class_="tweet-count")
                    count_str = count_el.get_text(strip=True) if count_el else ""

                    engagement = 160
                    if count_str:
                        clean_num = count_str.replace("K", "").replace("M", "").replace(",", "").strip()
                        try:
                            val = float(clean_num)
                            if "M" in count_str:
                                engagement = min(500, int(val * 1000))
                            else:
                                engagement = min(500, max(120, int(val * 10)))
                        except Exception:
                            pass

                    clean_name = name.lstrip("#")
                    norm_name = normalize_indic_text(clean_name)
                    context_desc = f"{norm_name} ({region})"

                    signals.append(RawSignal(
                        platform="x",
                        source=f"X Trending ({region})",
                        title=name,
                        text=context_desc,
                        url=f"https://x.com/search?q={urllib.parse.quote(name)}",
                        timestamp=now,
                        author="@x_trends",
                        engagement=engagement,
                    ))
            except Exception as exc:
                logger.debug("X public tracker error for %s: %s", region, exc)

        # 2. Authenticated Explore tab via Osam cookies
        creds = _extract_x_credentials()
        for auth_token, ct0 in creds:
            headers = {
                "authorization": f"Bearer {_X_BEARER}",
                "x-csrf-token": ct0,
                "user-agent": _HEADERS["User-Agent"],
                "x-twitter-active-user": "yes",
                "x-twitter-auth-type": "OAuth2Session",
                "x-twitter-client-language": "en",
                "cookie": f"auth_token={auth_token}; ct0={ct0}",
            }
            try:
                resp = await client.get(
                    "https://x.com/i/api/2/guide.json",
                    headers=headers,
                    params={"include_page_configuration": "true", "count": 30},
                )
                if resp.status_code != 200:
                    continue

                data = resp.json()
                instructions = data.get("timeline", {}).get("instructions", [])
                for inst in instructions:
                    add_entries = inst.get("addEntries", {}).get("entries", [])
                    for entry in add_entries:
                        module = entry.get("content", {}).get("timelineModule", {})
                        items = module.get("items", [])
                        for item in items:
                            trend = item.get("item", {}).get("content", {}).get("trend", {})
                            if not trend:
                                continue
                            name = trend.get("name", "").strip()
                            if not name or name.lower() in seen_trends:
                                continue
                            seen_trends.add(name.lower())

                            domain = trend.get("domainContext", "")
                            meta = trend.get("trendMetadata", {})
                            post_count_desc = meta.get("metaDescription", "")

                            engagement = 160
                            if "K" in post_count_desc:
                                try:
                                    k_num = float(post_count_desc.split("K")[0].replace(",", "").strip())
                                    engagement = min(500, max(120, int(k_num * 10)))
                                except Exception:
                                    pass

                            signals.append(RawSignal(
                                platform="x",
                                source="X / Twitter Explore",
                                title=name,
                                text=f"{name} {domain} {post_count_desc}".strip(),
                                url=f"https://x.com/search?q={urllib.parse.quote(name)}",
                                timestamp=now,
                                author="@twitter_trends",
                                engagement=engagement,
                            ))
                if creds:
                    break
            except Exception as exc:
                logger.debug("Authenticated X fetch error: %s", exc)

    logger.info("[Ingestion] Successfully extracted %d live X trends across regions.", len(signals))
    return signals


# ─── Telegram Real-Time Broadcast Ingestion ──────────────────────────────────

def clean_telegram_text(text: str) -> str:
    """Strip emojis, promotional noise, channel handles, and junk prefixes."""
    if not text:
        return ""
    # Strip t.me links and promo handles
    t = re.sub(r'https?://\S+', '', text)
    t = re.sub(r't\.me/\S+', '', t)
    t = re.sub(r'@\w+', '', t)
    # Strip Telegram flag emojis and alert icons
    t = re.sub(r'[🔴🚨⚡️⚠️‼️❗️🇷🇺🇺🇦🇮🇱🇵🇸🇺🇸🇮🇷🇨🇳🇬🇧🇫🇷🇩🇪✨]+', ' ', t)
    # Strip common alert noise prefixes (NOW -, LIVE -, BREAKING -, etc.)
    t = re.sub(r'^(BREAKING\s*NEWS|BREAKING|JUST\s*IN|UPDATE|ALERT|REPORT|EXCLUSIVE|NEW|NOW|LIVE|WATCH)\s*[:\-–—]\s*', '', t, flags=re.IGNORECASE)
    # Normalize spaces
    return re.sub(r'\s+', ' ', t).strip()


async def fetch_telegram_trends() -> List[RawSignal]:
    """Fetch live broadcast intelligence from configured Telegram public news channels."""
    signals: List[RawSignal] = []
    now = datetime.now(timezone.utc)

    sources = global_source_manager.get_sources(platform="telegram", enabled_only=True)
    if not sources:
        return signals

    async with httpx.AsyncClient(
        headers=_HEADERS, timeout=_TIMEOUT, follow_redirects=True
    ) as client:
        for src in sources:
            ch = src.get("target", "").lstrip("@").strip()
            label = src.get("name", ch)
            try:
                resp = await client.get(f"https://t.me/s/{ch}")
                if resp.status_code != 200:
                    continue
                soup = BeautifulSoup(resp.text, "html.parser")
                messages = soup.find_all(class_="tgme_widget_message_wrap")
                for msg in reversed(messages[-12:]):
                    text_el = msg.find(class_="tgme_widget_message_text")
                    if not text_el:
                        continue
                    raw_text = text_el.get_text(separator=" ", strip=True)
                    cleaned = clean_telegram_text(raw_text)
                    if len(cleaned) < 30 or "fragment.com" in raw_text or "sticker" in raw_text.lower():
                        continue

                    # Filter out Telegram feature announcements / changelogs
                    if any(w in cleaned.lower() for w in ["telegram update", "version", "new features", "animated emoji", "stickers"]):
                        continue

                    # Extract coherent title: find first meaningful sentence
                    parts = [p.strip() for p in re.split(r'[\n.!?]+', cleaned) if len(p.strip()) > 15]
                    if not parts:
                        title = cleaned[:90].strip()
                    elif len(parts[0]) < 35 and len(parts) > 1:
                        title = f"{parts[0]}: {parts[1]}"[:90].strip()
                    else:
                        title = parts[0][:90].strip()

                    link_el = msg.find("a", class_="tgme_widget_message_date")
                    post_url = link_el.get("href") if link_el else f"https://t.me/s/{ch}"
                    time_el = msg.find("time")
                    dt_str = time_el.get("datetime") if time_el else None
                    dt = _parse_datetime(dt_str, now)

                    signals.append(RawSignal(
                        platform="telegram",
                        source=f"Telegram ({label})",
                        title=title,
                        text=cleaned[:600],
                        url=post_url,
                        timestamp=dt,
                        author=f"@{ch}",
                        engagement=200,
                    ))
            except Exception as exc:
                logger.debug("Telegram @%s fetch error: %s", ch, exc)

    logger.info("[Ingestion] Successfully extracted %d clean Telegram broadcast signals across %d channels.", len(signals), len(sources))
    return signals


# ─── YouTube Real-Time Breaking & High-Authority RSS Ingestion ───────────────

async def fetch_youtube_trending() -> List[RawSignal]:
    """
    Fetch verified breaking news and high-velocity trending video signals from YouTube
    using dynamically configured channel feeds and search queries.
    """
    signals: List[RawSignal] = []
    now = datetime.now(timezone.utc)
    seen_urls: Set[str] = set()

    sources = global_source_manager.get_sources(platform="youtube", enabled_only=True)
    if not sources:
        return signals

    rss_sources = [s for s in sources if s.get("target_type") == "channel_id" or s.get("target", "").startswith("UC")]
    search_sources = [s for s in sources if s.get("target_type") == "search_query" or not s.get("target", "").startswith("UC")]

    async with httpx.AsyncClient(
        headers=_HEADERS, timeout=_TIMEOUT, follow_redirects=True
    ) as client:
        # 1. Configured YouTube RSS channels
        for src in rss_sources:
            ch_name = src.get("name", "YouTube Channel")
            cid = src.get("target", "").strip()
            try:
                rss_url = f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"
                resp = await client.get(rss_url)
                if resp.status_code != 200:
                    continue
                feed = feedparser.parse(resp.content)
                for entry in feed.entries[:6]:
                    title = entry.get("title", "").strip()
                    if not title or len(title) < 15:
                        continue
                    # Clean out channel tags, #shorts, etc.
                    clean_title = re.sub(r'#\w+', '', title).strip()
                    clean_title = re.sub(r'\s*\|\s*(BBC News|Reuters|DW News|WION|India Today|NDTV|Sky News|CNN|ABC News).*$', '', clean_title, flags=re.IGNORECASE).strip()
                    if len(clean_title) < 10:
                        clean_title = title

                    link = entry.get("link", "")
                    if link in seen_urls:
                        continue
                    seen_urls.add(link)

                    summary = entry.get("summary", "") or entry.get("media_description", "") or clean_title
                    dt = _parse_datetime(entry.get("published"), now)

                    signals.append(RawSignal(
                        platform="youtube",
                        source=f"YouTube ({ch_name})",
                        title=clean_title[:85],
                        text=f"{clean_title} - {summary[:250]}".strip(),
                        url=link,
                        timestamp=dt,
                        author=ch_name,
                        engagement=280,
                    ))
            except Exception as exc:
                logger.debug("YouTube RSS %s error: %s", ch_name, exc)

        # 2. Configured YouTube search queries
        for src in search_sources:
            query_name = src.get("name", "YouTube Search")
            target_q = src.get("target", "").strip()
            if target_q.startswith("http"):
                url = target_q
            else:
                url = f"https://www.youtube.com/results?search_query={urllib.parse.quote(target_q)}"

            try:
                resp = await client.get(url)
                if resp.status_code != 200:
                    continue
                raw_titles = re.findall(r'"title":\{"runs":\[\{"text":"(.*?)"\}\]', resp.text)
                raw_ids = re.findall(r'"videoId":"([a-zA-Z0-9_-]{11})"', resp.text)
                seen_local = set()

                for i, t in enumerate(raw_titles[:15]):
                    if len(t) < 18 or t in ["Try searching to get started", "Keyboard shortcuts", "Playback", "General", "Subtitles/CC"]:
                        continue
                    if t.lower() in seen_local:
                        continue
                    seen_local.add(t.lower())

                    clean_t = _clean_html(t).replace("\\u0026", "&").replace("\\'", "'").strip()
                    clean_t = re.sub(r'#\w+', '', clean_t).strip()
                    vid = raw_ids[i] if i < len(raw_ids) else ""
                    video_url = f"https://www.youtube.com/watch?v={vid}" if len(vid) == 11 else f"https://www.youtube.com/results?search_query={urllib.parse.quote(clean_t)}"
                    if video_url in seen_urls:
                        continue
                    seen_urls.add(video_url)

                    signals.append(RawSignal(
                        platform="youtube",
                        source=f"YouTube ({query_name})",
                        title=clean_t[:85],
                        text=clean_t,
                        url=video_url,
                        timestamp=now,
                        author="YouTube Broadcast",
                        engagement=240,
                    ))
            except Exception as exc:
                logger.debug("YouTube search error %s: %s", query_name, exc)

    logger.info("[Ingestion] Successfully extracted %d live YouTube video signals.", len(signals))
    return signals


# ─── Aggregator ──────────────────────────────────────────────────────────────

_SOURCE_NAMES = ["Reddit", "Telegram", "YouTube", "Google Trends", "Hacker News", "News Wires", "Twitter / X"]


async def fetch_all_sources() -> List[RawSignal]:
    """Concurrently fetch from all platforms and return a merged signal list."""
    results = await asyncio.gather(
        fetch_reddit_feeds(),
        fetch_telegram_trends(),
        fetch_youtube_trending(),
        fetch_google_trends(),
        fetch_hacker_news(),
        fetch_news_wires(),
        fetch_x_trending(),
        return_exceptions=True,
    )

    all_signals: List[RawSignal] = []
    for idx, result in enumerate(results):
        name = _SOURCE_NAMES[idx]
        if isinstance(result, BaseException):
            logger.warning("[Ingestion] %s failed: %s", name, result)
        elif isinstance(result, list):
            for sig in result:
                sig.text = normalize_indic_text(sig.text)
                all_signals.append(sig)
            logger.info("[Ingestion] %s: %d signals", name, len(result))

    active = sum(1 for r in results if isinstance(r, list) and r)
    logger.info(
        "[Ingestion] Total: %d raw signals from %d/%d sources",
        len(all_signals), active, len(results),
    )
    return all_signals
