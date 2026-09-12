"""
NIL Detection and Deterministic Fallback Engine.
Handles emerging or unlinked entities with confidence thresholding and canonical slugification.
"""

from __future__ import annotations
import re
import logging
from typing import Optional, Tuple

from news_aggregator_agent.config import config
from news_aggregator_agent.models.entity import EntityType, EntityMention, CandidateEntity, CanonicalEntity

logger = logging.getLogger(__name__)


class NILDetector:
    """
    Detects when no knowledge base candidate satisfies the confidence threshold,
    tagging the mention as NIL and provisioning an internal deterministic URI.
    """

    def __init__(self, nil_threshold: Optional[float] = None):
        self.nil_threshold = nil_threshold or config.entity_linking.nil_threshold

    def evaluate_candidate(
        self,
        mention: EntityMention,
        best_candidate: Optional[CandidateEntity]
    ) -> Tuple[bool, str, float]:
        """
        Evaluate candidate confidence against the NIL threshold.
        
        Returns:
            Tuple[bool, str, float]: (is_nil, entity_uri, final_confidence)
        """
        if not best_candidate or best_candidate.composite_score < self.nil_threshold:
            # Below threshold -> NIL detection!
            internal_uri = CanonicalEntity.make_internal_uri(mention.entity_type, mention.text)
            confidence = best_candidate.composite_score if best_candidate else 0.50
            logger.info(f"NIL detected for mention '{mention.text}'. Routing to internal URI: '{internal_uri}'")
            return True, internal_uri, confidence
        else:
            # Candidate matched!
            entity_uri = f"entity://wikidata/{best_candidate.qid}" if best_candidate.qid else CanonicalEntity.make_internal_uri(mention.entity_type, best_candidate.canonical_name)
            return False, entity_uri, best_candidate.composite_score

    @staticmethod
    def create_canonical_node_for_nil(
        mention: EntityMention,
        article_url: str = "",
        sentence_context: str = ""
    ) -> CanonicalEntity:
        """Create a new CanonicalEntity node for a newly provisioned NIL entity."""
        slug = CanonicalEntity.slugify(mention.text)
        uri = CanonicalEntity.make_internal_uri(mention.entity_type, mention.text)

        return CanonicalEntity(
            entity_id=uri,
            canonical_slug=slug,
            canonical_name=mention.text.strip(),
            entity_type=mention.entity_type,
            qid=None,
            aliases=[mention.text.strip()],
            bio_summary=f"Discovered via news mention: {sentence_context[:200]}",
            status="pending_review",  # New entities routed to review
            confidence_score=0.70,
            source_articles=[article_url] if article_url else []
        )
