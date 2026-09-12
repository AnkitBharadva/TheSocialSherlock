"""
Deep Bug Audit & Stress Test Suite for Trinetra Codebase.
Tests every module, class, method, API endpoint, CLI command, and edge case.
"""

import sys
import os
import json
import asyncio
import tempfile
import traceback
from pathlib import Path
from datetime import datetime, timezone, timedelta

# Ensure python path includes project root
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

errors = []
warnings = []
passes = []

def record_pass(test_name):
    passes.append(test_name)
    print(f"  [PASS] {test_name}")

def record_fail(test_name, err):
    errors.append((test_name, str(err), traceback.format_exc()))
    print(f"  [FAIL] {test_name}: {err}")

def record_warn(test_name, msg):
    warnings.append((test_name, msg))
    print(f"  [WARN] {test_name}: {msg}")

print("=" * 80)
print("TRINETRA COMPREHENSIVE SELF-AUDIT & STRESS TESTING")
print("=" * 80)

# ==============================================================================
# 1. TEST MODELS & SERIALIZATION
# ==============================================================================
print("\n--- 1. Testing Models & Serialization ---")

from news_aggregator_agent.models.entity import CanonicalEntity, EntityType, EntityMention, EntityLinkResult
from news_aggregator_agent.models.handle import SocialHandle, PlatformType, HandleScope, VerificationMethod, ContactPoint, HandleConfidenceScore
from news_aggregator_agent.models.article import ProcessedArticle, StoryCluster
from news_aggregator_agent.models.graph import BiTemporalEdge, KnowledgeGraphNode
from news_aggregator_agent.models.hitl import HITLReviewItem, ReviewItemType, ReviewStatus, FlaggedConflict, NegativeConstraint, AuditLogEntry

try:
    # 1.1 EntityType enum missing fallback
    assert EntityType("PERSON") == EntityType.PERSON
    assert EntityType("person") == EntityType.PERSON
    assert EntityType("NON_EXISTENT_TYPE_XYZ") == EntityType.MISC
    record_pass("EntityType case-insensitivity & fallback")
except Exception as e:
    record_fail("EntityType case-insensitivity & fallback", e)

try:
    # 1.2 Entity slugify edge cases
    assert CanonicalEntity.slugify("Narendra Modi") == "narendra_modi"
    assert CanonicalEntity.slugify("Dr. S. Jaishankar") == "dr_s_jaishankar"
    slug_punct = CanonicalEntity.slugify("$$$ @@@ !!!")
    assert len(slug_punct) > 0 and slug_punct.startswith("ent_")
    record_pass("CanonicalEntity.slugify edge cases (punctuation fallback)")
except Exception as e:
    record_fail("CanonicalEntity.slugify edge cases", e)

try:
    # 1.3 ContactPoint property & model_dump
    cp = ContactPoint(
        contact_id="cnt_123",
        entity_id="entity://person/test",
        value="press@gov.in",
        scope=HandleScope.OFFICIAL
    )
    assert cp.email == "press@gov.in"
    d = cp.model_dump()
    assert d.get("email") == "press@gov.in"
    assert d.get("value") == "press@gov.in"
    record_pass("ContactPoint email property & model_dump serialization")
except Exception as e:
    record_fail("ContactPoint email property & model_dump serialization", e)

try:
    # 1.4 SocialHandle generate_id with str vs PlatformType
    h_id1 = SocialHandle.generate_id("entity://person/test", PlatformType.TWITTER, "testuser")
    h_id2 = SocialHandle.generate_id("entity://person/test", "twitter", "testuser")
    assert h_id1 == h_id2
    record_pass("SocialHandle.generate_id with PlatformType enum and str")
except Exception as e:
    record_fail("SocialHandle.generate_id with PlatformType enum and str", e)

try:
    # 1.5 HandleConfidenceScore fields
    score = HandleConfidenceScore(
        s_bio=0.8,
        s_handle=0.9,
        s_network=0.5,
        s_topic=0.7,
        composite_score=0.75,
        topic_similarity_ratio=0.7
    )
    assert score.topic_similarity_ratio == 0.7
    record_pass("HandleConfidenceScore topic_similarity_ratio field")
except Exception as e:
    record_fail("HandleConfidenceScore topic_similarity_ratio field", e)


