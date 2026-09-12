"""
Article and Ingestion Data Models.
"""

from __future__ import annotations
import hashlib
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field


class TemporalMetadata(BaseModel):
    """Normalized temporal anchor information."""
    published_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Explicit ISO 8601 UTC timestamp."
    )
    normalized_date_str: str = Field(
        ...,
        description="Canonical ISO 8601 string: YYYY-MM-DDTHH:MM:SSZ"
    )
    is_relative: bool = Field(
        default=False,
        description="Whether original raw date was relative ('yesterday', '2 hours ago')."
    )
    original_str: Optional[str] = Field(
        default=None,
        description="Raw timestamp as extracted from source."
    )
    extracted_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


class RawArticle(BaseModel):
    """Raw unprocessed article entry from feed or search."""
    url: str
    title: str
    source_name: str
    source_domain: Optional[str] = None
    source_type: str = "rss"  # "rss", "newsapi", "gnews", "direct"
    raw_summary: Optional[str] = None
    raw_html: Optional[str] = None
    raw_published: Optional[str] = None
    discovered_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @property
    def url_hash(self) -> str:
        return hashlib.sha256(self.url.encode("utf-8")).hexdigest()[:16]


class ProcessedArticle(BaseModel):
    """Full-text parsed and temporally normalized article."""
    article_id: str
    url: str
    title: str
    author: Optional[str] = None
    source_name: str
    source_domain: str
    published_at: datetime
    published_iso: str
    body_text: str
    clean_markdown: Optional[str] = None
    word_count: int
    language: str = "en"
    minhash_signature: Optional[List[int]] = None
    simhash_value: Optional[int] = None
    cluster_id: Optional[str] = None
    extracted_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def generate_id(cls, url: str, published_iso: str) -> str:
        payload = f"{url}_{published_iso}"
        return f"art_{hashlib.sha256(payload.encode('utf-8')).hexdigest()[:16]}"


class StoryCluster(BaseModel):
    """
    Near-Duplicate Story Cluster.
    Folds multiple duplicate/reprinted news stories into a single canonical cluster,
    incrementing citation weight instead of reprocessing duplicates.
    """
    cluster_id: str
    canonical_article_id: str
    canonical_title: str
    canonical_url: str
    canonical_domain: str
    article_ids: List[str] = Field(default_factory=list)
    source_domains: List[str] = Field(default_factory=list)
    citation_weight: int = 1
    first_seen_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    minhash_signature: Optional[List[int]] = None
    summary: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

    def add_duplicate(self, article: ProcessedArticle) -> None:
        """Fold duplicate article into this cluster."""
        if article.article_id not in self.article_ids:
            self.article_ids.append(article.article_id)
            self.citation_weight += 1
        if article.source_domain not in self.source_domains:
            self.source_domains.append(article.source_domain)
        self.last_updated_at = datetime.now(timezone.utc)
