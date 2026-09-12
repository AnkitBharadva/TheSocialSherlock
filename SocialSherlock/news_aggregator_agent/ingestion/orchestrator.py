"""
Multi-Feed Ingestion Orchestrator.
Coordinates RSS Feeds, NewsAPI, Trafilatura Full-Text Extraction, and Temporal Normalization.
"""

from __future__ import annotations
import asyncio
import logging
from typing import List, Optional, Dict, Any
from urllib.parse import urlparse
from datetime import datetime, timezone

from news_aggregator_agent.config import config
from news_aggregator_agent.models.article import RawArticle, ProcessedArticle, TemporalMetadata
from news_aggregator_agent.ingestion.fulltext_extractor import FullTextExtractor
from news_aggregator_agent.ingestion.temporal_normalizer import TemporalNormalizer
from news_aggregator_agent.ingestion.rss_fetcher import RSSFetcher
from news_aggregator_agent.ingestion.newsapi_fetcher import NewsAPIFetcher

logger = logging.getLogger(__name__)


class MultiFeedIngestionPipeline:
    """
    Ingestion Stage: Pulls raw articles from multiple feeds, extracts full text,
    normalizes timestamps to ISO 8601 UTC, and produces ProcessedArticle streams.
    """

    def __init__(self):
        self.extractor = FullTextExtractor()
        self.rss_fetcher = RSSFetcher()
        self.newsapi_fetcher = NewsAPIFetcher()

    async def ingest_topic(
        self,
        topic: str,
        limit: int = 20,
        concurrency: int = 5
    ) -> List[ProcessedArticle]:
        """
        Discover and ingest articles for a topic/query across RSS & News APIs,
        extract full-text, and normalize timestamps.
        """
        logger.info(f"Starting multi-feed ingestion for topic: '{topic}'")

        # 1. Fetch raw articles from Google News RSS and NewsAPI in parallel
        rss_task = self.rss_fetcher.fetch_by_topic(topic, limit=limit)
        newsapi_task = self.newsapi_fetcher.search_newsapi(topic, page_size=limit)

        raw_rss, raw_api = await asyncio.gather(rss_task, newsapi_task, return_exceptions=True)

        raw_articles: List[RawArticle] = []
        if isinstance(raw_rss, list):
            raw_articles.extend(raw_rss)
        if isinstance(raw_api, list):
            raw_articles.extend(raw_api)

        # Deduplicate raw URLs
        unique_raw: List[RawArticle] = []
        seen_urls = set()
        for raw in raw_articles:
            if raw.url not in seen_urls:
                seen_urls.add(raw.url)
                unique_raw.append(raw)

        logger.info(f"Retrieved {len(unique_raw)} unique raw article links for '{topic}'")

        # 2. Extract full text and normalize timestamps with bounded concurrency
        semaphore = asyncio.Semaphore(concurrency)

        async def process_one(raw: RawArticle) -> Optional[ProcessedArticle]:
            async with semaphore:
                return await self.process_raw_article(raw)

        tasks = [process_one(raw) for raw in unique_raw]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        processed: List[ProcessedArticle] = []
        for res in results:
            if isinstance(res, ProcessedArticle):
                processed.append(res)

        logger.info(f"Successfully extracted full text for {len(processed)} articles")
        return processed

    async def ingest_feed(
        self,
        feed_url: str,
        limit: int = 20,
        concurrency: int = 5
    ) -> List[ProcessedArticle]:
        """Ingest articles directly from a specific RSS/Atom feed URL."""
        logger.info(f"Ingesting direct feed: {feed_url}")
        raw_articles = await self.rss_fetcher.fetch_feed(feed_url, limit=limit)

        unique_raw: List[RawArticle] = []
        seen = set()
        for r in raw_articles:
            if r.url not in seen:
                seen.add(r.url)
                unique_raw.append(r)

        semaphore = asyncio.Semaphore(concurrency)

        async def process_one(raw: RawArticle) -> Optional[ProcessedArticle]:
            async with semaphore:
                return await self.process_raw_article(raw)

        tasks = [process_one(raw) for raw in unique_raw]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        return [r for r in results if isinstance(r, ProcessedArticle)]

    async def ingest_urls(
        self,
        urls: List[str],
        source_name: str = "DirectIngest",
        concurrency: int = 5
    ) -> List[ProcessedArticle]:
        """Ingest a specific list of direct article URLs."""
        semaphore = asyncio.Semaphore(concurrency)

        async def process_url(url: str) -> Optional[ProcessedArticle]:
            async with semaphore:
                raw = RawArticle(url=url, title="Pending Extraction", source_name=source_name)
                return await self.process_raw_article(raw)

        tasks = [process_url(u) for u in urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        return [r for r in results if isinstance(r, ProcessedArticle)]

    async def process_raw_article(self, raw: RawArticle) -> Optional[ProcessedArticle]:
        """Extract full-text, normalize time, and create ProcessedArticle."""
        try:
            # Full text extraction
            extracted = await self.extractor.extract_url(raw.url)
            body_text = extracted.get("body_text", "")

            # If body text extraction is insufficient, fallback to raw_summary
            if len(body_text.strip()) < config.ingestion.min_article_length_chars:
                if raw.raw_summary and len(raw.raw_summary.strip()) >= 25:
                    body_text = raw.raw_summary.strip()
                else:
                    logger.debug(f"Skipping article {raw.url} (insufficient body text)")
                    return None

            # Prioritize clean RSS item headline, falling back to extracted HTML title only if raw title is missing or generic
            generic_titles = {
                "google news", "home", "latest news", "breaking news", "news", "top stories",
                "india news", "world news", "front page", "daily news", "headlines", "home page"
            }
            raw_t = (raw.title or "").strip()
            ext_t = (extracted.get("title") or "").strip()

            if raw_t and raw_t.lower() not in generic_titles:
                title = raw_t
            elif ext_t and ext_t.lower() not in generic_titles:
                title = ext_t
            else:
                title = raw_t or ext_t or "Untitled News Report"
            raw_date = extracted.get("published_raw") or raw.raw_published

            temp_meta = TemporalNormalizer.normalize(raw_date)
            final_url = extracted.get("resolved_url") or raw.url
            domain = raw.source_domain or extracted.get("domain") or urlparse(final_url).netloc
            if domain == "news.google.com" and extracted.get("domain"):
                domain = extracted["domain"]

            art_id = ProcessedArticle.generate_id(final_url, temp_meta.normalized_date_str)

            article_metadata = {
                "is_relative_date": temp_meta.is_relative,
                "original_date_str": temp_meta.original_str,
                "extraction_method": extracted.get("extraction_method", "summary_fallback"),
                "source_type": raw.source_type,
                "gateway": raw.metadata.get("gateway", raw.source_name),
                "publisher_name": raw.source_name,
                "publisher_domain": domain,
                "publisher_href": raw.metadata.get("publisher_href"),
                "original_rss_url": raw.url
            }

            return ProcessedArticle(
                article_id=art_id,
                url=final_url,
                title=title,
                author=extracted.get("author"),
                source_name=raw.source_name,
                source_domain=domain,
                published_at=temp_meta.published_at,
                published_iso=temp_meta.normalized_date_str,
                body_text=body_text,
                clean_markdown=extracted.get("clean_markdown"),
                word_count=len(body_text.split()),
                language=extracted.get("language", "en"),
                metadata=article_metadata
            )
        except Exception as exc:
            logger.error(f"Error processing raw article {raw.url}: {exc}")
            return None

    def process_raw_article_sync(self, raw: RawArticle) -> Optional[ProcessedArticle]:
        """Synchronous version for direct offline or script usage."""
        try:
            extracted = self.extractor.extract_from_html(raw.raw_html or "", url=raw.url)
            body_text = extracted.get("body_text") or raw.raw_summary or ""

            if len(body_text.strip()) < 25:
                return None

            title = extracted.get("title") or raw.title
            raw_date = extracted.get("published_raw") or raw.raw_published
            temp_meta = TemporalNormalizer.normalize(raw_date)
            domain = urlparse(raw.url).netloc
            art_id = ProcessedArticle.generate_id(raw.url, temp_meta.normalized_date_str)

            return ProcessedArticle(
                article_id=art_id,
                url=raw.url,
                title=title,
                author=extracted.get("author"),
                source_name=raw.source_name,
                source_domain=domain,
                published_at=temp_meta.published_at,
                published_iso=temp_meta.normalized_date_str,
                body_text=body_text,
                clean_markdown=extracted.get("clean_markdown"),
                word_count=len(body_text.split()),
                language=extracted.get("language", "en"),
                metadata={
                    "is_relative_date": temp_meta.is_relative,
                    "original_date_str": temp_meta.original_str,
                }
            )
        except Exception as exc:
            logger.error(f"Sync error processing article {raw.url}: {exc}")
            return None
