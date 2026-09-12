"""
Social Media Handle and OSINT Verification Data Models.
"""

from __future__ import annotations
import hashlib
from enum import Enum
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field


class PlatformType(str, Enum):
    """Supported social media and OSINT platforms (Priority: X, Telegram, then Instagram, Facebook, Reddit, YouTube)."""
    X = "x"
    TWITTER = "twitter"  # X / Twitter alias
    TELEGRAM = "telegram"
    INSTAGRAM = "instagram"
    FACEBOOK = "facebook"
    REDDIT = "reddit"
    YOUTUBE = "youtube"
    WHATSAPP = "whatsapp"
    LINKEDIN = "linkedin"
    MASTODON = "mastodon"
    BLUESKY = "bluesky"
    DISCORD = "discord"
    EMAIL = "email"
    TIKTOK = "tiktok"
    GITHUB = "github"
    OFFICIAL_WEBSITE = "website"


class HandleScope(str, Enum):
    """Classification of handle / contact ownership: personal vs. corporate/official."""
    PERSONAL = "personal"
    CORPORATE = "corporate"
    OFFICIAL = "official"
    UNKNOWN = "unknown"


class VerificationMethod(str, Enum):
    """How the handle was discovered and verified."""
    # Deterministic & Intelligence Prior (Tier A)
    REL_ME = "REL_ME"
    SCHEMA_ORG_JSONLD = "SCHEMA_ORG_JSONLD"
    BLUESKY_MASTODON_DNS = "BLUESKY_MASTODON_DNS"
    CROSS_LINKED_BIO = "CROSS_LINKED_BIO"
    OFFICIAL_DIRECTORY = "OFFICIAL_DIRECTORY"
    ECI_AFFIDAVIT = "ECI_AFFIDAVIT"
    PIB_DIRECTORY = "PIB_DIRECTORY"
    LLM_KNOWLEDGE_PRIOR = "LLM_KNOWLEDGE_PRIOR"

    # Probabilistic & Multi-Source (Tier B / C)
    WEBSITE_FOOTER = "WEBSITE_FOOTER"
    TELEGRAM_ABOUT = "TELEGRAM_ABOUT"
    WHATSAPP_MATCH = "WHATSAPP_MATCH"
    SOCIAL_SEARCHER = "SOCIAL_SEARCHER"
    SITE_DORK = "SITE_DORK"
    LOOPBACK_CONFIRM = "LOOPBACK_CONFIRM"
    PROBABILISTIC_WEIGHTED = "PROBABILISTIC_WEIGHTED"

    # Human-in-the-Loop
    MANUAL_REVIEW = "MANUAL_REVIEW"
    FALLBACK_HEURISTIC = "FALLBACK_HEURISTIC"


class PlatformEvidence(BaseModel):
    """Structured signal evidence item for audit provenance."""
    signal: str = Field(..., description="Signal identifier e.g. ECI_FORM_26, WEBSITE_FOOTER, SOCIAL_SEARCHER, etc.")
    tier: str = Field(default="C", description="Signal Tier: A (0.90), B (0.55), C (0.30), D (manual)")
    source_url: str = Field(default="", description="Source URL where evidence was extracted")
    snippet: Optional[str] = Field(default=None, description="Verbatim text/DOM snippet or claim description")
    collected_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PlatformHandleResult(BaseModel):
    """Target resolution data shape for a specific platform per agent.md spec."""
    platform: PlatformType
    handle: Optional[str] = None
    status: str = "no_public_claim_found"  # "resolved" | "unresolved" | "no_public_claim_found"
    confidence: float = 0.0
    confidence_tier: Optional[str] = None  # "A" | "B" | "C"
    evidence: List[PlatformEvidence] = Field(default_factory=list)
    valid_from: Optional[datetime] = None
    valid_to: Optional[datetime] = None
    confirmed_by_human: bool = False
    confirmed_at: Optional[datetime] = None


class HandleConfidenceScore(BaseModel):
    """
    Weighted scoring components for probabilistic verification:
    S_match = w1*S_bio + w2*S_handle + w3*S_network + w4*S_topic
    """
    s_bio: float = Field(default=0.0, description="Name, location, org overlap in bio (w1=0.35)")
    s_handle: float = Field(default=0.0, description="Levenshtein similarity vs known aliases (w2=0.20)")
    s_network: float = Field(default=0.0, description="Mutual connections with verified entities (w3=0.25)")
    s_topic: float = Field(default=0.0, description="Embedding/keyword similarity of posts vs domain (w4=0.20)")
    composite_score: float = Field(default=0.0, description="Final calculated confidence score")

    # Score breakdown details
    bio_overlap_tokens: List[str] = Field(default_factory=list)
    handle_similarity_ratio: float = 0.0
    topic_similarity_ratio: float = 0.0
    shared_connections_count: int = 0
    calculated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ContactPoint(BaseModel):
    """Direct contact point (email, office line, press bureau)."""
    contact_id: str
    entity_id: str
    contact_type: str = "email"  # "email", "phone", "press_office"
    value: str
    scope: HandleScope = HandleScope.CORPORATE  # "personal" vs "corporate"
    is_verified_domain: bool = False
    source_url: Optional[str] = None
    role_description: Optional[str] = None
    discovered_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def email(self) -> str:
        return self.value

    def model_dump(self, **kwargs) -> Dict[str, Any]:
        d = super().model_dump(**kwargs)
        d["email"] = self.value
        return d

    @classmethod
    def generate_id(cls, entity_id: str, value: str) -> str:
        raw = f"{entity_id}_{value.lower().strip()}"
        return f"cnt_{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:12]}"


class SocialHandle(BaseModel):
    """
    Social Media Handle Node in Bi-Temporal Knowledge Graph.
    Tracks historical validity: valid_from / valid_to, and assertion provenance.
    """
    handle_id: str
    entity_id: str  # Associated CanonicalEntity ID
    platform: PlatformType
    handle_name: str
    profile_url: str
    scope: HandleScope = HandleScope.UNKNOWN  # "personal" vs "corporate"
    verification_method: VerificationMethod = VerificationMethod.PROBABILISTIC_WEIGHTED
    confidence_score: float = 0.0
    confidence_tier: Optional[str] = None  # "A", "B", "C"
    status: str = "pending_review"  # "confirmed", "pending_review", "discarded", "resolved", "unresolved", "no_public_claim_found"
    
    # Bi-temporal anchors
    valid_from: Optional[datetime] = None  # Account creation date or known start
    valid_to: Optional[datetime] = None    # Account deletion / change or None (active)
    asserted_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    source_url: str
    
    # OSINT metadata & Evidence Provenance
    bio_text: Optional[str] = None
    follower_count: Optional[int] = None
    is_verified_badge: bool = False
    evidence_snippet: Optional[str] = None
    evidence_list: List[PlatformEvidence] = Field(default_factory=list)
    loopback_confirmed: bool = False
    confirmed_by_human: bool = False
    confirmed_at: Optional[datetime] = None
    scoring_breakdown: Optional[HandleConfidenceScore] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def generate_id(cls, entity_id: str, platform: PlatformType | str, handle_name: str) -> str:
        plat_val = platform.value if isinstance(platform, PlatformType) else str(platform).lower()
        raw = f"{entity_id}_{plat_val}_{handle_name.lower().strip()}"
        return f"hdl_{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:14]}"
