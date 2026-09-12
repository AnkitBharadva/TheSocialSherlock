"""
Tests for Ingestion and Temporal Normalization.
"""

import pytest
from datetime import datetime, timezone, timedelta
from news_aggregator_agent.ingestion.temporal_normalizer import TemporalNormalizer
from news_aggregator_agent.ingestion.fulltext_extractor import FullTextExtractor


def test_temporal_normalizer_relative_hours():
    anchor = datetime(2026, 8, 18, 12, 0, 0, tzinfo=timezone.utc)
    res = TemporalNormalizer.normalize("3 hours ago", anchor_date=anchor)
    assert res.is_relative is True
    assert res.published_at == anchor - timedelta(hours=3)
    assert res.normalized_date_str == "2026-08-18T09:00:00Z"


def test_temporal_normalizer_yesterday():
    anchor = datetime(2026, 8, 18, 15, 30, 0, tzinfo=timezone.utc)
    res = TemporalNormalizer.normalize("yesterday", anchor_date=anchor)
    assert res.is_relative is True
    assert res.published_at.day == 17
    assert res.published_at.month == 8
    assert res.published_at.year == 2026


def test_temporal_normalizer_iso_date():
    iso_str = "2026-07-04T10:15:30Z"
    res = TemporalNormalizer.normalize(iso_str)
    assert res.is_relative is False
    assert res.normalized_date_str == "2026-07-04T10:15:30Z"


def test_fulltext_extractor_html_trafilatura():
    sample_html = """
    <!DOCTYPE html>
    <html>
    <head><title>Senate Passes Major AI Safety Bill - Reuters</title></head>
    <body>
        <header><nav>Home | World | Tech</nav></header>
        <article>
            <h1>Senate Passes Major AI Safety Bill</h1>
            <p>WASHINGTON (Reuters) — The United States Senate passed a bipartisan legislation today aimed at establishing comprehensive safety standards for frontier artificial intelligence models.</p>
            <p>The landmark bill, spearheaded by Senator John Doe and Senator Jane Smith, mandates third-party evaluations and watermarking of synthetic media content across all major platforms.</p>
            <p>Tech industry leaders from Silicon Valley and consumer advocacy groups voiced support for the new regulatory framework.</p>
        </article>
        <footer>Copyright 2026 Reuters. All rights reserved.</footer>
    </body>
    </html>
    """
    extractor = FullTextExtractor()
    extracted = extractor.extract_from_html(sample_html, url="https://reuters.com/news/123")
    assert "Senate Passes Major AI Safety Bill" in extracted["body_text"] or "Senate Passes" in extracted["title"]
    assert "bipartisan legislation" in extracted["body_text"]
    assert "Home | World" not in extracted["body_text"]  # Navigation boilerplate stripped
