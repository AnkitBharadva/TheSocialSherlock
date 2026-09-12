"""
Data models for Trinetra Master Orchestrator and Scraping Manifest Contract.
"""

from __future__ import annotations
import hashlib
import uuid
from enum import Enum
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field


class MissionStatus(str, Enum):
    INITIALIZING = "INITIALIZING"
    DISCOVERING = "DISCOVERING"
    STAGED_AWAITING_AUTHORIZATION = "STAGED_AWAITING_AUTHORIZATION"
    SCRAPING = "SCRAPING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    ABORTED = "ABORTED"


class TargetScrapeStatus(str, Enum):
    PENDING = "pending"
    AUTHORIZED = "authorized"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class ScrapeParameters(BaseModel):
    """Execution parameters for an individual scraping job in Osam."""
    max_posts: int = Field(default=15, ge=1, le=1000)
    max_comments: int = Field(default=10, ge=0, le=5000)
    download_media: bool = True
    workers: int = Field(default=2, ge=1, le=10)
    proxy_url: Optional[str] = None
    pacing: str = Field(default="balanced", description="stealth | balanced | turbo")
    scrape_stories: bool = False
    scrape_highlights: bool = False


class AccountTarget(BaseModel):
    """Discovered candidate social account staged in the Scraping Manifest."""
    id: str = Field(default_factory=lambda: f"tgt_{uuid.uuid4().hex[:10]}")
    entity_id: Optional[str] = None
    entity_name: str
    entity_type: str = "PERSON"  # PERSON, ORG, POLITICAL_PARTY, etc.
    platform: str  # x, telegram, instagram, facebook, reddit, youtube
    handle: str
    profile_url: str
    confidence_score: float = 0.0
    confidence_tier: str = "C"  # A, B, C
    discovery_evidence: str = "Extracted during OSINT discovery"
    
    # Human Command Gate Flag: MUST be explicitly set to True by operator
    authorized_to_scrape: bool = False
    
    # Scrape execution settings & telemetry
    scrape_parameters: ScrapeParameters = Field(default_factory=ScrapeParameters)
    job_id: Optional[str] = None
    scrape_status: TargetScrapeStatus = TargetScrapeStatus.PENDING
    scraped_at: Optional[datetime] = None
    posts_scraped: int = 0
    comments_scraped: int = 0
    media_downloaded: int = 0
    error_message: Optional[str] = None

    @classmethod
    def create(
        cls,
        entity_name: str,
        platform: str,
        handle: str,
        profile_url: str,
        confidence_score: float = 0.0,
        confidence_tier: str = "C",
        discovery_evidence: str = "",
        entity_type: str = "PERSON",
        entity_id: Optional[str] = None,
        default_params: Optional[ScrapeParameters] = None
    ) -> AccountTarget:
        clean_handle = handle.strip().lstrip("@").rstrip("/")
        raw_id = f"{entity_name}_{platform}_{clean_handle}".lower()
        target_id = f"tgt_{hashlib.sha256(raw_id.encode('utf-8')).hexdigest()[:12]}"
        return cls(
            id=target_id,
            entity_id=entity_id,
            entity_name=entity_name,
            entity_type=entity_type,
            platform=platform.lower(),
            handle=clean_handle,
            profile_url=profile_url or f"https://{platform.lower()}.com/{clean_handle}",
            confidence_score=round(confidence_score, 2),
            confidence_tier=confidence_tier,
            discovery_evidence=discovery_evidence or "Resolved from authoritative sources",
            authorized_to_scrape=False,
            scrape_parameters=default_params or ScrapeParameters()
        )


class ScrapingManifest(BaseModel):
    """
    The Single Shared Contract between news_aggregator_agent and Osam.
    Holds all staged candidate accounts, authorization status, and execution telemetry.
    """
    mission_id: str = Field(default_factory=lambda: f"mis_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}")
    keyword: str
    status: MissionStatus = MissionStatus.STAGED_AWAITING_AUTHORIZATION
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    accounts: List[AccountTarget] = Field(default_factory=list)
    
    # Progress & metrics
    total_accounts_discovered: int = 0
    total_accounts_authorized: int = 0
    total_accounts_scraped: int = 0
    total_posts_captured: int = 0
    total_comments_captured: int = 0
    metadata: Dict[str, Any] = Field(default_factory=dict)

    def refresh_counts(self) -> None:
        self.total_accounts_discovered = len(self.accounts)
        self.total_accounts_authorized = sum(1 for a in self.accounts if a.authorized_to_scrape)
        self.total_accounts_scraped = sum(1 for a in self.accounts if a.scrape_status == TargetScrapeStatus.COMPLETED)
        self.total_posts_captured = sum(a.posts_scraped for a in self.accounts)
        self.total_comments_captured = sum(a.comments_scraped for a in self.accounts)
        self.updated_at = datetime.now(timezone.utc)


class MasterConfigModel(BaseModel):
    """Complete dynamic configuration model editable via Master Dashboard."""
    # Network Endpoints
    news_agent_url: str = "http://127.0.0.1:8000"
    osam_url: str = "http://127.0.0.1:8080"
    master_port: int = 8500
    manifest_dir: str = "D:/trinetra/data/manifests"
    
    # Fleet Scraping Defaults
    default_max_posts: int = 15
    default_max_comments: int = 10
    default_concurrency: int = 2
    download_media: bool = True
    pacing_preset: str = "balanced"  # stealth, balanced, turbo
    default_proxy_url: Optional[str] = None
    
    # Discovery & LLM Governance
    default_article_limit: int = 15
    ingestion_concurrency: int = 5
    llm_provider: str = "groq"  # groq, ollama, heuristic
    groq_model: str = "llama-3.3-70b-versatile"
    ollama_model: str = "qwen2.5:7b"
    ollama_base_url: str = "http://localhost:11434"
    
    # Gating Thresholds
    auto_commit_threshold: float = 0.85
    review_queue_threshold: float = 0.50
    jaccard_threshold: float = 0.85
    
    # API Keys
    groq_api_key: Optional[str] = None
    newsapi_key: Optional[str] = None
    brave_search_api_key: Optional[str] = None
