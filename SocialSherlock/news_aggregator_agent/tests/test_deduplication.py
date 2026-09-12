"""
Tests for MinHash Deduplication and Near-Duplicate Story Clustering.
"""

import pytest
from datetime import datetime, timezone
from news_aggregator_agent.deduplication.minhash_service import MinHashService
from news_aggregator_agent.deduplication.simhash_service import SimHashService
from news_aggregator_agent.deduplication.story_clusterer import StoryClusterer
from news_aggregator_agent.models.article import ProcessedArticle


def test_minhash_exact_and_near_duplicate_similarity():
    service = MinHashService(num_perm=128, threshold=0.85)

    text_original = (
        "The United States Senate passed a bipartisan legislation today aimed at establishing "
        "comprehensive safety standards for frontier artificial intelligence models. The bill mandates "
        "third-party security evaluations."
    )
    # Wire reprint with minor wire prefix change
    text_reprint = (
        "WASHINGTON (Reuters) - The United States Senate passed a bipartisan legislation today aimed at "
        "establishing comprehensive safety standards for frontier artificial intelligence models. The bill "
        "mandates third-party security evaluations."
    )
    text_different = (
        "Global financial markets experienced heavy volatility on Tuesday as central banks signaled "
        "potential interest rate adjustments following quarterly economic reports."
    )

    m1 = service.compute_minhash(text_original)
    m2 = service.compute_minhash(text_reprint)
    m3 = service.compute_minhash(text_different)

    sim_reprint = service.compute_jaccard_similarity(m1, m2)
    sim_diff = service.compute_jaccard_similarity(m1, m3)

    assert sim_reprint >= 0.85, f"Expected Jaccard >= 0.85, got {sim_reprint}"
    assert sim_diff < 0.20, f"Expected Jaccard < 0.20, got {sim_diff}"


def test_story_clusterer_wire_folding():
    clusterer = StoryClusterer(threshold=0.80)

    art1 = ProcessedArticle(
        article_id="art_1",
        url="https://apnews.com/article/ai-bill-101",
        title="Senate passes landmark AI safety bill",
        source_name="AP News",
        source_domain="apnews.com",
        published_at=datetime.now(timezone.utc),
        published_iso="2026-08-18T12:00:00Z",
        body_text="The United States Senate approved a sweeping artificial intelligence framework today that mandates strict watermarking and safety evaluations for commercial LLMs.",
        word_count=23
    )

    art2 = ProcessedArticle(
        article_id="art_2",
        url="https://reuters.com/technology/senate-ai-bill-101",
        title="Senate passes landmark AI safety bill",
        source_name="Reuters",
        source_domain="reuters.com",
        published_at=datetime.now(timezone.utc),
        published_iso="2026-08-18T12:05:00Z",
        body_text="WASHINGTON - The United States Senate approved a sweeping artificial intelligence framework today that mandates strict watermarking and safety evaluations for commercial LLMs.",
        word_count=24
    )

    art3 = ProcessedArticle(
        article_id="art_3",
        url="https://bbc.com/sport/football-match",
        title="Champions League Quarterfinals Draw Revealed",
        source_name="BBC Sport",
        source_domain="bbc.co.uk",
        published_at=datetime.now(timezone.utc),
        published_iso="2026-08-18T13:00:00Z",
        body_text="The draw for the upcoming Champions League quarterfinals took place in Switzerland today with several heavyweight clubs set to clash.",
        word_count=21
    )

    # 1. Cluster art1 -> should create new cluster
    c1, is_new_1 = clusterer.cluster_article(art1)
    assert is_new_1 is True
    assert c1.citation_weight == 1
    assert "apnews.com" in c1.source_domains

    # 2. Cluster art2 (wire reprint) -> should fold into c1
    c2, is_new_2 = clusterer.cluster_article(art2)
    assert is_new_2 is False
    assert c2.cluster_id == c1.cluster_id
    assert c2.citation_weight == 2
    assert "reuters.com" in c2.source_domains
    assert len(c2.article_ids) == 2

    # 3. Cluster art3 (unrelated story) -> should create new cluster
    c3, is_new_3 = clusterer.cluster_article(art3)
    assert is_new_3 is True
    assert c3.cluster_id != c1.cluster_id
    assert c3.citation_weight == 1
