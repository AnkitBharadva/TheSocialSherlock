"""
Data models package for News Aggregator Agent.
"""

from news_aggregator_agent.models.article import (
    RawArticle,
    TemporalMetadata,
    ProcessedArticle,
    StoryCluster,
)
from news_aggregator_agent.models.entity import (
    EntityType,
    EntityMention,
    CandidateEntity,
    EntityLinkResult,
    CanonicalEntity,
)
from news_aggregator_agent.models.handle import (
    PlatformType,
    VerificationMethod,
    HandleConfidenceScore,
    SocialHandle,
)
from news_aggregator_agent.models.hitl import (
    ReviewStatus,
    ReviewItemType,
    FlaggedConflict,
    HITLReviewItem,
    NegativeConstraint,
    AuditLogEntry,
)
from news_aggregator_agent.models.graph import (
    BiTemporalEdge,
    KnowledgeGraphNode,
    GraphSnapshot,
)

__all__ = [
    "RawArticle",
    "TemporalMetadata",
    "ProcessedArticle",
    "StoryCluster",
    "EntityType",
    "EntityMention",
    "CandidateEntity",
    "EntityLinkResult",
    "CanonicalEntity",
    "PlatformType",
    "VerificationMethod",
    "HandleConfidenceScore",
    "SocialHandle",
    "ReviewStatus",
    "ReviewItemType",
    "FlaggedConflict",
    "HITLReviewItem",
    "NegativeConstraint",
    "AuditLogEntry",
    "BiTemporalEdge",
    "KnowledgeGraphNode",
    "GraphSnapshot",
]
