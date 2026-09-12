"""
Unit and Integration Tests for Autonomous Deep-Dive & OSINT Personality Profiler Engine.
"""

import pytest
import asyncio
from datetime import datetime, timezone
from pathlib import Path

from news_aggregator_agent.models.entity import CanonicalEntity, EntityType
from news_aggregator_agent.models.handle import PlatformType, HandleScope, SocialHandle
from news_aggregator_agent.models.article import StoryCluster, ProcessedArticle
from news_aggregator_agent.deep_dive.scout_agent import DeepDiveScout
from news_aggregator_agent.deep_dive.deep_extractor import DeepEntityRoleExtractor
from news_aggregator_agent.osint_resolution.email_finder import EmailFinder
from news_aggregator_agent.osint_resolution.platform_search import PlatformSearchEngine
from news_aggregator_agent.osint_resolution.handle_resolver import OSINTHandleResolver
from news_aggregator_agent.deep_dive.profiler_engine import AutonomousPersonalityProfiler
from news_aggregator_agent.graph.storage import StorageManager
from news_aggregator_agent.graph.bitemporal_graph import BiTemporalKnowledgeGraph


def test_scout_depth_evaluation_and_pivots():
    scout = DeepDiveScout()
    
    text = (
        "The Ministry of Home Affairs has issued a new gazette notification regarding FCRA compliance amendments. "
        "Union Home Secretary addressed reporters during the parliament session, stating that 'all non-governmental "
        "organizations must adhere to strict foreign contribution audit rules.' The High Court had earlier stayed "
        "enforcement following an affidavit filed by civil rights groups."
    )
    title = "MHA issues strict gazette notification on FCRA compliance amendments"
    
    # 1. Depth score
    score = scout.evaluate_story_depth(text, title)
    assert score >= 0.40, f"Expected high depth score for policy/legal text, got {score}"

    # 2. Pivot generation (fallback or LLM)
    cluster = StoryCluster(
        cluster_id="clust_test_1",
        canonical_article_id="art_1",
        canonical_title=title,
        canonical_url="https://example.com/fcra-news",
        canonical_domain="example.com"
    )
    pivots = asyncio.run(scout.generate_investigative_pivots(cluster, text))
    assert len(pivots) >= 2, "Expected at least 2 investigative query pivots"
    assert any("fcra" in p.lower() or "gazette" in p.lower() or "notification" in p.lower() for p in pivots)


def test_deep_entity_role_extractor_heuristics():
    extractor = DeepEntityRoleExtractor()
    
    text = (
        "Prime Minister Narendra Modi and General Secretary Vinod Tawde held a strategic meeting at the Bharatiya Janata Party "
        "headquarters in New Delhi, India. The leaders discussed regional policy reforms in Uttar Pradesh."
    )
    title = "BJP holds high-level strategy meeting in New Delhi"
    
    res = asyncio.run(extractor.extract_deep_actors(text, title))
    assert "persons" in res
    assert "organizations" in res
    assert len(res["persons"]) >= 1

    person_names = [p["name"] for p in res["persons"]]
    assert any("Narendra Modi" in n or "Vinod Tawde" in n for n in person_names)

    # Check that organizations contain BJP
    org_names = [o["name"] for o in res["organizations"]]
    assert any("Bharatiya Janata Party" in o or "BJP" in o for o in org_names)


def test_email_finder_personal_vs_corporate():
    text = (
        "For media inquiries, contact press@mha.gov.in or media@bjp.org. "
        "The personal representative can be reached at spokesperson.personal@gmail.com. "
        "Please ignore test@example.com and image.png@2x."
    )
    
    contacts = EmailFinder.extract_emails_from_text(
        text=text,
        entity_id="entity://person/test_leader",
        entity_org="Bharatiya Janata Party"
    )
    
    emails = {c.value: c for c in contacts}
    assert "press@mha.gov.in" in emails
    assert emails["press@mha.gov.in"].scope == HandleScope.OFFICIAL
    assert emails["press@mha.gov.in"].is_verified_domain is True

    assert "spokesperson.personal@gmail.com" in emails
    assert emails["spokesperson.personal@gmail.com"].scope == HandleScope.PERSONAL


