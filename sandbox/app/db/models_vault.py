"""
Trinetra // Central Intelligence Vault — SQLAlchemy Async Models.
PostgreSQL 16 schema for investigations, news articles, social posts,
comments, engagement history, and knowledge graph entities.
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Column, String, Text, Float, Boolean, Integer, DateTime,
    ForeignKey, Index, JSON, UniqueConstraint
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    """Base class for all Trinetra ORM models."""
    pass


class Investigation(Base):
    """
    A single intelligence investigation triggered by a user query.
    Acts as the top-level container for all scraped and analyzed data.
    """
    __tablename__ = "investigations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    raw_query = Column(Text, nullable=False)
    normalized_query = Column(String(512), nullable=False, index=True)
    status = Column(
        String(32), nullable=False, default="PENDING",
        comment="PENDING | DISCOVERING | SCRAPING | ANALYZING | COMPLETED | FAILED"
    )
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    last_scraped_at = Column(DateTime(timezone=True), nullable=True)

    # Pre-computed analysis payloads (stored as JSONB for instant cache delivery)
    executive_brief = Column(JSON, nullable=True, comment="SENTINEL RAG intelligence report")
    sentiment_overview = Column(JSON, nullable=True, comment="Aggregated sentiment breakdown")
    temporal_dynamics = Column(JSON, nullable=True, comment="Comment velocity & engagement curves")
    dissemination_timeline = Column(JSON, nullable=True, comment="Cross-platform narrative flow")
    knowledge_graph_data = Column(JSON, nullable=True, comment="Pre-built nodes & edges for frontend")

    # Relationships
    news_articles = relationship("NewsArticle", back_populates="investigation", cascade="all, delete-orphan")
    social_posts = relationship("SocialPost", back_populates="investigation", cascade="all, delete-orphan")
    comments = relationship("PostComment", back_populates="investigation", cascade="all, delete-orphan")
    knowledge_nodes = relationship("KnowledgeNode", back_populates="investigation", cascade="all, delete-orphan")
    knowledge_edges = relationship("KnowledgeEdge", back_populates="investigation", cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_inv_normalized_query_status", "normalized_query", "status"),
    )


class NewsArticle(Base):
    """A news article scraped and deduplicated via MinHash clustering."""
    __tablename__ = "news_articles"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    investigation_id = Column(UUID(as_uuid=True), ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False)

    title = Column(Text, nullable=False)
    url = Column(Text, nullable=False)
    publisher_domain = Column(String(256), nullable=True)
    published_at = Column(DateTime(timezone=True), nullable=True)
    scraped_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    full_text = Column(Text, nullable=True)
    summary = Column(Text, nullable=True)
    cluster_id = Column(String(64), nullable=True, comment="MinHash story cluster ID")
    threat_score = Column(Float, nullable=True, default=0.0)
    extracted_quotes = Column(JSON, nullable=True)

    investigation = relationship("Investigation", back_populates="news_articles")

    __table_args__ = (
        Index("idx_news_investigation", "investigation_id"),
        UniqueConstraint("investigation_id", "url", name="uq_news_url_per_investigation"),
    )


class SocialPost(Base):
    """A social media post from X, Reddit, Telegram, Instagram, Facebook, or YouTube."""
    __tablename__ = "social_posts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    investigation_id = Column(UUID(as_uuid=True), ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False)

    platform = Column(String(32), nullable=False, comment="x | reddit | telegram | instagram | facebook | youtube")
    post_id = Column(String(256), nullable=False, comment="Platform-native post identifier")
    author_handle = Column(String(256), nullable=True)
    author_name = Column(String(512), nullable=True)
    author_avatar_url = Column(Text, nullable=True)
    post_url = Column(Text, nullable=True)

    posted_at = Column(DateTime(timezone=True), nullable=True)
    scraped_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    content_text = Column(Text, nullable=True)
    media_assets = Column(JSON, nullable=True, comment="Array of {url, type, local_path}")
    current_metrics = Column(JSON, nullable=True, comment="{views, likes, comments, shares, upvotes}")
    sentiment_score = Column(Float, nullable=True)

    # Relationships
    investigation = relationship("Investigation", back_populates="social_posts")
    comments = relationship("PostComment", back_populates="post", cascade="all, delete-orphan")
    engagement_history = relationship("EngagementHistory", back_populates="post", cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_social_investigation_platform", "investigation_id", "platform"),
        UniqueConstraint("investigation_id", "platform", "post_id", name="uq_post_per_investigation"),
    )


class EngagementHistory(Base):
    """
    Time-series engagement snapshots for a social post.
    Enables tracking view/like/comment growth over time.
    """
    __tablename__ = "engagement_history"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    post_id = Column(UUID(as_uuid=True), ForeignKey("social_posts.id", ondelete="CASCADE"), nullable=False)

    snapshot_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    views_count = Column(Integer, nullable=True, default=0)
    likes_count = Column(Integer, nullable=True, default=0)
    comments_count = Column(Integer, nullable=True, default=0)
    shares_count = Column(Integer, nullable=True, default=0)

    post = relationship("SocialPost", back_populates="engagement_history")

    __table_args__ = (
        Index("idx_engagement_post_time", "post_id", "snapshot_at"),
    )


class PostComment(Base):
    """An individual comment on a social post with sentiment and bot detection signals."""
    __tablename__ = "post_comments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    post_id = Column(UUID(as_uuid=True), ForeignKey("social_posts.id", ondelete="CASCADE"), nullable=False)
    investigation_id = Column(UUID(as_uuid=True), ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False)

    author_handle = Column(String(256), nullable=True)
    commented_at = Column(DateTime(timezone=True), nullable=True)
    scraped_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    comment_text = Column(Text, nullable=True)
    sentiment_score = Column(Float, nullable=True, comment="-1.0 (hostile) to 1.0 (positive)")
    toxicity_score = Column(Float, nullable=True, comment="0.0 to 1.0")
    is_bot_suspected = Column(Boolean, nullable=True, default=False)
    language = Column(String(16), nullable=True)

    post = relationship("SocialPost", back_populates="comments")
    investigation = relationship("Investigation", back_populates="comments")

    __table_args__ = (
        Index("idx_comments_post", "post_id"),
        Index("idx_comments_investigation", "investigation_id"),
        Index("idx_comments_time", "commented_at"),
    )


class KnowledgeNode(Base):
    """An entity node in the investigation's knowledge graph."""
    __tablename__ = "knowledge_nodes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    investigation_id = Column(UUID(as_uuid=True), ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False)

    node_id = Column(String(256), nullable=False, comment="Deterministic ID e.g. person:narendra_modi")
    label = Column(String(512), nullable=False)
    category = Column(
        String(64), nullable=False,
        comment="threat | person | organization | location | article | social_post"
    )
    extra_data = Column(JSON, nullable=True, comment="Platform links, follower counts, etc.")
    degree = Column(Integer, nullable=True, default=0)

    investigation = relationship("Investigation", back_populates="knowledge_nodes")

    __table_args__ = (
        Index("idx_knode_investigation", "investigation_id"),
        UniqueConstraint("investigation_id", "node_id", name="uq_node_per_investigation"),
    )


class KnowledgeEdge(Base):
    """A directed relationship edge between two knowledge graph nodes."""
    __tablename__ = "knowledge_edges"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    investigation_id = Column(UUID(as_uuid=True), ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False)

    source_node_id = Column(String(256), nullable=False)
    target_node_id = Column(String(256), nullable=False)
    relation = Column(String(128), nullable=False, comment="POSTED_BY, MENTIONS, AFFILIATED_WITH, etc.")
    weight = Column(Float, nullable=True, default=1.0)

    investigation = relationship("Investigation", back_populates="knowledge_edges")

    __table_args__ = (
        Index("idx_kedge_investigation", "investigation_id"),
    )
