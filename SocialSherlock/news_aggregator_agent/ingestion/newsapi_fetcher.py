"""
NewsAPI and GNews Client Engine with Graceful Offline/Simulated Fallback.
"""

from __future__ import annotations
import logging
from typing import List, Optional
import httpx

from news_aggregator_agent.config import config
from news_aggregator_agent.models.article import RawArticle

logger = logging.getLogger(__name__)


class NewsAPIFetcher:
    """
    Client for structured News APIs (NewsAPI.org, GNews.io) with resilient fallbacks.
    """

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or config.newsapi_key

    async def search_newsapi(self, query: str, page_size: int = 20) -> List[RawArticle]:
        """Query NewsAPI.org v2/everything endpoint."""
        articles: List[RawArticle] = []
        if not self.api_key:
            logger.debug("No NewsAPI key configured; skipping NewsAPI query.")
            return articles

        url = "https://newsapi.org/v2/everything"
        params = {
            "q": query,
            "pageSize": min(page_size, 100),
            "sortBy": "publishedAt",
            "language": "en",
            "apiKey": self.api_key
        }

        try:
            async with httpx.AsyncClient(timeout=config.ingestion.request_timeout_seconds) as client:
                resp = await client.get(url, params=params)
                if resp.status_code == 200:
                    data = resp.json()
                    for item in data.get("articles", []):
                        art_url = item.get("url")
                        title = item.get("title")
                        if not art_url or not title:
                            continue
                        articles.append(
                            RawArticle(
                                url=art_url,
                                title=title,
                                source_name=item.get("source", {}).get("name", "NewsAPI"),
                                source_type="newsapi",
                                raw_summary=item.get("description"),
                                raw_published=item.get("publishedAt")
                            )
                        )
                else:
                    logger.warning(f"NewsAPI error {resp.status_code}: {resp.text}")
        except Exception as e:
            logger.error(f"Error querying NewsAPI: {e}")

        return articles
