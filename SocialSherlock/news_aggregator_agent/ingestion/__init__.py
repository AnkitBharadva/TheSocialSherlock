"""
Ingestion package for news articles, full text extraction, and temporal normalization.
"""

from news_aggregator_agent.ingestion.fulltext_extractor import FullTextExtractor
from news_aggregator_agent.ingestion.temporal_normalizer import TemporalNormalizer
from news_aggregator_agent.ingestion.rss_fetcher import RSSFetcher
from news_aggregator_agent.ingestion.newsapi_fetcher import NewsAPIFetcher
from news_aggregator_agent.ingestion.orchestrator import MultiFeedIngestionPipeline

__all__ = [
    "FullTextExtractor",
    "TemporalNormalizer",
    "RSSFetcher",
    "NewsAPIFetcher",
    "MultiFeedIngestionPipeline",
]
