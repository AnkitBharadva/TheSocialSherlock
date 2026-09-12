"""
Entity and NER/Entity Linking Data Models.
"""

from __future__ import annotations
import re
import hashlib
from enum import Enum
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field


class EntityType(str, Enum):
    """Supported entity categories including composite/domain-specific types."""
    # Fast tier types
    PERSON = "PERSON"
    ORG = "ORG"
    GPE = "GPE"  # Geo-political entity (countries, cities, states)
    LOC = "LOC"  # Non-GPE locations (rivers, mountains)
    DATE = "DATE"

    # Specialized composite / domain-specific types
    LEGISLATION_BILL = "LEGISLATION_BILL"
    PROTEST_EVENT = "PROTEST_EVENT"
    LEGAL_CASE = "LEGAL_CASE"
    REGULATORY_EVENT = "REGULATORY_EVENT"
    POLITICAL_PARTY = "POLITICAL_PARTY"
    MOVEMENT = "MOVEMENT"
    EVENT = "EVENT"
    MISC = "MISC"

    @classmethod
    def _missing_(cls, value: object) -> Any:
        if isinstance(value, str):
            val_upper = value.upper()
            for member in cls:
                if member.value == val_upper:
                    return member
        return cls.MISC


class EntityMention(BaseModel):
    """A recognized entity mention in an article."""
    mention_id: str
    text: str
    entity_type: EntityType
    start_char: int
    end_char: int
    sentence: str
    confidence: float = 1.0
    source_article_id: str

    # Coreference resolution fields
    is_coref_resolved: bool = False
    original_mention_text: Optional[str] = None  # e.g. "the senator", "he", "the bill"
    antecedent_text: Optional[str] = None

    # Extraction layer origin
    extraction_layer: str = "fast"  # "fast", "specialized_llm", "specialized_gliner", "rule"

    @classmethod
    def generate_id(cls, article_id: str, start_char: int, end_char: int, text: str) -> str:
        raw = f"{article_id}_{start_char}_{end_char}_{text}"
        return f"men_{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:14]}"


class CandidateEntity(BaseModel):
    """Knowledge base candidate for entity disambiguation."""
    qid: Optional[str] = None  # e.g. Q76 for Barack Obama, Q22686 for Donald Trump
    canonical_name: str
    aliases: List[str] = Field(default_factory=list)
    description: Optional[str] = None
    entity_type: EntityType = EntityType.PERSON
    kb_url: Optional[str] = None

    # Scoring breakdown
    score: float = 0.0
    bm25_score: float = 0.0
    vector_score: float = 0.0
    context_overlap_score: float = 0.0
    graph_prior_score: float = 0.0
    composite_score: float = 0.0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class EntityLinkResult(BaseModel):
    """Result of multi-stage entity linking."""
    mention_id: str
    mention_text: str
    linked_entity_id: str  # Canonical URI or internal fallback URI
    canonical_name: str
    entity_type: EntityType
    qid: Optional[str] = None
    confidence_score: float
    stage_resolved: str  # "STAGE1_BM25", "STAGE2_RERANK", "GRAPH_PRIOR", "NIL_FALLBACK"
    is_nil: bool = False
    candidates_considered: List[CandidateEntity] = Field(default_factory=list)
    resolved_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class CanonicalEntity(BaseModel):
    """Canonical Knowledge Graph Entity Node with Deep OSINT Dossier Attributes."""
    entity_id: str  # e.g. "entity://person/joe_biden" or "entity://wikidata/Q6279"
    canonical_slug: str
    canonical_name: str
    entity_type: EntityType
    qid: Optional[str] = None
    aliases: List[str] = Field(default_factory=list)
    bio_summary: Optional[str] = None
    locations: List[str] = Field(default_factory=list)
    affiliations: List[str] = Field(default_factory=list)

    # Deep Investigative Roles & Attributes
    roles: List[str] = Field(default_factory=list, description="Official titles / functions, e.g. 'General Secretary'")
    parent_organizations: List[str] = Field(default_factory=list, description="Parent entities / ministries / parties")
    jurisdiction_regions: List[str] = Field(default_factory=list, description="Countries / sub-regions e.g. 'India', 'Uttar Pradesh'")
    contact_emails: List[Dict[str, Any]] = Field(default_factory=list, description="Discovered contact emails with personal/corporate scope")
    stances_and_actions: List[Dict[str, Any]] = Field(default_factory=list, description="Key policy positions and recorded statements")
    co_occurring_actors: List[str] = Field(default_factory=list, description="Key figures closely associated with this entity")

    # Human-in-the-Loop status: "confirmed", "pending_review", "discarded"
    status: str = "confirmed"
    confidence_score: float = 1.0

    # Social Handles linked
    social_handles: List[str] = Field(default_factory=list)
    transliteration_variants: List[str] = Field(default_factory=list, description="Regional script and phonetic transliteration variants")
    platform_handles_map: Dict[str, Any] = Field(default_factory=dict, description="Platform-level resolution states per agent.md spec")

    # Provenance and Bi-temporal anchors
    source_articles: List[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def slugify(cls, name: str) -> str:
        """Create URL/URI safe slug from name."""
        clean = re.sub(r"[^\w\s-]", "", name.lower()).strip()
        slug = re.sub(r"[-\s]+", "_", clean)
        if not slug:
            slug = f"ent_{hashlib.sha256(name.encode('utf-8')).hexdigest()[:8]}"
        return slug

    @classmethod
    def make_internal_uri(cls, entity_type: EntityType, name: str) -> str:
        """Create deterministic fallback URI: entity://person/{canonical_slug}."""
        slug = cls.slugify(name)
        type_prefix = entity_type.value.lower()
        return f"entity://{type_prefix}/{slug}"
