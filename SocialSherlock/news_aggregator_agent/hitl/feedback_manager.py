"""
Feedback Ingestion and Negative Constraints Engine.
Records negative constraints (sameAs = false, rejected handles) upon reviewer rejection,
ensuring false links are permanently prevented from re-linking.
"""

from __future__ import annotations
import logging
from datetime import datetime, timezone
from typing import Dict, List, Set, Optional, Tuple

from news_aggregator_agent.models.hitl import NegativeConstraint, AuditLogEntry

logger = logging.getLogger(__name__)


class FeedbackManager:
    """
    Manages reviewer feedback, negative constraints, and audit trails.
    """

    def __init__(self):
        # Key: (id1, id2) sorted tuple
        self.negative_constraints: Dict[Tuple[str, str], NegativeConstraint] = {}
        self.audit_log: List[AuditLogEntry] = []

    def record_rejection(
        self,
        entity_id_1: str,
        entity_id_2: str,
        constraint_type: str = "sameAs_false",
        reason: Optional[str] = None,
        reviewer_id: str = "analyst"
    ) -> NegativeConstraint:
        """
        Record a negative constraint when a link or handle is rejected by a human reviewer.
        """
        cid = NegativeConstraint.generate_id(entity_id_1, entity_id_2, constraint_type)
        e1, e2 = sorted([entity_id_1, entity_id_2])

        nc = NegativeConstraint(
            constraint_id=cid,
            entity_id_1=e1,
            entity_id_2=e2,
            constraint_type=constraint_type,
            reason=reason or "Rejected by human reviewer in HITL queue",
            asserted_by=reviewer_id
        )

        self.negative_constraints[(e1, e2)] = nc

        # Write audit log entry
        self.log_audit(
            action=f"NEGATIVE_CONSTRAINT_ADDED_{constraint_type.upper()}",
            actor=reviewer_id,
            entity_id=entity_id_1,
            details={
                "target_id": entity_id_2,
                "constraint_id": cid,
                "reason": reason
            }
        )

        logger.info(f"Recorded negative constraint ({constraint_type}): '{e1}' != '{e2}'")
        return nc

    def is_constrained(self, entity_id_1: str, entity_id_2: str) -> bool:
        """Check whether two entities or entity/handle have a negative constraint."""
        e1, e2 = sorted([entity_id_1, entity_id_2])
        return (e1, e2) in self.negative_constraints

    def get_constraint(self, entity_id_1: str, entity_id_2: str) -> Optional[NegativeConstraint]:
        """Retrieve negative constraint between two entities if exists."""
        e1, e2 = sorted([entity_id_1, entity_id_2])
        return self.negative_constraints.get((e1, e2))

    def get_all_constraints(self) -> List[NegativeConstraint]:
        """Return list of all active negative constraints."""
        return list(self.negative_constraints.values())

    def log_audit(
        self,
        action: str,
        actor: str,
        entity_id: Optional[str] = None,
        details: Dict[str, Any] = None,
        source_url: Optional[str] = None,
        cloud_consent: bool = False
    ) -> AuditLogEntry:
        """Append an entry to the tamper-evident audit log."""
        entry = AuditLogEntry.create(
            action=action,
            actor=actor,
            entity_id=entity_id,
            details=details or {},
            source_url=source_url,
            cloud_consent=cloud_consent
        )
        self.audit_log.append(entry)
        return entry
