"""
Confidence-Gated Router & Conflict Detection Engine.
Routes entity links, handles, and graph edges into:
  - Auto-commit (Score >= 0.90)
  - Active review queue (0.65 <= Score < 0.90)
  - Discard / weak staging (Score < 0.65)
"""

from __future__ import annotations
import re
import logging
from typing import List, Dict, Optional, Tuple, Any

from news_aggregator_agent.config import config
from news_aggregator_agent.models.hitl import (
    HITLReviewItem,
    ReviewStatus,
    ReviewItemType,
    FlaggedConflict,
)
from news_aggregator_agent.models.entity import EntityLinkResult, CanonicalEntity
from news_aggregator_agent.models.handle import SocialHandle

logger = logging.getLogger(__name__)


class ConfidenceGate:
    """
    Evaluates confidence bands and performs conflict detection for HITL staging.
    """

    def __init__(
        self,
        auto_commit_threshold: Optional[float] = None,
        review_queue_threshold: Optional[float] = None
    ):
        self.auto_commit_threshold = auto_commit_threshold or config.hitl.auto_commit_threshold
        self.review_queue_threshold = review_queue_threshold or config.hitl.review_queue_threshold

    def route_entity_link(
        self,
        link_result: EntityLinkResult,
        article_text: str,
        source_url: str
    ) -> Tuple[str, Optional[HITLReviewItem]]:
        """
        Route an entity link result:
        Returns:
            Tuple[str, Optional[HITLReviewItem]]: (action, review_item)
            action is one of: "AUTO_COMMIT", "REVIEW_QUEUE", "DISCARD"
        """
        score = link_result.confidence_score

        if score >= self.auto_commit_threshold and not link_result.is_nil:
            return "AUTO_COMMIT", None

        if score >= self.review_queue_threshold:
            # Detect potential conflicts with candidates
            best_cand = link_result.candidates_considered[0] if link_result.candidates_considered else None
            conflicts = self._detect_entity_conflicts(link_result, best_cand, article_text)

            # Generate excerpt from article
            excerpt = self._generate_excerpt(article_text, link_result.mention_text)

            cand_meta = {}
            if best_cand:
                cand_meta = {
                    "qid": best_cand.qid,
                    "canonical_name": best_cand.canonical_name,
                    "description": best_cand.description,
                    "kb_url": best_cand.kb_url,
                    "bm25_score": best_cand.bm25_score,
                    "context_score": best_cand.context_overlap_score,
                    "graph_prior_score": best_cand.graph_prior_score
                }

            item_id = HITLReviewItem.generate_id(
                ReviewItemType.ENTITY_LINK,
                link_result.mention_text,
                link_result.linked_entity_id
            )

            review_item = HITLReviewItem(
                item_id=item_id,
                item_type=ReviewItemType.ENTITY_LINK,
                entity_id=link_result.linked_entity_id,
                entity_name=link_result.mention_text,
                target_id=link_result.linked_entity_id,
                target_name=link_result.canonical_name,
                confidence_score=score,
                status=ReviewStatus.PENDING,
                source_url=source_url,
                source_excerpt=excerpt,
                candidate_metadata=cand_meta,
                flagged_conflicts=conflicts
            )

            return "REVIEW_QUEUE", review_item

        return "DISCARD", None

    def route_social_handle(
        self,
        handle: SocialHandle,
        entity: CanonicalEntity,
        article_text: str = ""
    ) -> Tuple[str, Optional[HITLReviewItem]]:
        """
        Route social handle resolution:
        Returns:
            Tuple[str, Optional[HITLReviewItem]]: (action, review_item)
        """
        score = handle.confidence_score
        # If score >= auto_commit_threshold (0.85) or Tier A or loopback, flag as pre-approved
        is_pre_approved = score >= self.auto_commit_threshold or handle.confidence_tier == "A" or handle.loopback_confirmed

        if score >= self.review_queue_threshold:
            conflicts = self._detect_handle_conflicts(handle, entity)
            excerpt = handle.evidence_snippet or self._generate_excerpt(article_text, handle.handle_name)

            item_id = HITLReviewItem.generate_id(
                ReviewItemType.SOCIAL_HANDLE,
                entity.entity_id,
                handle.handle_id
            )

            evidence_dicts = [
                ev.model_dump() if hasattr(ev, "model_dump") else (ev if isinstance(ev, dict) else {"signal": str(ev)})
                for ev in handle.evidence_list
            ]

            review_item = HITLReviewItem(
                item_id=item_id,
                item_type=ReviewItemType.SOCIAL_HANDLE,
                entity_id=entity.entity_id,
                entity_name=entity.canonical_name,
                target_id=handle.handle_id,
                target_name=f"@{handle.handle_name} ({handle.platform.value})",
                confidence_score=score,
                status=ReviewStatus.PENDING,
                source_url=handle.source_url,
                source_excerpt=excerpt,
                candidate_metadata={
                    "platform": handle.platform.value,
                    "handle_name": handle.handle_name,
                    "profile_url": handle.profile_url,
                    "bio_text": handle.bio_text,
                    "confidence_tier": handle.confidence_tier or ("A" if score >= 0.85 else "B"),
                    "pre_approved": is_pre_approved,
                    "loopback_confirmed": handle.loopback_confirmed,
                    "evidence_list": evidence_dicts,
                    "valid_from": handle.valid_from.isoformat() if handle.valid_from else None,
                    "valid_to": handle.valid_to.isoformat() if handle.valid_to else None,
                    "scoring": handle.scoring_breakdown.model_dump() if handle.scoring_breakdown else {}
                },
                flagged_conflicts=conflicts
            )

            # Pre-approved items (Tier A, loopback, or score >= 0.85) auto-commit; ambiguous items go to review queue
            action = "AUTO_COMMIT" if is_pre_approved else "REVIEW_QUEUE"
            return action, review_item

        return "DISCARD", None

    def _detect_entity_conflicts(
        self,
        link: EntityLinkResult,
        candidate: Optional[Any],
        article_text: str
    ) -> List[FlaggedConflict]:
        """Flag geographical or contextual conflicts."""
        conflicts: List[FlaggedConflict] = []
        if not candidate or not candidate.description:
            return conflicts

        desc = candidate.description.lower()
        art_lower = article_text.lower()

        # Check major city/country conflict (e.g. candidate bio in UK vs article in Japan)
        known_regions = [
            ("uk", "london"), ("us", "washington"), ("france", "paris"),
            ("japan", "tokyo"), ("germany", "berlin"), ("india", "delhi"), ("china", "beijing")
        ]

        for country, city in known_regions:
            cand_has_region = country in desc or city in desc
            if cand_has_region:
                # Check if article heavily references a different prominent city/country without mentioning this one
                for other_country, other_city in known_regions:
                    if other_country != country and (other_city in art_lower) and (city not in art_lower) and (country not in art_lower):
                        conflicts.append(
                            FlaggedConflict(
                                field_name="location_context",
                                article_value=other_city.capitalize(),
                                candidate_value=city.capitalize(),
                                explanation=f"Candidate description associates with {city.capitalize()}, but article text emphasizes {other_city.capitalize()}.",
                                severity="warning"
                            )
                        )
                        break

        return conflicts

    def _detect_handle_conflicts(
        self,
        handle: SocialHandle,
        entity: CanonicalEntity
    ) -> List[FlaggedConflict]:
        """Flag profile bio vs entity metadata conflicts."""
        conflicts: List[FlaggedConflict] = []
        if not handle.bio_text:
            return conflicts

        bio = handle.bio_text.lower()
        # Location conflict check
        for loc in entity.locations:
            if loc.lower() not in bio and len(entity.locations) == 1:
                # Flag info notice
                conflicts.append(
                    FlaggedConflict(
                        field_name="location_mismatch",
                        article_value=loc,
                        candidate_value=handle.bio_text[:50],
                        explanation=f"Entity is associated with {loc}, which was not found in handle bio.",
                        severity="info"
                    )
                )

        return conflicts

    def _generate_excerpt(self, full_text: str, query: str, context_chars: int = 150) -> str:
        """Extract a snippet of text surrounding the mention."""
        if not full_text or not query:
            return ""

        pos = full_text.lower().find(query.lower())
        if pos == -1:
            return full_text[:context_chars * 2] + "..."

        start = max(0, pos - context_chars)
        end = min(len(full_text), pos + len(query) + context_chars)
        prefix = "..." if start > 0 else ""
        suffix = "..." if end < len(full_text) else ""
        return f"{prefix}{full_text[start:end]}{suffix}"
