"""
Trinetra // News Ingestion & Deduplication Engine.
Fetches high-signal news articles across multiple RSS & web endpoints,
extracts clean full-text via Trafilatura, normalizes publish timestamps,
and applies MinHash/Jaccard shingle clustering to group duplicate syndicated wire stories.
"""
import asyncio
import hashlib
import logging
import re
import urllib.parse
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any, Set

import feedparser
import httpx
import trafilatura
from dateutil import parser as date_parser

logger = logging.getLogger("trinetra.scrapers.news")

# Top Indian and Global general news RSS feeds for background monitoring
MONITORED_FEEDS = [
    {"name": "The Hindu", "url": "https://www.thehindu.com/news/national/feeder/default.rss"},
    {"name": "NDTV", "url": "https://feeds.feedburner.com/ndtvnews-top-stories"},
    {"name": "Times of India", "url": "https://timesofindia.indiatimes.com/rssfeedstopstories.cms"},
    {"name": "Economic Times", "url": "https://economictimes.indiatimes.com/news/economy/rssfeeds/1373380680.cms"},
    {"name": "Livemint", "url": "https://www.livemint.com/rss/news"},
]


def _shingle_text(text: str, k: int = 3) -> Set[str]:
    """Create k-character shingle set from lowercase text for MinHash / Jaccard similarity."""
    clean = re.sub(r"\s+", " ", text.lower().strip())
    if len(clean) < k:
        return {clean}
    return {clean[i : i + k] for i in range(len(clean) - k + 1)}


def jaccard_similarity(set_a: Set[str], set_b: Set[str]) -> float:
    """Compute Jaccard similarity between two shingle sets."""
    if not set_a or not set_b:
        return 0.0
    intersection = len(set_a & set_b)
    union = len(set_a | set_b)
    return intersection / union if union > 0 else 0.0


def cluster_articles(articles: List[Dict[str, Any]], threshold: float = 0.55) -> List[Dict[str, Any]]:
    """
    Cluster near-duplicate syndicated stories using shingle Jaccard similarity.
    Assigns a deterministic cluster_id to related stories.
    """
    clusters = []  # List of (representative_shingles, cluster_id)

    for art in articles:
        text_sample = f"{art.get('title', '')} {art.get('summary', '')[:200]}"
        shingles = _shingle_text(text_sample, k=4)
        assigned = False

        for rep_shingles, cid in clusters:
            if jaccard_similarity(shingles, rep_shingles) >= threshold:
                art["cluster_id"] = cid
                assigned = True
                break

        if not assigned:
            # New cluster named after MD5 of the title
            new_cid = f"cluster_{hashlib.md5(art['title'].encode('utf-8')).hexdigest()[:10]}"
            art["cluster_id"] = new_cid
            clusters.append((shingles, new_cid))

    return articles


def _parse_timestamp(raw_date: Optional[str]) -> datetime:
    """Safely parse various datetime formats into UTC datetime."""
    if not raw_date:
        return datetime.now(timezone.utc)
    try:
        dt = date_parser.parse(raw_date)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return datetime.now(timezone.utc)


class NewsScraperEngine:
    """Coordinates news discovery, extraction, and deduplication for an investigation."""

    def __init__(self, timeout: float = 15.0):
        self.timeout = timeout
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        }

    async def search_google_news_rss(self, query: str, limit: int = 15) -> List[Dict[str, Any]]:
        """
        Query Google News RSS for the given keyword.
        Zero rate limits, real-time index, reliable timestamps.
        """
        encoded_q = urllib.parse.quote(query)
        rss_url = f"https://news.google.com/rss/search?q={encoded_q}&hl=en-IN&gl=IN&ceid=IN:en"
        items = []

        try:
            async with httpx.AsyncClient(headers=self.headers, timeout=self.timeout, follow_redirects=True) as client:
                resp = await client.get(rss_url)
                if resp.status_code == 200:
                    feed = feedparser.parse(resp.text)
                    for entry in feed.entries[:limit]:
                        title = entry.get("title", "")
                        # Google News titles are typically "Headline - Source Name"
                        parts = title.rsplit(" - ", 1)
                        headline = parts[0]
                        source = parts[1] if len(parts) > 1 else ""

                        published_at = _parse_timestamp(entry.get("published"))

                        items.append({
                            "title": headline,
                            "url": entry.get("link", ""),
                            "publisher_domain": source,
                            "published_at": published_at,
                            "scraped_at": datetime.now(timezone.utc),
                            "summary": entry.get("summary", ""),
                            "full_text": None,  # Will be extracted
                            "threat_score": 0.0,
                        })
        except Exception as exc:
            logger.warning(f"Error querying Google News RSS for '{query}': {exc}")

        return items

    async def extract_full_text(self, url: str) -> Optional[str]:
        """Fetch article HTML and extract clean readable text using Trafilatura."""
        try:
            async with httpx.AsyncClient(headers=self.headers, timeout=8.0, follow_redirects=True) as client:
                resp = await client.get(url)
                if resp.status_code == 200:
                    extracted = trafilatura.extract(
                        resp.text,
                        include_comments=False,
                        include_tables=False,
                        no_fallback=False
                    )
                    return extracted
        except Exception:
            return None
        return None

    async def ingest_for_queries(self, queries: List[str], max_per_query: int = 8) -> List[Dict[str, Any]]:
        """
        Run parallel news extraction across all expanded search queries.
        Deduplicates by URL, clusters near-duplicate wire copies, extracts full-text.
        """
        tasks = [self.search_google_news_rss(q, limit=max_per_query) for q in queries]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        seen_urls = set()
        all_articles: List[Dict[str, Any]] = []

        for r in results:
            if isinstance(r, list):
                for art in r:
                    url = art.get("url", "")
                    if url and url not in seen_urls:
                        seen_urls.add(url)
                        all_articles.append(art)

        # Apply story clustering
        clustered = cluster_articles(all_articles, threshold=0.50)

        # Extract full-text for top articles (concurrency limited to 5, capped at top 8 for low latency)
        sem = asyncio.Semaphore(5)

        async def _extract_limited(art: Dict[str, Any]):
            async with sem:
                text = await self.extract_full_text(art["url"])
                if text:
                    art["full_text"] = text
                    # Refine summary if empty
                    if not art["summary"]:
                        art["summary"] = text[:300] + "..."

        extract_tasks = [_extract_limited(a) for a in clustered[:8]]
        await asyncio.gather(*extract_tasks, return_exceptions=True)

        logger.info(f"Ingested {len(clustered)} news articles across {len(queries)} queries")
        return clustered


news_engine = NewsScraperEngine()
