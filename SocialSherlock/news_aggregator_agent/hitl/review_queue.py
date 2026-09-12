"""
HITL Active Review Queue Manager.
Maintains pending review items, processes human decisions, and logs audit actions.
"""

from __future__ import annotations
import logging
from datetime import datetime, timezone
from typing import List, Dict, Optional, Tuple, Any

from news_aggregator_agent.models.hitl import (
    HITLReviewItem,
    ReviewStatus,
    ReviewItemType,
    AuditLogEntry,
)
from news_aggregator_agent.hitl.feedback_manager import FeedbackManager

logger = logging.getLogger(__name__)


class ReviewQueueManager:
    """
    Manages the Human-in-the-Loop review queue for entity links, social handles, and graph relationships.
    """

    def __init__(
        self,
        feedback_manager: Optional[FeedbackManager] = None,
        storage: Optional[Any] = None
    ):
        self.feedback_manager = feedback_manager or FeedbackManager()
        self.storage = storage
        self.items: Dict[str, HITLReviewItem] = {}

        # Hydrate pending items from storage if available
        if self.storage and hasattr(self.storage, "get_pending_review_items"):
            try:
                stored_items = self.storage.get_pending_review_items(limit=100)
                for item_dict in stored_items:
                    r_item = HITLReviewItem(**item_dict)
                    self.items[r_item.item_id] = r_item
                logger.info(f"Hydrated {len(stored_items)} pending review items from persistent storage.")
            except Exception as exc:
                logger.warning(f"Could not load review items from storage: {exc}")

    def add_review_item(self, item: HITLReviewItem) -> HITLReviewItem:
        """Add an item to the pending review queue if not already present or constrained."""
        # Check if negative constraint exists between entity and target
        if self.feedback_manager.is_constrained(item.entity_id, item.target_id):
            logger.info(f"Skipping review item '{item.item_id}' due to existing negative constraint.")
            item.status = ReviewStatus.REJECTED
            return item

        self.items[item.item_id] = item

        # Persist to database
        if self.storage and hasattr(self.storage, "save_review_item"):
            try:
                self.storage.save_review_item(item)
            except Exception as exc:
                logger.warning(f"Failed to persist review item {item.item_id}: {exc}")

        self.feedback_manager.log_audit(
            action="HITL_ITEM_QUEUED",
            actor="confidence_gate",
            entity_id=item.entity_id,
            details={
                "item_id": item.item_id,
                "item_type": item.item_type.value,
                "target_name": item.target_name,
                "confidence_score": item.confidence_score
            },
            source_url=item.source_url
        )
        return item

    def get_pending_items(
        self,
        limit: int = 50,
        item_type: Optional[ReviewItemType] = None
    ) -> List[HITLReviewItem]:
        """List all pending items in the review queue."""
        pending = [
            item for item in self.items.values()
            if item.status == ReviewStatus.PENDING
        ]
        if item_type:
            pending = [item for item in pending if item.item_type == item_type]

        # Sort by confidence descending (highest ambiguity first or highest score first)
        pending.sort(key=lambda x: x.confidence_score, reverse=True)
        return pending[:limit]

    def get_item(self, item_id: str) -> Optional[HITLReviewItem]:
        """Get single review item by ID."""
        return self.items.get(item_id)

    def approve_item(
        self,
        item_id: str,
        reviewer_id: str = "analyst",
        notes: Optional[str] = None
    ) -> Optional[HITLReviewItem]:
        """Approve a review item, committing the link/handle to the graph."""
        item = self.items.get(item_id)
        if not item:
            return None

        item.status = ReviewStatus.APPROVED
        item.reviewer_id = reviewer_id
        item.reviewer_notes = notes
        item.reviewed_at = datetime.now(timezone.utc)

        # Update persistent database
        if self.storage and hasattr(self.storage, "update_review_item_status"):
            try:
                self.storage.update_review_item_status(
                    item_id=item_id,
                    status="approved",
                    reviewer_id=reviewer_id,
                    notes=notes,
                    reviewed_at=item.reviewed_at.isoformat()
                )
            except Exception as exc:
                logger.warning(f"Failed to update review item status in DB: {exc}")

        self.feedback_manager.log_audit(
            action=f"HITL_{item.item_type.value}_APPROVED",
            actor=reviewer_id,
            entity_id=item.entity_id,
            details={
                "item_id": item.item_id,
                "target_id": item.target_id,
                "target_name": item.target_name,
                "notes": notes
            },
            source_url=item.source_url
        )

        logger.info(f"Review item '{item_id}' APPROVED by '{reviewer_id}'")
        return item

    def reject_item(
        self,
        item_id: str,
        reviewer_id: str = "analyst",
        reason: Optional[str] = None
    ) -> Optional[HITLReviewItem]:
        """
        Reject a review item and immediately write a negative constraint
        (sameAs = false) to prevent re-surfacing.
        """
        item = self.items.get(item_id)
        if not item:
            return None

        item.status = ReviewStatus.REJECTED
        item.reviewer_id = reviewer_id
        item.reviewer_notes = reason
        item.reviewed_at = datetime.now(timezone.utc)

        # Update persistent database
        if self.storage and hasattr(self.storage, "update_review_item_status"):
            try:
                self.storage.update_review_item_status(
                    item_id=item_id,
                    status="rejected",
                    reviewer_id=reviewer_id,
                    notes=reason,
                    reviewed_at=item.reviewed_at.isoformat()
                )
            except Exception as exc:
                logger.warning(f"Failed to update review item status in DB: {exc}")

        # Write negative constraint
        constraint_type = "rejected_handle" if item.item_type == ReviewItemType.SOCIAL_HANDLE else "sameAs_false"
        self.feedback_manager.record_rejection(
            entity_id_1=item.entity_id,
            entity_id_2=item.target_id,
            constraint_type=constraint_type,
            reason=reason,
            reviewer_id=reviewer_id
        )

        logger.info(f"Review item '{item_id}' REJECTED by '{reviewer_id}' - negative constraint recorded.")
        return item
