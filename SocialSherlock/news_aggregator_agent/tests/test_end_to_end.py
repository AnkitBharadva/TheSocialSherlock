"""
End-to-End Integration Tests for NewsAggregatorAgent.
"""

import pytest
import asyncio
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

from news_aggregator_agent.pipeline import NewsAggregatorAgent
from news_aggregator_agent.graph.storage import StorageManager
from news_aggregator_agent.models.article import RawArticle


def test_full_news_aggregator_pipeline_end_to_end(tmp_path):
    storage = StorageManager(db_path=tmp_path / "test_graph.db")
    agent = NewsAggregatorAgent(storage=storage)

    # Mock raw feed responses with a wire reprint and distinct articles
    mock_raw_articles = [
        RawArticle(
            url="https://apnews.com/article/biden-ai-order-1",
            title="President Biden signs landmark artificial intelligence executive order",
            source_name="Associated Press",
            source_type="rss",
            raw_summary="President Joe Biden signed a comprehensive executive order in Washington today establishing new safety and security guidelines for AI developers.",
            raw_published="2 hours ago"
        ),
        # Wire reprint of the first story
        RawArticle(
            url="https://reuters.com/world/us/biden-ai-order-reprint",
            title="President Biden signs landmark artificial intelligence executive order",
            source_name="Reuters",
            source_type="rss",
            raw_summary="WASHINGTON - President Joe Biden signed a comprehensive executive order in Washington today establishing new safety and security guidelines for AI developers.",
            raw_published="1 hour ago"
        ),
        # Distinct second story
        RawArticle(
            url="https://bloomberg.com/news/apple-earnings-report",
            title="Apple unveils new AI chips and hardware in Cupertino",
            source_name="Bloomberg",
            source_type="rss",
            raw_summary="Apple Inc. announced new AI semiconductor architectures in Cupertino, California today, expanding its enterprise computing capabilities.",
            raw_published="yesterday"
        )
    ]

    with patch.object(agent.ingestion_pipeline.rss_fetcher, "fetch_by_topic", new_callable=AsyncMock) as mock_rss, \
         patch.object(agent.ingestion_pipeline.newsapi_fetcher, "search_newsapi", new_callable=AsyncMock) as mock_newsapi:

        mock_rss.return_value = mock_raw_articles
        mock_newsapi.return_value = []

        result = asyncio.run(agent.run_topic_discovery(topic="Artificial Intelligence Policy", limit=10))

        assert result["status"] == "success"
        metrics = result["metrics"]

        # Verify wire folding occurred
        assert metrics["articles_ingested"] >= 3
        assert metrics["story_clusters_created"] >= 2
        assert metrics["duplicates_folded"] >= 1

        # Verify entities auto-committed
        assert metrics["entities_auto_committed"] >= 1
        entity_names = [e["name"] for e in result["entities"]]
        assert any("Biden" in name or "Apple" in name for name in entity_names)

        # Verify knowledge graph nodes and edges
        assert metrics["graph_node_count"] > 0
        assert metrics["graph_edge_count"] > 0
