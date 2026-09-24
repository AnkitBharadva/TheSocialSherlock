"""
Trinetra // Smart Investigation Cache Manager.
Handles query normalization, cache TTL verification, and instant dossier retrieval.
If a query was already investigated within the TTL window, returns the full
intelligence payload from PostgreSQL in < 200ms without re-scraping.
"""
import re
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models_vault import (
    Investigation, NewsArticle, SocialPost, PostComment,
    EngagementHistory, KnowledgeNode, KnowledgeEdge
)

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import config


# ─── Stop words stripped during query normalization ───────────────────────────
STOP_WORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
    "in", "on", "at", "to", "for", "of", "with", "by", "from", "as",
    "into", "through", "during", "before", "after", "above", "below",
    "and", "but", "or", "nor", "not", "so", "yet", "both", "either",
    "neither", "each", "every", "all", "any", "few", "more", "most",
    "other", "some", "such", "no", "only", "own", "same", "than",
    "too", "very", "just", "about", "what", "which", "who", "whom",
    "this", "that", "these", "those", "i", "me", "my", "we", "our",
    "you", "your", "he", "him", "his", "she", "her", "it", "its",
    "they", "them", "their", "do", "does", "did", "have", "has", "had",
    "will", "would", "shall", "should", "may", "might", "can", "could",
    "update", "latest", "news", "show", "tell", "find", "search",
    "get", "give", "me", "please",
}


def normalize_query(raw_query: str) -> str:
    """
    Normalize a user query into a canonical, cache-friendly form.
    Steps: lowercase → strip punctuation → remove stop words → sort tokens → join.

    Example: "What is the ISRO Gaganyaan Mission Update?" → "gaganyaan isro mission"
    """
    text = raw_query.lower().strip()
    # Remove punctuation except hyphens and underscores (useful in handles)
    text = re.sub(r"[^\w\s\-]", "", text)
    # Tokenize and filter
    tokens = [t for t in text.split() if t not in STOP_WORDS and len(t) > 1]
    # Sort for deterministic matching
    tokens.sort()
    return " ".join(tokens)


