"""
RSS Feed Ingestion Engine.
Fetches articles asynchronously from Google News, Reuters, BBC, AP, and custom RSS feeds.
"""

from __future__ import annotations
import asyncio
import logging
from typing import List, Dict, Optional, Any
from urllib.parse import quote_plus, urlparse
import httpx
import feedparser

from news_aggregator_agent.config import config
from news_aggregator_agent.models.article import RawArticle

logger = logging.getLogger(__name__)


class RSSFetcher:
    """
    Multi-feed async RSS ingestor with topic search and deduplicated feed retrieval.
    """

    def __init__(self, feeds: Optional[List[str]] = None, timeout: int = 15):
        self.feeds = feeds or config.ingestion.default_rss_feeds
        self.timeout = timeout
        self.headers = {
            "User-Agent": config.ingestion.user_agent,
            "Accept": "application/rss+xml, application/xml, text/xml, */*",
        }

    @staticmethod
    def get_google_news_topic_url(query: str, hl: str = "en-US", gl: str = "US", ceid: str = "US:en") -> str:
        """Construct Google News RSS topic search URL."""
        encoded_query = quote_plus(query.strip())
        return f"https://news.google.com/rss/search?q={encoded_query}&hl={hl}&gl={gl}&ceid={ceid}"

    async def fetch_feed(self, feed_url: str, limit: int = 25) -> List[RawArticle]:
        """Fetch and parse single RSS feed asynchronously."""
        from news_aggregator_agent.utils.network_security import is_safe_external_url
        is_safe, err_msg = is_safe_external_url(feed_url)
        if not is_safe:
            logger.warning(f"Blocked unsafe RSS feed URL '{feed_url}': {err_msg}")
            return []

        articles: List[RawArticle] = []
        try:
            async with httpx.AsyncClient(
                headers=self.headers,
                timeout=self.timeout,
                follow_redirects=True,
                verify=True
            ) as client:
                resp = await client.get(feed_url)
                if resp.status_code != 200:
                    logger.warning(f"Failed to fetch RSS feed {feed_url}: status {resp.status_code}")
                    return articles

                parsed_feed = feedparser.parse(resp.text)
                feed_title = parsed_feed.feed.get("title", urlparse(feed_url).netloc)

                for entry in parsed_feed.entries[:limit]:
                    link = entry.get("link", "")
                    title = entry.get("title", "").strip()
                    summary = entry.get("summary", "") or entry.get("description", "")
                    published = entry.get("published", "") or entry.get("updated", "")

                    if not link or not title:
                        continue

                    # Extract true publisher name & domain (handling Google News and standard RSS)
                    source_tag = entry.get("source")
                    publisher_name = None
                    publisher_domain = None
                    publisher_href = None

                    if isinstance(source_tag, dict):
                        publisher_name = source_tag.get("title") or source_tag.get("value")
                        publisher_href = source_tag.get("href") or source_tag.get("url")
                        if publisher_href:
                            publisher_domain = urlparse(publisher_href).netloc

                    # Clean source name from titles formatted like "Story Title - SourceName"
                    if " - " in title:
                        parts = title.rsplit(" - ", 1)
                        if len(parts) == 2 and len(parts[1].strip()) < 50:
                            title = parts[0].strip()
                            if not publisher_name or publisher_name == "Google News":
                                publisher_name = parts[1].strip()

                    final_source_name = publisher_name or feed_title
                    final_source_domain = publisher_domain or (urlparse(publisher_href).netloc if publisher_href else urlparse(link).netloc)

                    # If domain is still news.google.com and publisher_name exists, synthesize clean domain
                    if final_source_domain == "news.google.com" and publisher_name:
                        final_source_domain = publisher_name

                    articles.append(
                        RawArticle(
                            url=link,
                            title=title,
                            source_name=final_source_name,
                            source_domain=final_source_domain,
                            source_type="google_news_rss" if "Google News" in feed_title else "rss",
                            raw_summary=summary,
                            raw_published=published,
                            metadata={
                                "gateway": feed_title,
                                "publisher_name": final_source_name,
                                "publisher_domain": final_source_domain,
                                "publisher_href": publisher_href
                            }
                        )
                    )
        except Exception as exc:
            logger.error(f"Error reading feed {feed_url}: {exc}")

        return articles

    async def fetch_multiple_feeds(
        self,
        feed_urls: Optional[List[str]] = None,
        limit_per_feed: int = 20
    ) -> List[RawArticle]:
        """Fetch multiple RSS feeds concurrently."""
        urls = feed_urls or self.feeds
        tasks = [self.fetch_feed(url, limit=limit_per_feed) for url in urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        all_articles: List[RawArticle] = []
        seen_urls = set()

        for res in results:
            if isinstance(res, list):
                for art in res:
                    if art.url not in seen_urls:
                        seen_urls.add(art.url)
                        all_articles.append(art)

        return all_articles

    async def fetch_by_topic(self, topic: str, limit: int = 30) -> List[RawArticle]:
        """Fetch targeted news articles for a given topic/search query via Google News RSS."""
        feed_url = self.get_google_news_topic_url(topic)
        return await self.fetch_feed(feed_url, limit=limit)