# ==============================================================================
# 2. TEST SQLITE STORAGE & DATA INTEGRITY
# ==============================================================================
print("\n--- 2. Testing SQLite Storage & Data Integrity ---")

from news_aggregator_agent.graph.storage import StorageManager

with tempfile.TemporaryDirectory() as tmpdir:
    db_path = Path(tmpdir) / "test_audit.db"
    storage = StorageManager(db_path=db_path)

    try:
        # 2.1 Full CanonicalEntity save and load
        now = datetime.now(timezone.utc)
        ent = CanonicalEntity(
            entity_id="entity://person/narendra_modi",
            canonical_slug="narendra_modi",
            canonical_name="Narendra Modi",
            entity_type=EntityType.PERSON,
            qid="Q1058",
            aliases=["Modi", "NaMo"],
            bio_summary="Prime Minister of India",
            status="confirmed",
            confidence_score=0.99,
            social_handles=["twitter:@narendramodi (personal)"],
            roles=["Prime Minister"],
            parent_organizations=["Government of India", "BJP"],
            contact_emails=[{"email": "pm@gov.in", "scope": "official"}],
            jurisdiction_regions=["India", "New Delhi"],
            stances_and_actions=[{"topic": "Digital India", "action": "Inaugurated tech hub"}],
            locations=["Varanasi", "Gujarat"],
            affiliations=["BJP", "RSS"],
            co_occurring_actors=["Amit Shah", "Rajnath Singh"],
            source_articles=["https://thehindu.com/modi-speech"],
            metadata={"priority": "high"},
            created_at=now,
            updated_at=now
        )
        storage.save_entity(ent)

        loaded_ent = storage.get_entity_by_id("entity://person/narendra_modi")
        assert loaded_ent is not None
        assert loaded_ent.canonical_name == "Narendra Modi"
        assert loaded_ent.roles == ["Prime Minister"]
        assert loaded_ent.parent_organizations == ["Government of India", "BJP"]
        assert loaded_ent.contact_emails == [{"email": "pm@gov.in", "scope": "official"}]
        assert loaded_ent.jurisdiction_regions == ["India", "New Delhi"]
        assert loaded_ent.stances_and_actions == [{"topic": "Digital India", "action": "Inaugurated tech hub"}]
        assert loaded_ent.locations == ["Varanasi", "Gujarat"]
        assert loaded_ent.affiliations == ["BJP", "RSS"]
        assert loaded_ent.co_occurring_actors == ["Amit Shah", "Rajnath Singh"]
        assert loaded_ent.source_articles == ["https://thehindu.com/modi-speech"]
        assert loaded_ent.metadata == {"priority": "high"}
        record_pass("StorageManager full CanonicalEntity 22-column save/load roundtrip")
    except Exception as e:
        record_fail("StorageManager full CanonicalEntity 22-column save/load roundtrip", e)

    try:
        # 2.2 Story Cluster save and load
        cluster = StoryCluster(
            cluster_id="cluster_audit_01",
            canonical_article_id="art_01",
            canonical_title="PM inaugurates AI summit",
            canonical_url="https://thehindu.com/ai-summit",
            canonical_domain="thehindu.com",
            citation_weight=3,
            article_ids=["art_01", "art_02", "art_03"],
            source_domains=["thehindu.com", "timesofindia.indiatimes.com", "ndtv.com"],
            summary="Global AI summit in Delhi"
        )
        storage.save_cluster(cluster)
        loaded_c = storage.get_cluster_by_id("cluster_audit_01")
        assert loaded_c is not None
        assert loaded_c["citation_weight"] == 3
        assert len(loaded_c["article_ids"]) == 3
        record_pass("StorageManager StoryCluster save/load roundtrip")
    except Exception as e:
        record_fail("StorageManager StoryCluster save/load roundtrip", e)

    try:
        # 2.3 BiTemporalEdge save and load
        edge = BiTemporalEdge(
            edge_id="edge_01",
            source_id="entity://person/narendra_modi",
            target_id="cluster_audit_01",
            relation_type="MENTIONED_IN",
            source_url="https://thehindu.com/ai-summit",
            confidence_score=0.95
        )
        storage.save_edge(edge)
        edges = storage.get_edges_for_entity("entity://person/narendra_modi")
        assert len(edges) == 1
        assert edges[0]["relation_type"] == "MENTIONED_IN"
        record_pass("StorageManager BiTemporalEdge save/load roundtrip")
    except Exception as e:
        record_fail("StorageManager BiTemporalEdge save/load roundtrip", e)

    try:
        # 2.4 SocialHandle save and load
        hdl = SocialHandle(
            handle_id=SocialHandle.generate_id("entity://person/narendra_modi", PlatformType.TWITTER, "narendramodi"),
            entity_id="entity://person/narendra_modi",
            platform=PlatformType.TWITTER,
            handle_name="narendramodi",
            profile_url="https://twitter.com/narendramodi",
            scope=HandleScope.PERSONAL,
            confidence_score=0.98,
            status="confirmed",
            source_url="https://thehindu.com/ai-summit"
        )
        storage.save_handle(hdl)
        handles = storage.get_handles_for_entity("entity://person/narendra_modi")
        assert len(handles) == 1
        assert handles[0]["handle_name"] == "narendramodi"
        assert handles[0]["scope"] == "personal"
        record_pass("StorageManager SocialHandle save/load roundtrip")
    except Exception as e:
        record_fail("StorageManager SocialHandle save/load roundtrip", e)

    try:
        # 2.5 get_entity_dossier linked cluster match
        dossier = storage.get_entity_dossier("entity://person/narendra_modi")
        assert dossier is not None
        assert len(dossier["handles"]) == 1
        assert len(dossier["connected_edges"]) == 1
        assert len(dossier["linked_clusters"]) == 1
        assert dossier["linked_clusters"][0]["cluster_id"] == "cluster_audit_01"
        record_pass("StorageManager get_entity_dossier with MENTIONED_IN cluster linkage")
    except Exception as e:
        record_fail("StorageManager get_entity_dossier with MENTIONED_IN cluster linkage", e)

    try:
        # 2.6 Audit log save and query
        audit_entry = AuditLogEntry.create(
            action="TEST_ACTION",
            actor="audit_tester",
            entity_id="entity://person/narendra_modi",
            details={"test": "ok"}
        )
        storage.log_audit(audit_entry)
        audit_logs = storage.get_audit_logs(limit=10)
        assert len(audit_logs) >= 1
        assert audit_logs[0]["action"] == "TEST_ACTION"
        record_pass("StorageManager audit log persistence and retrieval")
    except Exception as e:
        record_fail("StorageManager audit log persistence and retrieval", e)