def test_platform_search_multi_platform_footprint():
    from news_aggregator_agent.osint_resolution.llm_profiler import LLMOSINTProfiler
    entity = CanonicalEntity(
        entity_id="entity://person/narendra_modi",
        canonical_slug="narendra_modi",
        canonical_name="Narendra Modi",
        entity_type=EntityType.PERSON,
        roles=["Prime Minister of India"],
        parent_organizations=["Government of India", "BJP"],
        aliases=["Modi"]
    )
    
    profiler = LLMOSINTProfiler()
    candidates, monikers = asyncio.run(profiler.discover_social_footprint(entity))
    assert len(candidates) >= 1
    
    platforms = {c["platform"] for c in candidates}
    assert any(p in platforms for p in ["x", "instagram", "youtube", "facebook"])

    # Check in-text extraction
    sample_text = "Follow updates on X @narendramodi or official Instagram @narendramodi."
    in_text = PlatformSearchEngine.extract_handles_from_text(sample_text, entity)
    assert len(in_text) >= 1
    assert any(h["handle_name"].lower() == "narendramodi" for h in in_text)


def test_handle_resolver_personal_corporate_classification(tmp_path: Path):
    resolver = OSINTHandleResolver()
    
    entity = CanonicalEntity(
        entity_id="entity://person/himanta_biswa_sarma",
        canonical_slug="himanta_biswa_sarma",
        canonical_name="Himanta Biswa Sarma",
        entity_type=EntityType.PERSON,
        roles=["Chief Minister"],
        parent_organizations=["Assam Government", "BJP"],
        aliases=["HBS", "Himanta"]
    )
    
    article_text = (
        "Follow official updates on X @himantabiswa or official bureau contact press@assam.gov.in. "
        "Chief Minister Himanta Biswa Sarma spoke in Guwahati."
    )
    
    handles, contacts = asyncio.run(resolver.resolve_entity_handles(
        entity=entity,
        article_text=article_text,
        auto_generate_footprint=True
    ))
    
    assert len(handles) >= 1
    assert any(h.handle_name.lower() == "himantabiswa" for h in handles)
    assert len(contacts) >= 1
    assert any(c.value == "press@assam.gov.in" for c in contacts)


def test_profiler_engine_deep_dive_flow(tmp_path: Path):
    db_file = tmp_path / "test_deep_news.db"
    storage = StorageManager(db_path=db_file)
    graph = BiTemporalKnowledgeGraph()
    profiler = AutonomousPersonalityProfiler(storage=storage, graph=graph)
    
    # 1. Setup mock cluster in storage
    cluster_id = "test_cluster_fcra_01"
    art = ProcessedArticle(
        article_id="art_mock_1",
        url="https://thehindu.com/news/national/fcra-rules-update",
        title="FCRA rules update: Ministry issues new directives",
        source_name="The Hindu",
        source_domain="thehindu.com",
        published_at=datetime.now(timezone.utc),
        published_iso="2026-08-18T10:00:00Z",
        body_text=(
            "The Union Home Minister Amit Shah and Secretary held a press conference regarding FCRA compliance for NGOs. "
            "Amit Shah stated that national transparency standards must be preserved across New Delhi and Mumbai. "
            "Statements were posted on X @AmitShah and queries sent to press@mha.gov.in."
        ),
        word_count=55,
        cluster_id=cluster_id
    )
    storage.save_article(art)
    
    cluster = StoryCluster(
        cluster_id=cluster_id,
        canonical_article_id="art_mock_1",
        canonical_title=art.title,
        canonical_url=art.url,
        canonical_domain=art.source_domain,
        citation_weight=1,
        article_ids=[art.article_id],
        source_domains=[art.source_domain]
    )
    storage.save_cluster(cluster)
    
    # 2. Run deep dive
    report = asyncio.run(profiler.deep_dive_cluster(cluster_id))
    assert report["status"] == "success"
    assert report["cluster_id"] == cluster_id
    assert len(report["expansion_queries"]) >= 1

    # 3. Verify entities and dossiers persisted in SQLite
    entities = storage.get_all_entities()
    assert len(entities) >= 1
    
    person = next((e for e in entities if "Amit Shah" in e.canonical_name or "Shah" in e.canonical_name), None)
    if person:
        dossier = storage.get_entity_dossier(person.entity_id)
        assert dossier is not None
        assert "entity" in dossier
        assert "handles" in dossier
        assert len(dossier["handles"]) >= 1
