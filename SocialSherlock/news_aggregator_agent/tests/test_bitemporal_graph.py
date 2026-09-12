"""
Tests for Bi-Temporal Knowledge Graph and Exporters.
"""

import pytest
import tempfile
from pathlib import Path
from datetime import datetime, timezone, timedelta

from news_aggregator_agent.graph.bitemporal_graph import BiTemporalKnowledgeGraph
from news_aggregator_agent.graph.storage import StorageManager
from news_aggregator_agent.graph.exporter import GraphExporter
from news_aggregator_agent.models.entity import CanonicalEntity, EntityType
from news_aggregator_agent.models.handle import SocialHandle, PlatformType, VerificationMethod


def test_bitemporal_graph_and_historical_handles():
    graph = BiTemporalKnowledgeGraph()

    # Create entity
    entity = CanonicalEntity(
        entity_id="entity://person/politician_x",
        canonical_slug="politician_x",
        canonical_name="Politician X",
        entity_type=EntityType.PERSON,
        status="confirmed"
    )
    graph.add_entity(entity, source_url="https://news.com/article1")

    # 1. Historical handle active in 2020-2022
    hdl_old = SocialHandle(
        handle_id="hdl_old",
        entity_id=entity.entity_id,
        platform=PlatformType.TWITTER,
        handle_name="old_senate_handle",
        profile_url="https://twitter.com/old_senate_handle",
        verification_method=VerificationMethod.SCHEMA_ORG_JSONLD,
        confidence_score=1.0,
        status="confirmed",
        valid_from=datetime(2020, 1, 1, tzinfo=timezone.utc),
        valid_to=datetime(2022, 12, 31, tzinfo=timezone.utc),
        source_url="https://archive.org/senate"
    )
    graph.add_handle(hdl_old)

    # 2. Current active handle valid from 2023 onwards
    hdl_current = SocialHandle(
        handle_id="hdl_current",
        entity_id=entity.entity_id,
        platform=PlatformType.TWITTER,
        handle_name="current_senate_handle",
        profile_url="https://twitter.com/current_senate_handle",
        verification_method=VerificationMethod.REL_ME,
        confidence_score=1.0,
        status="confirmed",
        valid_from=datetime(2023, 1, 1, tzinfo=timezone.utc),
        valid_to=None,  # Still active
        source_url="https://senate.gov"
    )
    graph.add_handle(hdl_current)

    # Test point-in-time queries
    # Query current active handles (2026)
    active_handles = graph.get_entity_handles(entity.entity_id, active_only=True)
    assert len(active_handles) == 1
    assert active_handles[0].handle_name == "current_senate_handle"

    # Query historical state as of 2021
    as_of_2021 = datetime(2021, 6, 1, tzinfo=timezone.utc)
    handles_2021 = graph.get_entity_handles(entity.entity_id, active_only=True, as_of_date=as_of_2021)
    assert len(handles_2021) == 1
    assert handles_2021[0].handle_name == "old_senate_handle"


def test_graph_exporter_formats():
    graph = BiTemporalKnowledgeGraph()

    entity = CanonicalEntity(
        entity_id="entity://org/openai",
        canonical_slug="openai",
        canonical_name="OpenAI",
        entity_type=EntityType.ORG,
        qid="Q115002933",
        status="confirmed"
    )
    graph.add_entity(entity)

    # Cytoscape export
    cy = GraphExporter.to_cytoscape_json(graph)
    assert "nodes" in cy and "edges" in cy
    assert len(cy["nodes"]) == 1
    assert cy["nodes"][0]["data"]["label"] == "OpenAI"

    # D3 export
    d3 = GraphExporter.to_d3_json(graph)
    assert "nodes" in d3 and "links" in d3

    # Cypher statements
    cypher = GraphExporter.to_cypher_statements(graph)
    assert len(cypher) >= 1
    assert "MERGE (e:Entity" in cypher[0]


def test_sqlite_storage_manager():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_file = Path(tmpdir) / "test_graph.db"
        storage = StorageManager(db_path=db_file)

        entity = CanonicalEntity(
            entity_id="entity://person/test_user",
            canonical_slug="test_user",
            canonical_name="Test User",
            entity_type=EntityType.PERSON,
            status="confirmed"
        )
        storage.save_entity(entity)

        all_ents = storage.get_all_entities()
        assert len(all_ents) == 1
        assert all_ents[0].canonical_name == "Test User"
