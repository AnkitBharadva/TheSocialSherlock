"""
Trinetra // Smart Investigation Cache Manager.
Handles query normalization, cache TTL verification, and instant dossier retrieval.
If a query was already investigated within the TTL window, returns the full
intelligence payload from PostgreSQL in < 200ms without re-scraping.
"""
import logging
import re
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional

logger = logging.getLogger("trinetra.cache")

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
    Gracefully falls back to raw alphanumeric tokens or raw lowercase if all tokens
    are filtered as stop-words, preventing empty-string cache collisions.

    Example: "What is the ISRO Gaganyaan Mission Update?" → "gaganyaan isro mission"
    """
    clean_raw = raw_query.lower().strip()
    if not clean_raw:
        return ""
    # Remove punctuation except hyphens and underscores (useful in handles)
    text = re.sub(r"[^\w\s\-]", "", clean_raw)
    raw_tokens = [t for t in text.split() if t]
    tokens = [t for t in raw_tokens if t not in STOP_WORDS and len(t) > 1]

    # Fallback to raw tokens if all were filtered (e.g. acronyms or queries with stop words only)
    if not tokens:
        tokens = raw_tokens if raw_tokens else [clean_raw]

    # Sort for deterministic matching
    tokens.sort()
    return " ".join(tokens)


class InvestigationCacheManager:
    """Manages the investigation cache lifecycle."""

    def __init__(self, ttl_hours: int = None):
        self.ttl_hours = ttl_hours or config.CACHE_TTL_HOURS

    async def find_cached(
        self, session: AsyncSession, raw_query: str, engine: Optional[str] = None
    ) -> Optional[dict]:
        """
        Check if a fresh investigation exists for this query.
        Returns a complete dossier dict if cache hit, None if miss.
        If engine == 'osam', only returns a cache hit if an Osam-completed investigation exists.
        """
        norm = normalize_query(raw_query)
        if not norm:
            return None
        cutoff = datetime.now(timezone.utc) - timedelta(hours=self.ttl_hours)

        stmt = (
            select(Investigation)
            .where(
                Investigation.normalized_query == norm,
                Investigation.status == "COMPLETED",
                Investigation.last_scraped_at > cutoff,
            )
            .order_by(Investigation.last_scraped_at.desc())
        )
        result = await session.execute(stmt)
        candidates = result.scalars().all()

        if not candidates:
            return None

        target_inv = None
        if engine == "osam":
            for inv in candidates:
                dt = inv.dissemination_timeline or {}
                if dt.get("engine") == "osam" or (inv.raw_query and "osam" in inv.raw_query.lower()):
                    target_inv = inv
                    break
            if not target_inv:
                return None  # Trigger fresh Osam fleet scrape
        else:
            target_inv = candidates[0]

        # Load the full dossier
        return await self._build_dossier(session, target_inv)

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

        # Dynamic On-Demand Synthesis: if executive brief or knowledge graph is missing for a populated dossier, synthesize now (never interrupt in-flight pipelines)
        if (not investigation.executive_brief or not investigation.knowledge_graph_data) and (posts or articles) and investigation.status not in ("STARTED", "SCRAPING", "ANALYZING"):
            try:
                from app.services.analysis.graph_builder import graph_builder
                from app.services.analysis.temporal_analyzer import temporal_analyzer
                from app.services.analysis.topic_clusterer import topic_clusterer
                from app.services.analysis.comment_analyzer import comment_analyzer
                from app.services.analysis.rag_engine import rag_engine
                from app.scrapers.news.news_engine import news_engine
                from app.scrapers.dork.dork_engine import dork_engine

                clean_q = investigation.raw_query.replace("Target Deep Scrape:", "").replace("Fleet Scrape:", "").strip(" '\"()@#")

                # Fetch wire news if 0 articles exist
                if len(articles) == 0 and len(clean_q) > 2:
                    try:
                        raw_news = await news_engine.search_google_news_rss(clean_q, limit=5)
                        for a in raw_news:
                            na = NewsArticle(
                                investigation_id=inv_id,
                                title=a.get("title", ""),
                                url=a.get("url", ""),
                                publisher_domain=a.get("publisher_domain"),
                                published_at=a.get("published_at"),
                                summary=a.get("summary"),
                            )
                            session.add(na)
                        await session.flush()
                        news_res = await session.execute(
                            select(NewsArticle).where(NewsArticle.investigation_id == inv_id)
                        )
                        articles = news_res.scalars().all()
                    except Exception as ne:
                        logger.debug("Supplemental news fetch error: %s", ne)

                # Fetch dork artifacts if missing
                if not dork_artifacts and len(clean_q) > 2:
                    try:
                        dork_artifacts = await dork_engine.execute_dork_matrix(
                            [f"{clean_q} filetype:pdf", f"{clean_q} site:gov.in"], max_results_per_dork=3
                        )
                        timeline["dork_artifacts"] = dork_artifacts
                    except Exception as de:
                        logger.debug("Supplemental dork error: %s", de)

                art_dicts = [{"id": str(a.id), "title": a.title, "url": a.url, "publisher_domain": a.publisher_domain, "summary": a.summary} for a in articles]
                post_dicts = [{"id": str(p.id), "platform": p.platform, "author_handle": p.author_handle, "content_text": p.content_text, "current_metrics": p.current_metrics, "sentiment_score": p.sentiment_score} for p in posts]
                comm_dicts = [{"id": str(c.id), "author_handle": c.author_handle, "comment_text": c.comment_text, "sentiment_score": c.sentiment_score} for c in comments]

                sentiment_overview = comment_analyzer.analyze_comment_corpus(comm_dicts)
                temporal_dynamics = temporal_analyzer.analyze_timeline(art_dicts, post_dicts, comm_dicts, bucket_hours=4)
                graph_data = graph_builder.build_graph(clean_q, art_dicts, post_dicts, [])
                thematic_clusters = topic_clusterer.cluster_investigation(clean_q, art_dicts, post_dicts, dork_artifacts)

                brief = await rag_engine.generate_brief(
                    clean_q,
                    art_dicts,
                    post_dicts,
                    sentiment_overview,
                    temporal_dynamics,
                    dork_artifacts=dork_artifacts,
                )

                # Persist nodes and edges to DB if none exist
                if not nodes and graph_data.get("nodes"):
                    for n in graph_data["nodes"]:
                        session.add(KnowledgeNode(
                            investigation_id=inv_id,
                            node_id=n["id"],
                            label=n["label"],
                            category=n["category"],
                            degree=n["degree"],
                            extra_data=n.get("metadata"),
                        ))
                    for e in graph_data.get("edges", []):
                        session.add(KnowledgeEdge(
                            investigation_id=inv_id,
                            source_node_id=e["source"],
                            target_node_id=e["target"],
                            relation=e["relation"],
                            weight=e["weight"],
                        ))

                timeline["thematic_clusters"] = thematic_clusters
                investigation.status = "COMPLETED"
                investigation.executive_brief = brief
                investigation.sentiment_overview = sentiment_overview
                investigation.temporal_dynamics = temporal_dynamics
                investigation.dissemination_timeline = timeline
                investigation.knowledge_graph_data = graph_data
                await session.commit()
                logger.info("Self-healing synthesis completed and persisted for investigation %s", inv_id)

            except Exception as se:
                logger.warning("Self-healing synthesis failed for %s: %s", inv_id, se)

        # Safely deserialize knowledge_graph and network_topology if stored as raw JSON strings
        kg_data = investigation.knowledge_graph_data
        if isinstance(kg_data, str):
            try:
                kg_data = json.loads(kg_data)
            except Exception:
                pass
        if not kg_data or not isinstance(kg_data, dict):
            kg_data = {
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
            }

        nt_data = investigation.network_topology
        if isinstance(nt_data, str):
            try:
                nt_data = json.loads(nt_data)
            except Exception:
                pass
        if not nt_data or not isinstance(nt_data, dict):
            try:
                from app.services.analysis.network_topology import network_topology_engine
                nt_data = network_topology_engine.compute_full_topology()
            except Exception:
                nt_data = {}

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
            "network_topology": nt_data,
            "dissemination_timeline": timeline,
            "dork_artifacts": dork_artifacts,
            "thematic_clusters": thematic_clusters,
            "knowledge_graph": kg_data,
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
                    "media_assets": p.media_assets or [],
                    "current_metrics": p.current_metrics or {},
                    "sentiment_score": p.sentiment_score,
                    "emotion_scores": p.emotion_scores or {},
                    "primary_emotion": p.primary_emotion or "neutral",
                    "author_demographics": p.author_demographics or {},
                    "multimodal_context": p.multimodal_context,
                    "visual_analysis": p.visual_analysis,
                    "ocr_text": p.ocr_text,
                    "audio_transcript": p.audio_transcript,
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
