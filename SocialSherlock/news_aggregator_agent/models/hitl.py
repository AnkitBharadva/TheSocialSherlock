"""
Human-in-the-Loop (HITL) and Review Queue Data Models.
"""

from __future__ import annotations
import hashlib
from enum import Enum
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field


class ReviewStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    MODIFIED = "modified"


class ReviewItemType(str, Enum):
    ENTITY_LINK = "ENTITY_LINK"
    SOCIAL_HANDLE = "SOCIAL_HANDLE"
    GRAPH_RELATION = "GRAPH_RELATION"
    STORY_CLUSTER = "STORY_CLUSTER"


class FlaggedConflict(BaseModel):
    """Specific conflict detected during automated verification."""
    field_name: str  # e.g. "location", "employer", "temporal_period"
    article_value: str  # e.g. "Tokyo"
    candidate_value: str  # e.g. "London"
    explanation: str  # e.g. "Handle bio states London, but article context places entity in Tokyo."
    severity: str = "warning"  # "warning", "high", "info"


class HITLReviewItem(BaseModel):
    """An item placed in the active HITL review queue."""
    item_id: str
    item_type: ReviewItemType
    entity_id: str
    entity_name: str
    target_id: str  # Candidate QID, social handle ID, or related entity ID
    target_name: str
    confidence_score: float
    status: ReviewStatus = ReviewStatus.PENDING

    # Reviewer Context
    source_article_id: Optional[str] = None
    source_url: str
    source_excerpt: str
    candidate_metadata: Dict[str, Any] = Field(default_factory=dict)
    flagged_conflicts: List[FlaggedConflict] = Field(default_factory=list)

    # Resolution
    reviewer_id: Optional[str] = None
    reviewer_notes: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    reviewed_at: Optional[datetime] = None

    @classmethod
    def generate_id(cls, item_type: ReviewItemType, entity_id: str, target_id: str) -> str:
        raw = f"{item_type.value}_{entity_id}_{target_id}"
        return f"rev_{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:16]}"


class NegativeConstraint(BaseModel):
    """
    Negative constraint (e.g. sameAs = false).
    Persisted when a reviewer rejects a link/handle to ensure the engine
    never re-surfaces or re-links the false connection.
    """
    constraint_id: str
    entity_id_1: str
    entity_id_2: str  # or handle identifier / QID
    constraint_type: str = "sameAs_false"  # "sameAs_false", "rejected_handle", "invalid_relation"
    reason: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    asserted_by: str = "reviewer"

    @classmethod
    def generate_id(cls, entity_id_1: str, entity_id_2: str, constraint_type: str = "sameAs_false") -> str:
        # Sort IDs for symmetry
        e1, e2 = sorted([entity_id_1, entity_id_2])
        raw = f"{constraint_type}_{e1}_{e2}"
        return f"neg_{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:16]}"


class AuditLogEntry(BaseModel):
    """Tamper-evident audit trail log for every system mutation and reviewer decision."""
    audit_id: str
    action: str  # "ENTITY_LINK_AUTO_COMMIT", "HANDLE_CONFIRMED", "HITL_REJECT", "LLM_CALL"
    actor: str  # "system_auto", "analyst_1", "llm_router"
    entity_id: Optional[str] = None
    source_url: Optional[str] = None
    details: Dict[str, Any] = Field(default_factory=dict)
    cloud_consent: bool = False
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def create(cls, action: str, actor: str, entity_id: Optional[str] = None, details: Dict[str, Any] = None, source_url: Optional[str] = None, cloud_consent: bool = False) -> AuditLogEntry:
        raw = f"{action}_{actor}_{datetime.now(timezone.utc).isoformat()}_{entity_id}"
        aid = f"aud_{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:16]}"
        return cls(
            audit_id=aid,
            action=action,
            actor=actor,
            entity_id=entity_id,
            source_url=source_url,
            details=details or {},
            cloud_consent=cloud_consent
        )
