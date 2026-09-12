"""
Tests for Confidence-Gated Human-in-the-Loop Workflow, Conflict Detection, and Negative Constraints.
"""

import pytest
from news_aggregator_agent.hitl.confidence_gate import ConfidenceGate
from news_aggregator_agent.hitl.feedback_manager import FeedbackManager
from news_aggregator_agent.hitl.review_queue import ReviewQueueManager
from news_aggregator_agent.models.entity import EntityLinkResult, EntityType, CandidateEntity
from news_aggregator_agent.models.hitl import ReviewStatus


def test_confidence_gate_routing_bands():
    gate = ConfidenceGate(auto_commit_threshold=0.90, review_queue_threshold=0.65)

    # 1. High score -> Auto-commit
    res_high = EntityLinkResult(
        mention_id="m_high",
        mention_text="Joe Biden",
        linked_entity_id="entity://wikidata/Q6279",
        canonical_name="Joe Biden",
        entity_type=EntityType.PERSON,
        qid="Q6279",
        confidence_score=0.96,
        stage_resolved="STAGE2_RERANK"
    )
    action_high, item_high = gate.route_entity_link(res_high, "President Joe Biden in DC", "https://reuters.com")
    assert action_high == "AUTO_COMMIT"
    assert item_high is None

    # 2. Ambiguous score -> Review Queue
    res_ambiguous = EntityLinkResult(
        mention_id="m_mid",
        mention_text="Dr. Smith",
        linked_entity_id="entity://wikidata/Q999",
        canonical_name="John Smith",
        entity_type=EntityType.PERSON,
        qid="Q999",
        confidence_score=0.78,
        stage_resolved="STAGE2_RERANK",
        candidates_considered=[
            CandidateEntity(
                qid="Q999",
                canonical_name="John Smith",
                description="British researcher based in London.",
                entity_type=EntityType.PERSON,
                score=0.78
            )
        ]
    )
    action_mid, item_mid = gate.route_entity_link(res_ambiguous, "Dr. Smith presented new laboratory findings in Tokyo.", "https://news.com")
    assert action_mid == "REVIEW_QUEUE"
    assert item_mid is not None
    assert item_mid.confidence_score == 0.78
    assert item_mid.status == ReviewStatus.PENDING

    # Check conflict detection flagged London vs Tokyo
    assert len(item_mid.flagged_conflicts) >= 1
    assert item_mid.flagged_conflicts[0].field_name == "location_context"

    # 3. Low score -> Discard
    res_low = EntityLinkResult(
        mention_id="m_low",
        mention_text="Unknown Entity",
        linked_entity_id="entity://person/unknown",
        canonical_name="Unknown Entity",
        entity_type=EntityType.MISC,
        confidence_score=0.45,
        stage_resolved="NIL_FALLBACK"
    )
    action_low, item_low = gate.route_entity_link(res_low, "Some noise text", "https://news.com")
    assert action_low == "DISCARD"
    assert item_low is None


def test_hitl_rejection_records_negative_constraint():
    fb = FeedbackManager()
    queue = ReviewQueueManager(feedback_manager=fb)
    gate = ConfidenceGate(auto_commit_threshold=0.90, review_queue_threshold=0.65)

    res_ambiguous = EntityLinkResult(
        mention_id="m_test",
        mention_text="Senator Smith",
        linked_entity_id="entity://wikidata/Q888",
        canonical_name="Bob Smith",
        entity_type=EntityType.PERSON,
        qid="Q888",
        confidence_score=0.72,
        stage_resolved="STAGE2_RERANK"
    )

    action, item = gate.route_entity_link(res_ambiguous, "Article snippet about Senator Smith", "https://test.com")
    assert item is not None

    queued_item = queue.add_review_item(item)
    assert queued_item.status == ReviewStatus.PENDING

    # Reviewer rejects item
    rejected_item = queue.reject_item(
        item_id=queued_item.item_id,
        reviewer_id="lead_analyst",
        reason="Wrong politician, different state."
    )

    assert rejected_item.status == ReviewStatus.REJECTED

    # Ensure negative constraint was persisted
    assert fb.is_constrained(queued_item.entity_id, queued_item.target_id) is True
    constraint = fb.get_constraint(queued_item.entity_id, queued_item.target_id)
    assert constraint.constraint_type == "sameAs_false"
    assert constraint.asserted_by == "lead_analyst"
