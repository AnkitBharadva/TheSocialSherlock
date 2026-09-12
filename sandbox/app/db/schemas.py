"""
PostgreSQL table definitions using SQLAlchemy ORM.
Covers: Users (RBAC), Targets, Scan Results, Scan Logs, Chat History.
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Column, String, Text, Boolean, Integer, Float, DateTime,
    ForeignKey, JSON, Index, Enum as SAEnum
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.db.database import Base
import enum


# ─── Enums ────────────────────────────────────────────────────────────────────

class UserRole(str, enum.Enum):
    SUPERUSER = "superuser"
    ANALYST = "analyst"
    VIEWER = "viewer"


class PlatformType(str, enum.Enum):
    WEB = "web"
    DISCORD = "discord"
    TELEGRAM = "telegram"
    REDDIT = "reddit"
    YOUTUBE = "youtube"
    INSTAGRAM = "instagram"
    FACEBOOK = "facebook"
    TWITTER = "twitter"
    OTHER = "other"


class ScanStatus(str, enum.Enum):
    PENDING = "pending"
    CRAWLING = "crawling"
    CLASSIFYING = "classifying"
    PARSING = "parsing"
    NORMALIZING = "normalizing"
    STORING = "storing"
    VECTORIZING = "vectorizing"
    COMPLETED = "completed"
    FAILED = "failed"


# ─── Users ────────────────────────────────────────────────────────────────────

class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    username = Column(String(100), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(SAEnum(UserRole), default=UserRole.VIEWER, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    last_login = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    targets = relationship("Target", back_populates="created_by_user")
    scans = relationship("ScanResult", back_populates="triggered_by_user")


# ─── Targets (Managed URLs) ──────────────────────────────────────────────────

class Target(Base):
    __tablename__ = "targets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    url = Column(Text, nullable=False)
    platform = Column(SAEnum(PlatformType), default=PlatformType.WEB, nullable=False)
    label = Column(String(255), nullable=True)  # Human-friendly name
    is_active = Column(Boolean, default=True)
    schedule_cron = Column(String(100), nullable=True)  # e.g., "0 */6 * * *"
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    # Relationships
    created_by_user = relationship("User", back_populates="targets")
    scan_results = relationship("ScanResult", back_populates="target")

    __table_args__ = (
        Index("ix_targets_platform", "platform"),
        Index("ix_targets_active", "is_active"),
    )


# ─── Scan Results ────────────────────────────────────────────────────────────

class ScanResult(Base):
    __tablename__ = "scan_results"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    target_id = Column(UUID(as_uuid=True), ForeignKey("targets.id"), nullable=True)
    triggered_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    status = Column(SAEnum(ScanStatus), default=ScanStatus.PENDING, nullable=False)

    # Normalized OSINT data (the standardized JSON output)
    content_json = Column(JSON, nullable=True)

    # Key extracted fields (denormalized for quick queries)
    source_url = Column(Text, nullable=True)
    platform = Column(SAEnum(PlatformType), nullable=True)
    content_type = Column(String(50), nullable=True)  # html, image, video, etc.
    title = Column(Text, nullable=True)
    body_text = Column(Text, nullable=True)
    threat_score = Column(Float, default=0.0)
    content_hash = Column(String(64), nullable=True)  # SHA-256

    # Network intelligence
    network_intel = Column(JSON, nullable=True)

    # Media references (screenshot paths, extracted images, etc.)
    media_refs = Column(JSON, nullable=True)

    # Recursive Spider Tracking
    max_depth_reached = Column(Integer, default=0)
    spider_tree = Column(JSON, nullable=True)

    # Timestamps
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    completed_at = Column(DateTime(timezone=True), nullable=True)
    duration_seconds = Column(Float, nullable=True)

    # Relationships
    target = relationship("Target", back_populates="scan_results")
    triggered_by_user = relationship("User", back_populates="scans")
    logs = relationship("ScanLog", back_populates="scan_result")

    __table_args__ = (
        Index("ix_scan_results_status", "status"),
        Index("ix_scan_results_threat", "threat_score"),
        Index("ix_scan_results_created", "created_at"),
        Index("ix_scan_results_hash", "content_hash"),
    )


# ─── Scan Logs (Audit Trail) ─────────────────────────────────────────────────

class ScanLog(Base):
    __tablename__ = "scan_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    scan_id = Column(UUID(as_uuid=True), ForeignKey("scan_results.id"), nullable=False)
    node_name = Column(String(100), nullable=False)  # e.g., "crawler", "classifier"
    status = Column(String(50), nullable=False)  # "started", "completed", "failed"
    message = Column(Text, nullable=True)
    duration_ms = Column(Integer, nullable=True)
    error = Column(Text, nullable=True)
    log_metadata = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    # Relationships
    scan_result = relationship("ScanResult", back_populates="logs")


# ─── Chat History ─────────────────────────────────────────────────────────────

class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = Column(String(100), nullable=False, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    role = Column(String(20), nullable=False)  # "user" or "assistant"
    content = Column(Text, nullable=False)
    sources = Column(JSON, nullable=True)  # Retrieved doc references
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