# ==============================================================================
# 3. TEST GRAPH ENGINE & REHYDRATION
# ==============================================================================
print("\n--- 3. Testing Knowledge Graph Engine & Startup Rehydration ---")

from news_aggregator_agent.graph.bitemporal_graph import BiTemporalKnowledgeGraph
from news_aggregator_agent.pipeline import NewsAggregatorAgent

with tempfile.TemporaryDirectory() as tmpdir:
    db_path = Path(tmpdir) / "test_rehydration.db"
    storage1 = StorageManager(db_path=db_path)
    kg1 = BiTemporalKnowledgeGraph()

    # Add entity, handle, cluster, edge
    ent = CanonicalEntity(
        entity_id="entity://person/test_rehydration",
        canonical_slug="test_rehydration",
        canonical_name="Test Rehydration",
        entity_type=EntityType.PERSON
    )
    storage1.save_entity(ent)
    kg1.add_entity(ent)

    cluster = StoryCluster(
        cluster_id="cluster_rehydration_01",
        canonical_article_id="art_r01",
        canonical_title="Test Cluster",
        canonical_url="https://example.com/r01",
        canonical_domain="example.com",
        citation_weight=2,
        article_ids=["art_r01", "art_r02"]
    )
    storage1.save_cluster(cluster)
    kg1.add_story_cluster(cluster)

    hdl = SocialHandle(
        handle_id=SocialHandle.generate_id(ent.entity_id, PlatformType.X, "test_rehyd"),
        entity_id=ent.entity_id,
        platform=PlatformType.X,
        handle_name="test_rehyd",
        profile_url="https://x.com/test_rehyd",
        source_url="https://example.com/r01"
    )
    storage1.save_handle(hdl)
    kg1.add_handle(hdl, link_to_entity=True)

    edge = kg1.link_entity_to_story(ent.entity_id, cluster.cluster_id, source_url="https://example.com/r01")
    storage1.save_edge(edge)

    # Initialize a second agent using same DB
    from news_aggregator_agent.config import config
    old_db = config.graph.db_path
    try:
        config.graph.db_path = db_path
        agent2 = NewsAggregatorAgent()
        
        # Verify that agent2's in-memory graph rehydrated entities, handles, clusters, edges!
        g2 = agent2.knowledge_graph.nx_graph
        assert ent.entity_id in agent2.knowledge_graph.entities
        assert hdl.handle_id in agent2.knowledge_graph.handles
        assert cluster.cluster_id in agent2.knowledge_graph.clusters
        assert g2.number_of_nodes() >= 3  # entity, handle, cluster
        assert g2.number_of_edges() >= 2  # HAS_HANDLE, MENTIONED_IN
        record_pass("NewsAggregatorAgent._load_stored_graph full rehydration on startup")
    except Exception as e:
        record_fail("NewsAggregatorAgent._load_stored_graph full rehydration on startup", e)
    finally:
        config.graph.db_path = old_db


