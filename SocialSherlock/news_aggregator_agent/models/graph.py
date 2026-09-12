"""
Bi-Temporal Knowledge Graph Data Models.
"""

from __future__ import annotations
import hashlib
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field


class BiTemporalEdge(BaseModel):
    """
    Bi-Temporal Edge representing a relationship between two entities or an entity and handle/event.
    Two distinct timelines:
      1. Real-world validity: valid_from / valid_to
      2. Ingestion provenance: asserted_at / source_url
    """
    edge_id: str
    source_id: str
    target_id: str
    relation_type: str  # e.g. "AFFILIATED_WITH", "MEMBER_OF", "HAS_HANDLE", "MENTIONS", "CO_OCCURS_WITH"

    # Real-World Timeline (when fact is true in the physical world)
    valid_from: Optional[datetime] = None
    valid_to: Optional[datetime] = None

    # Provenance Timeline (when Trinetra learned of this fact & from where)
    asserted_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    source_url: str = Field(..., description="Source URL where relationship was extracted")

    # Confidence and Metadata
    confidence_score: float = 1.0
    status: str = "confirmed"  # "confirmed", "pending_review", "discarded"
    evidence_text: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def generate_id(cls, source_id: str, target_id: str, relation_type: str, source_url: str) -> str:
        raw = f"{source_id}_{relation_type}_{target_id}_{source_url}"
        return f"edge_{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:16]}"


class KnowledgeGraphNode(BaseModel):
    """General Knowledge Graph Node representing an Entity, Handle, Story, or Event."""
    node_id: str  # e.g. "entity://person/joe_biden", "hdl_123", "art_456"
    node_type: str  # "ENTITY", "SOCIAL_HANDLE", "STORY_CLUSTER", "EVENT", "TOPIC"
    label: str
    attributes: Dict[str, Any] = Field(default_factory=dict)

    # Bi-temporal anchors
    valid_from: Optional[datetime] = None
    valid_to: Optional[datetime] = None
    asserted_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    source_url: Optional[str] = None


class GraphSnapshot(BaseModel):
    """Complete serialized snapshot of the Knowledge Graph."""
    nodes: List[KnowledgeGraphNode] = Field(default_factory=list)
    edges: List[BiTemporalEdge] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    node_count: int = 0
    edge_count: int = 0