class InvestigationCacheManager:
    """Manages the investigation cache lifecycle."""

    def __init__(self, ttl_hours: int = None):
        self.ttl_hours = ttl_hours or config.CACHE_TTL_HOURS

    async def find_cached(
        self, session: AsyncSession, raw_query: str
    ) -> Optional[dict]:
        """
        Check if a fresh investigation exists for this query.
        Returns a complete dossier dict if cache hit, None if miss.
        """
        norm = normalize_query(raw_query)
        cutoff = datetime.now(timezone.utc) - timedelta(hours=self.ttl_hours)

        stmt = (
            select(Investigation)
            .where(
                Investigation.normalized_query == norm,
                Investigation.status == "COMPLETED",
                Investigation.last_scraped_at > cutoff,
            )
            .order_by(Investigation.last_scraped_at.desc())
            .limit(1)
        )
        result = await session.execute(stmt)
        investigation = result.scalar_one_or_none()

        if investigation is None:
            return None

        # Load the full dossier
        return await self._build_dossier(session, investigation)

    async def create_investigation(
        self, session: AsyncSession, raw_query: str
    ) -> Investigation:
        """Create a new pending investigation for the given query."""
        investigation = Investigation(
            raw_query=raw_query,
            normalized_query=normalize_query(raw_query),
            status="PENDING",
        )
        session.add(investigation)
        await session.flush()  # Get the ID
        return investigation

    async def mark_completed(
        self, session: AsyncSession, investigation_id: uuid.UUID,
        executive_brief: dict = None,
        sentiment_overview: dict = None,
        temporal_dynamics: dict = None,
        dissemination_timeline: dict = None,
        knowledge_graph_data: dict = None,
    ):
        """Mark an investigation as completed and store pre-computed analysis."""
        stmt = select(Investigation).where(Investigation.id == investigation_id)
        result = await session.execute(stmt)
        inv = result.scalar_one()

        inv.status = "COMPLETED"
        inv.last_scraped_at = datetime.now(timezone.utc)
        inv.executive_brief = executive_brief
        inv.sentiment_overview = sentiment_overview
        inv.temporal_dynamics = temporal_dynamics
        inv.dissemination_timeline = dissemination_timeline
        inv.knowledge_graph_data = knowledge_graph_data

        await session.flush()

    async def _build_dossier(
        self, session: AsyncSession, investigation: Investigation
    ) -> dict:
        """
        Assemble the complete intelligence dossier from PostgreSQL.
        This is what gets returned in < 200ms on a cache hit.
        """
        inv_id = investigation.id

        # Load news articles
        news_result = await session.execute(
            select(NewsArticle)
            .where(NewsArticle.investigation_id == inv_id)
            .order_by(NewsArticle.published_at.desc().nullslast())
        )
        articles = news_result.scalars().all()

        # Load social posts
        posts_result = await session.execute(
            select(SocialPost)
            .where(SocialPost.investigation_id == inv_id)
            .order_by(SocialPost.posted_at.desc().nullslast())
        )
        posts = posts_result.scalars().all()

        # Load comments
        comments_result = await session.execute(
            select(PostComment)
            .where(PostComment.investigation_id == inv_id)
            .order_by(PostComment.commented_at.asc().nullslast())
        )
        comments = comments_result.scalars().all()

        # Load knowledge graph
        nodes_result = await session.execute(
            select(KnowledgeNode).where(KnowledgeNode.investigation_id == inv_id)
        )
        nodes = nodes_result.scalars().all()

        edges_result = await session.execute(
            select(KnowledgeEdge).where(KnowledgeEdge.investigation_id == inv_id)
        )
        edges = edges_result.scalars().all()

        def _dt(dt_val):
            return dt_val.isoformat() if dt_val else None

        timeline = investigation.dissemination_timeline or {}
        dork_artifacts = timeline.get("dork_artifacts", [])
        thematic_clusters = timeline.get("thematic_clusters", [])

        # Self-healing cache: if cached thematic_clusters contain static astronaut titles for non-space query, re-cluster
        if thematic_clusters:
            first_title = (thematic_clusters[0].get("title") or thematic_clusters[0].get("topic_title", "")).lower()
            q_lower = investigation.raw_query.lower()
            is_space = any(w in q_lower for w in ["astronaut", "isro", "nasa", "gaganyaan", "space", "rocket", "satellite"])
            if not is_space and "astronaut" in first_title:
                from app.services.analysis.topic_clusterer import topic_clusterer
                thematic_clusters = topic_clusterer.cluster_investigation(
                    investigation.raw_query,
                    news_articles=[{"id": str(a.id), "title": a.title, "url": a.url, "publisher_domain": a.publisher_domain, "summary": a.summary, "threat_score": a.threat_score} for a in articles],
                    social_posts=[{"id": str(p.id), "author_handle": p.author_handle, "content_text": p.content_text, "platform": p.platform, "post_url": p.post_url, "current_metrics": p.current_metrics} for p in posts],
                    dork_artifacts=dork_artifacts
                )
                timeline["thematic_clusters"] = thematic_clusters
                investigation.dissemination_timeline = timeline
                await session.commit()

        return {
            "investigation": {
                "id": str(investigation.id),
                "raw_query": investigation.raw_query,
                "normalized_query": investigation.normalized_query,
                "status": investigation.status,
                "created_at": _dt(investigation.created_at),
                "last_scraped_at": _dt(investigation.last_scraped_at),
                "cache_hit": True,
            },
            "executive_brief": investigation.executive_brief,
            "sentiment_overview": investigation.sentiment_overview,
            "temporal_dynamics": investigation.temporal_dynamics,
            "emotion_timeline": investigation.emotion_timeline or [],
            "demographic_summary": investigation.demographic_summary or {},
            "network_topology": investigation.network_topology or {},
            "dissemination_timeline": timeline,
            "dork_artifacts": dork_artifacts,
            "thematic_clusters": thematic_clusters,
            "knowledge_graph": investigation.knowledge_graph_data or {
                "nodes": [
                    {
                        "id": n.node_id, "label": n.label,
                        "category": n.category, "degree": n.degree,
                        "extra_data": n.extra_data,
                    }
                    for n in nodes
                ],
                "edges": [
                    {
                        "source": e.source_node_id, "target": e.target_node_id,
                        "relation": e.relation, "weight": e.weight,
                    }
                    for e in edges
                ],
            },
            "news_articles": [
                {
                    "id": str(a.id),
                    "title": a.title,
                    "url": a.url,
                    "publisher_domain": a.publisher_domain,
                    "published_at": _dt(a.published_at),
                    "scraped_at": _dt(a.scraped_at),
                    "summary": a.summary,
                    "threat_score": a.threat_score,
                    "cluster_id": a.cluster_id,
                    "extracted_quotes": a.extracted_quotes,
                }
                for a in articles
            ],
            "social_posts": [
                {
                    "id": str(p.id),
                    "platform": p.platform,
                    "post_id": p.post_id,
                    "author_handle": p.author_handle,
                    "author_name": p.author_name,
                    "author_avatar_url": p.author_avatar_url,
                    "post_url": p.post_url,
                    "posted_at": _dt(p.posted_at),
                    "scraped_at": _dt(p.scraped_at),
                    "content_text": p.content_text,
                    "media_assets": p.media_assets,
                    "current_metrics": p.current_metrics,
                    "sentiment_score": p.sentiment_score,
                }
                for p in posts
            ],
            "comments": [
                {
                    "id": str(c.id),
                    "post_id": str(c.post_id),
                    "author_handle": c.author_handle,
                    "commented_at": _dt(c.commented_at),
                    "scraped_at": _dt(c.scraped_at),
                    "comment_text": c.comment_text,
                    "sentiment_score": c.sentiment_score,
                    "toxicity_score": c.toxicity_score,
                    "is_bot_suspected": c.is_bot_suspected,
                    "language": c.language,
                }
                for c in comments
            ],
        }


# Singleton instance
cache_manager = InvestigationCacheManager()