# ==============================================================================
# 4. TEST OSINT & EMAIL RESOLUTION EDGE CASES
# ==============================================================================
print("\n--- 4. Testing OSINT Resolution & Email Finding Edge Cases ---")

from news_aggregator_agent.osint_resolution.email_finder import EmailFinder
from news_aggregator_agent.osint_resolution.platform_search import PlatformSearchEngine
from news_aggregator_agent.osint_resolution.handle_resolver import OSINTHandleResolver

try:
    # 4.1 Email regex edge cases
    test_text = (
        "Contact press desk at press@mea.gov.in or personal email diplomat.official+work@gmail.com. "
        "Also test image.png@2x and user@corporate.defence.gov.uk and invalid|user@domain.com."
    )
    emails = EmailFinder.extract_emails_from_text(test_text, "entity://person/test", entity_org="Ministry of External Affairs")
    
    extracted_vals = [e.value for e in emails]
    assert "press@mea.gov.in" in extracted_vals
    assert "diplomat.official+work@gmail.com" in extracted_vals
    assert "user@corporate.defence.gov.uk" in extracted_vals
    assert "image.png@2x" not in extracted_vals
    assert not any("|" in e.value for e in emails)

    # Check scopes
    mea_email = next(e for e in emails if e.value == "press@mea.gov.in")
    assert mea_email.scope == HandleScope.OFFICIAL
    assert mea_email.is_verified_domain is True

    gmail_email = next(e for e in emails if "gmail.com" in e.value)
    assert gmail_email.scope == HandleScope.PERSONAL
    record_pass("EmailFinder regex sanitization, TLD classification, and scope detection")
except Exception as e:
    record_fail("EmailFinder regex sanitization, TLD classification, and scope detection", e)

try:
    # 4.2 Platform Search Regex
    platform_text = (
        "Follow on X @rajnathsingh or telegram t.me/rajnathsinghbjp. "
        "Also see linkedin linkedin.com/in/rajnath-singh and YouTube youtube.com/@rajnathsingh."
    )
    ent_test = CanonicalEntity(
        entity_id="entity://person/rajnath_singh",
        canonical_slug="rajnath_singh",
        canonical_name="Rajnath Singh",
        entity_type=EntityType.PERSON,
        roles=["Defence Minister"],
        parent_organizations=["Ministry of Defence"]
    )
    handles = PlatformSearchEngine.extract_handles_from_text(platform_text, ent_test)
    platforms_found = {h["platform"] for h in handles}
    assert "x" in platforms_found
    assert "telegram" in platforms_found
    assert "linkedin" in platforms_found
    assert "youtube" in platforms_found
    record_pass("PlatformSearchEngine multi-platform in-text handle extraction")
except Exception as e:
    record_fail("PlatformSearchEngine multi-platform in-text handle extraction", e)

