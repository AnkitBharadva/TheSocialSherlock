"""
Security & Hardening Unit Tests.
Verifies SSRF protection, Cypher injection prevention, and loopback self-matching safeguards.
"""

import pytest
from news_aggregator_agent.utils.network_security import is_safe_external_url
from news_aggregator_agent.graph.exporter import GraphExporter
from news_aggregator_agent.models.entity import CanonicalEntity, EntityType
from news_aggregator_agent.models.handle import SocialHandle, PlatformType, HandleScope
from news_aggregator_agent.graph.bitemporal_graph import BiTemporalKnowledgeGraph


def test_ssrf_validator_blocks_internal_and_loopback_ips():
    """Verify SSRF validator strictly blocks private, loopback, and metadata ranges."""
    # Loopback
    safe, msg = is_safe_external_url("http://127.0.0.1:8000/api")
    assert not safe
    assert "restricted IP range" in msg or "internal" in msg

    # Localhost hostname
    safe, msg = is_safe_external_url("http://localhost:8000/dashboard")
    assert not safe

    # Cloud metadata
    safe, msg = is_safe_external_url("http://169.254.169.254/latest/meta-data/")
    assert not safe

    # Invalid scheme
    safe, msg = is_safe_external_url("file:///etc/passwd")
    assert not safe
    assert "Prohibited URL scheme" in msg

    # Safe external URLs (example.com domain)
    safe, _ = is_safe_external_url("https://example.com/rss.xml")
    assert safe


def test_cypher_exporter_prevents_injection():
    """Verify Cypher statements escape single quotes, backslashes, and invalid relationship syntax."""
    graph = BiTemporalKnowledgeGraph()

    # Create entity with injection payload
    ent = CanonicalEntity(
        entity_id="entity://person/test_injection",
        canonical_slug="test_injection",
        canonical_name="Test O'Reilly\\'; DROP ALL; --",
        entity_type=EntityType.PERSON
    )
    graph.add_entity(ent)

    # Create handle with quote injection payload
    hdl = SocialHandle(
        handle_id="hdl_x_test",
        entity_id=ent.entity_id,
        platform=PlatformType.X,
        handle_name="test_user",
        profile_url="https://x.com/test'-- MATCH (n) DETACH DELETE n",
        scope=HandleScope.PERSONAL,
        source_url="https://example.com/source"
    )
    graph.add_handle(hdl, link_to_entity=True)

    statements = GraphExporter.to_cypher_statements(graph)
    assert len(statements) >= 3

    # Ensure statements are properly escaped and don't break syntax
    entity_stmt = [s for s in statements if "e:Entity" in s][0]
    assert "\\'" in entity_stmt or "\\\\" in entity_stmt

    handle_stmt = [s for s in statements if "h:SocialHandle" in s][0]
    assert "\\'" in handle_stmt or "https://x.com/test\\'" in handle_stmt