try:
    # 4.3 Handle Resolver with candidate footprint
    resolver = OSINTHandleResolver()
    h_list, c_list = asyncio.run(resolver.resolve_entity_handles(
        entity=ent_test,
        article_text=platform_text,
        auto_generate_footprint=True
    ))
    assert len(h_list) >= 1
    assert len(c_list) >= 0
    # Make sure all returned handles have confidence status 'confirmed' or 'pending_review'
    assert all(h.status in {"confirmed", "pending_review"} for h in h_list)
    record_pass("OSINTHandleResolver end-to-end resolution without discarded leaks")
except Exception as e:
    record_fail("OSINTHandleResolver end-to-end resolution without discarded leaks", e)


# ==============================================================================
# 5. TEST DEEP DIVE SCOUT & EXTRACTOR
# ==============================================================================
print("\n--- 5. Testing Deep Dive Scout & Extractor ---")

from news_aggregator_agent.deep_dive.scout_agent import DeepDiveScout
from news_aggregator_agent.deep_dive.deep_extractor import DeepEntityRoleExtractor

try:
    scout = DeepDiveScout()
    # 5.1 Heuristic pivot generation on extreme headlines
    pivots1 = scout._generate_heuristic_pivots("Who & Why?", "Some text here")
    assert len(pivots1) == 4
    assert not any(p.startswith(" ") for p in pivots1)

    pivots2 = scout._generate_heuristic_pivots("Supreme Court issues notice on Electoral Bonds scheme", "Long body text...")
    assert len(pivots2) == 4
    record_pass("DeepDiveScout heuristic pivot generation on short & normal titles")
except Exception as e:
    record_fail("DeepDiveScout heuristic pivot generation on short & normal titles", e)

try:
    extractor = DeepEntityRoleExtractor()
    # 5.2 Heuristic actor extraction with single-word name after title
    sample_text = (
        "Prime Minister Modi addressed the nation today. "
        "President Biden also released a statement regarding bilateral trade with India. "
        "Chief Minister Himanta Biswa Sarma announced new educational initiatives in Guwahati."
    )
    result = extractor._extract_heuristics(sample_text, "National Policy Update")
    persons = result.get("persons", [])
    person_names = [p["name"] for p in persons]
    assert "Modi" in person_names or any("Modi" in n for n in person_names)
    assert "Biden" in person_names or any("Biden" in n for n in person_names)
    assert any("Himanta" in n for n in person_names)
    record_pass("DeepEntityRoleExtractor role pattern matching with single/multi-word names")
except Exception as e:
    record_fail("DeepEntityRoleExtractor role pattern matching with single/multi-word names", e)


# ==============================================================================
# 6. TEST FASTAPI REST API (TestClient)
# ==============================================================================
print("\n--- 6. Testing FastAPI Endpoints ---")

from fastapi.testclient import TestClient
from news_aggregator_agent.api import app

client = TestClient(app)

try:
    # 6.1 Root and Dashboard HTML
    r = client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    record_pass("GET / serves dashboard HTML")
except Exception as e:
    record_fail("GET / serves dashboard HTML", e)

try:
    # 6.2 Data access endpoints
    r_ent = client.get("/api/entities")
    assert r_ent.status_code == 200
    assert isinstance(r_ent.json(), list)

    r_art = client.get("/api/articles?limit=10")
    assert r_art.status_code == 200
    assert isinstance(r_art.json(), list)

    r_cls = client.get("/api/clusters")
    assert r_cls.status_code == 200
    assert isinstance(r_cls.json(), list)

    r_hdl = client.get("/api/handles")
    assert r_hdl.status_code == 200
    assert isinstance(r_hdl.json(), list)

    r_edg = client.get("/api/edges")
    assert r_edg.status_code == 200
    assert isinstance(r_edg.json(), list)

    r_sta = client.get("/api/db/stats")
    assert r_sta.status_code == 200
    assert "entities" in r_sta.json()

    r_aud = client.get("/api/audit?limit=10")
    assert r_aud.status_code == 200
    assert isinstance(r_aud.json(), list)

    r_cy = client.get("/api/graph/cytoscape")
    assert r_cy.status_code == 200
    assert "nodes" in r_cy.json()
    assert "edges" in r_cy.json()

    record_pass("GET /api/* standard data retrieval endpoints")
except Exception as e:
    record_fail("GET /api/* standard data retrieval endpoints", e)

try:
    # 6.3 Slash-containing URI path parameter for dossier
    test_ent_uri = "entity://person/narendra_modi"
    r_dos = client.get(f"/api/entities/{test_ent_uri}/dossier")
    assert r_dos.status_code in {200, 404}  # 404 if not in current global DB, but MUST NOT be 422 or route error
    
    # Also test non-existent entity
    r_dos_404 = client.get("/api/entities/entity://person/non_existent_random_xyz/dossier")
    assert r_dos_404.status_code == 404
    record_pass("GET /api/entities/{entity_id:path}/dossier slash URI routing")
except Exception as e:
    record_fail("GET /api/entities/{entity_id:path}/dossier slash URI routing", e)

try:
    # 6.4 HITL Review Decision invalid request
    r_bad_dec = client.post("/api/hitl/review", json={
        "item_id": "non_existent_item",
        "decision": "invalid_decision"
    })
    assert r_bad_dec.status_code in {400, 422}
    record_pass("POST /api/hitl/review invalid decision validation")
except Exception as e:
    record_fail("POST /api/hitl/review invalid decision validation", e)


# ==============================================================================
# 7. TEST CLI SUBCOMMANDS
# ==============================================================================
print("\n--- 7. Testing CLI Subcommands ---")

import subprocess

def run_cli_cmd(subcmd_args):
    cmd = [sys.executable, "-m", "news_aggregator_agent.cli"] + subcmd_args
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=str(project_root))
    return proc

try:
    # 7.1 Help command
    res = run_cli_cmd(["--help"])
    assert res.returncode == 0
    assert "discover" in res.stdout
    assert "clusters" in res.stdout
    assert "entities" in res.stdout
    assert "hitl" in res.stdout
    assert "graph" in res.stdout
    assert "deepdive" in res.stdout
    record_pass("CLI --help subcommand listing")
except Exception as e:
    record_fail("CLI --help subcommand listing", e)

try:
    # 7.2 CLI clusters
    res = run_cli_cmd(["clusters"])
    assert res.returncode == 0
    assert "Active Story Clusters" in res.stdout
    record_pass("CLI clusters execution")
except Exception as e:
    record_fail("CLI clusters execution", e)

try:
    # 7.3 CLI entities
    res = run_cli_cmd(["entities"])
    assert res.returncode == 0
    assert "Canonical Knowledge Graph Entities" in res.stdout
    record_pass("CLI entities execution")
except Exception as e:
    record_fail("CLI entities execution", e)

try:
    # 7.4 CLI hitl list
    res = run_cli_cmd(["hitl", "--action", "list"])
    assert res.returncode == 0
    assert "HITL Review Queue" in res.stdout
    record_pass("CLI hitl --action list execution")
except Exception as e:
    record_fail("CLI hitl --action list execution", e)

try:
    # 7.5 CLI graph summary
    res = run_cli_cmd(["graph", "--format", "summary"])
    assert res.returncode == 0
    assert "Knowledge Graph Summary" in res.stdout
    record_pass("CLI graph --format summary execution")
except Exception as e:
    record_fail("CLI graph --format summary execution", e)

try:
    # 7.6 CLI deepdive help
    res = run_cli_cmd(["deepdive", "--help"])
    assert res.returncode == 0
    assert "--cluster-id" in res.stdout
    assert "--entity-id" in res.stdout
    record_pass("CLI deepdive --help execution")
except Exception as e:
    record_fail("CLI deepdive --help execution", e)


# ==============================================================================
# AUDIT SUMMARY & PYTEST ENTRYPOINT
# ==============================================================================
def test_comprehensive_audit_suite():
    """Pytest entrypoint to ensure all 27 audit assertions passed."""
    assert len(errors) == 0, f"Audit test failures: {errors}"
    assert len(passes) >= 25, f"Expected at least 25 passing assertions, got {len(passes)}"


if __name__ == "__main__":
    print("\n" + "=" * 80)
    print(f"AUDIT SUMMARY: {len(passes)} Passed, {len(warnings)} Warnings, {len(errors)} Failed")
    print("=" * 80)

    if errors:
        print("\nFAILURES:")
        for name, err, tb in errors:
            print(f"\n[FAIL] {name}: {err}")
            print(tb)
        sys.exit(1)
    else:
        print("\nALL STRESS & INTEGRATION AUDIT TESTS PASSED CLEANLY!")
        sys.exit(0)
