"""
Trinetra // Analytics API Routes.
Exposes endpoints for:
  1. Automated Demographic Profiling (/api/analytics/demographics/{investigation_id})
  2. Multi-Dimensional Emotion Timeline (/api/analytics/emotions-timeline/{investigation_id})
  3. FalkorDB Network Topology & KOL Centrality (/api/analytics/network-topology/{investigation_id})
  4. Sentiment Cascade Trace (/api/analytics/sentiment-cascade/{topic_name})
  5. Streaming Daemon Control (/api/analytics/daemon/...)
"""
import uuid
import logging
from typing import Dict, List, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.database import get_db
from app.admin.auth import require_role
from app.db.schemas import UserRole
from app.db.models_vault import Investigation, SocialPost, PostComment, DemographicProfile, NewsArticle
from app.services.analysis.emotion_engine import emotion_engine
from app.services.analysis.demographic_profiler import demographic_profiler
from app.services.analysis.network_topology import network_topology_engine
from app.services.analysis.temporal_analyzer import temporal_analyzer
from app.services.analysis.comment_analyzer import comment_analyzer
from app.services.streaming_daemon import streaming_daemon
import config

logger = logging.getLogger("trinetra.analytics_routes")
router = APIRouter(prefix="/api/analytics", tags=["analytics"])


class AddTargetRequest(BaseModel):
    platform: str
    target: str
    max_posts: int = 10


@router.get("/demographics/{investigation_id}")
async def get_demographics(investigation_id: str, db: AsyncSession = Depends(get_db)):
    """
    Get aggregate, anonymized follower demographics for an investigation.
    Returns age brackets, geographic distribution, language breakdown, and professional interest verticals.
    """
    try:
        inv_uuid = uuid.UUID(investigation_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid investigation ID format.")

    # 1. Check if cached DemographicProfile exists
    stmt = select(DemographicProfile).where(DemographicProfile.investigation_id == inv_uuid)
    existing_profile = (await db.execute(stmt)).scalar_one_or_none()

    if existing_profile:
        return {
            "investigation_id": investigation_id,
            "total_authors_analyzed": existing_profile.total_authors_analyzed,
            "age_distribution": existing_profile.age_distribution,
            "geographic_distribution": existing_profile.geographic_distribution,
            "language_distribution": existing_profile.language_distribution,
            "professional_interests": existing_profile.professional_interests,
            "cached": True,
        }

    # 2. Query posts and comments for author profiles
    post_stmt = select(SocialPost).where(SocialPost.investigation_id == inv_uuid)
    posts = (await db.execute(post_stmt)).scalars().all()

    comment_stmt = select(PostComment).where(PostComment.investigation_id == inv_uuid)
    comments = (await db.execute(comment_stmt)).scalars().all()

    if not posts and not comments:
        # Return synthetic empty baseline
        return {
            "investigation_id": investigation_id,
            "total_authors_analyzed": 0,
            "age_distribution": {},
            "geographic_distribution": {},
            "language_distribution": {},
            "professional_interests": {},
            "cached": False,
        }

    # Aggregate author text samples
    authors_dict: Dict[str, Dict[str, Any]] = {}
    for p in posts:
        h = (p.author_handle or "").lstrip("@#")
        if not h:
            continue
        if h not in authors_dict:
            authors_dict[h] = {
                "bio": "",
                "location": "",
                "text_samples": [],
                "account_created": "",
            }
        if p.content_text:
            authors_dict[h]["text_samples"].append(p.content_text)

    for c in comments:
        h = (c.author_handle or "").lstrip("@#")
        if not h:
            continue
        if h not in authors_dict:
            authors_dict[h] = {
                "bio": "",
                "location": "",
                "text_samples": [],
                "account_created": "",
            }
        if c.comment_text:
            authors_dict[h]["text_samples"].append(c.comment_text)

    # 3. Compute demographic profile
    profile = demographic_profiler.profile_audience(list(authors_dict.values()))

    # 4. Cache in PostgreSQL
    try:
        new_dp = DemographicProfile(
            investigation_id=inv_uuid,
            total_authors_analyzed=profile["total_authors_analyzed"],
            age_distribution=profile["age_distribution"],
            geographic_distribution=profile["geographic_distribution"],
            language_distribution=profile["language_distribution"],
            professional_interests=profile["professional_interests"],
        )
        db.add(new_dp)
        await db.commit()
    except Exception as e:
        logger.debug(f"Could not cache demographic profile: {e}")
        await db.rollback()

    return {
        "investigation_id": investigation_id,
        **profile,
        "cached": False,
    }


@router.get("/emotions-timeline/{investigation_id}")
async def get_emotions_timeline(
    investigation_id: str,
    bucket_hours: int = Query(4, ge=1, le=24),
    db: AsyncSession = Depends(get_db)
):
    """
    Get time-bucketed emotion fluctuations (sarcasm, anxiety, excitement, supportive, against)
    along the investigation chronology.
    """
    try:
        inv_uuid = uuid.UUID(investigation_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid investigation ID format.")

    post_stmt = select(SocialPost).where(SocialPost.investigation_id == inv_uuid)
    posts = (await db.execute(post_stmt)).scalars().all()

    comment_stmt = select(PostComment).where(PostComment.investigation_id == inv_uuid)
    comments = (await db.execute(comment_stmt)).scalars().all()

    items = []
    for p in posts:
        ts = p.posted_at or p.scraped_at
        items.append({
            "content_text": p.content_text or "",
            "posted_at": ts,
            "timestamp": ts,
        })
    for c in comments:
        ts = c.commented_at or c.scraped_at
        items.append({
            "comment_text": c.comment_text or "",
            "commented_at": ts,
            "timestamp": ts,
        })

    timeline = emotion_engine.analyze_corpus_timeline(items, bucket_hours=bucket_hours)

    # Backfill empty investigation emotion_timeline for faster future retrieval
    try:
        inv_stmt = select(Investigation).where(Investigation.id == inv_uuid)
        inv = (await db.execute(inv_stmt)).scalar_one_or_none()
        if inv and (not inv.emotion_timeline or len(inv.emotion_timeline) == 0) and timeline:
            inv.emotion_timeline = timeline
            await db.commit()
    except Exception as e:
        logger.debug(f"Could not backfill emotion_timeline: {e}")
        await db.rollback()

    return {
        "investigation_id": investigation_id,
        "bucket_hours": bucket_hours,
        "total_datapoints": len(items),
        "timeline": timeline,
        "tier_mode": getattr(config, "SENTIMENT_TIER_MODE", "HYBRID_3TIER"),
    }


@router.get("/network-topology/{investigation_id}")
async def get_network_topology(
    investigation_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get graph topology metrics: PageRank, Betweenness Centrality, In-Degree,
    KOL rankings, and Louvain community detection from FalkorDB.
    """
    topology = network_topology_engine.compute_full_topology()
    return {
        "investigation_id": investigation_id,
        **topology,
    }


@router.get("/sentiment-cascade/{topic_name}")
async def get_sentiment_cascade(topic_name: str):
    """
    Trace chronological dissemination lag and sentiment progression
    for a topic across FalkorDB nodes.
    """
    clean_topic = topic_name.strip()
    cascade = network_topology_engine.get_sentiment_cascade(clean_topic)
    return {
        "topic": clean_topic,
        "cascade_length": len(cascade),
        "cascade_steps": cascade,
    }


@router.get("/daemon/status")
async def get_daemon_status():
    """Get status of continuous ingestion streaming daemon."""
    return streaming_daemon.get_status()


@router.post("/daemon/targets", dependencies=[Depends(require_role(UserRole.SUPERUSER, UserRole.ANALYST))])
async def add_daemon_target(req: AddTargetRequest):
    """Register a new live tracking target with the streaming daemon."""
    streaming_daemon.add_target(req.platform, req.target, req.max_posts)
    return {"success": True, "target": f"{req.platform}:{req.target}"}


@router.get("/temporal-dynamics/{investigation_id}")
async def get_temporal_dynamics(
    investigation_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get mathematical temporal dynamics for an investigation:
    - Mathematical changepoints & narrative inflection shifts
    - Cross-platform propagation latency matrix (origin, lead/lag times)
    - Viral momentum and half-life decay forecasting (t1/2)
    - Organic vs raw sentiment astroturf divergence
    """
    try:
        inv_uuid = uuid.UUID(investigation_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid investigation ID format.")

    stmt = select(Investigation).where(Investigation.id == inv_uuid)
    inv = (await db.execute(stmt)).scalar_one_or_none()

    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found.")

    cached_temporal = inv.temporal_dynamics or {}
    cached_sentiment = inv.sentiment_overview or {}

    # If cached temporal already has platform_propagation and momentum_metrics, return directly
    if cached_temporal.get("platform_propagation") and cached_temporal.get("momentum_metrics"):
        return {
            "investigation_id": investigation_id,
            "target_query": inv.raw_query,
            "organic_sentiment": cached_sentiment.get("organic_sentiment", 0.0),
            "raw_sentiment": cached_sentiment.get("raw_sentiment", 0.0),
            "astroturf_divergence": cached_sentiment.get("astroturf_divergence", 0.0),
            "astroturf_skew_type": cached_sentiment.get("astroturf_skew_type", "NATURAL_CONSENSUS"),
            "temporal_dynamics": cached_temporal,
            "cached": True,
        }

    # Query records to compute fresh metrics
    post_stmt = select(SocialPost).where(SocialPost.investigation_id == inv_uuid)
    posts = (await db.execute(post_stmt)).scalars().all()

    comment_stmt = select(PostComment).where(PostComment.investigation_id == inv_uuid)
    comments = (await db.execute(comment_stmt)).scalars().all()

    news_stmt = select(NewsArticle).where(NewsArticle.investigation_id == inv_uuid)
    news = (await db.execute(news_stmt)).scalars().all()

    news_list = [
        {
            "published_at": n.published_at.isoformat() if n.published_at else None,
            "title": n.title,
            "summary": n.summary or n.full_text or "",
            "publisher_domain": n.publisher_domain,
            "url": n.url,
            "cluster_id": n.cluster_id,
        }
        for n in news
    ]

    posts_list = [
        {
            "posted_at": p.posted_at.isoformat() if p.posted_at else None,
            "platform": p.platform,
            "author_handle": p.author_handle,
            "content_text": p.content_text,
            "post_url": p.post_url,
            "sentiment_score": p.sentiment_score,
            "current_metrics": p.current_metrics or {},
        }
        for p in posts
    ]

    comments_list = [
        {
            "commented_at": c.commented_at.isoformat() if c.commented_at else None,
            "author_handle": c.author_handle,
            "comment_text": c.comment_text,
            "sentiment_score": c.sentiment_score,
            "is_bot_suspected": c.is_bot_suspected,
        }
        for c in comments
    ]

    fresh_temporal = temporal_analyzer.analyze_timeline(news_list, posts_list, comments_list)
    fresh_sentiment = comment_analyzer.analyze_comment_corpus(comments_list)

    try:
        inv.temporal_dynamics = fresh_temporal
        if "organic_sentiment" in fresh_sentiment:
            inv.sentiment_overview = fresh_sentiment
        await db.commit()
    except Exception as e:
        logger.debug(f"Could not update cached temporal dynamics: {e}")
        await db.rollback()

    return {
        "investigation_id": investigation_id,
        "target_query": inv.raw_query,
        "organic_sentiment": fresh_sentiment.get("organic_sentiment", 0.0),
        "raw_sentiment": fresh_sentiment.get("raw_sentiment", 0.0),
        "astroturf_divergence": fresh_sentiment.get("astroturf_divergence", 0.0),
        "astroturf_skew_type": fresh_sentiment.get("astroturf_skew_type", "NATURAL_CONSENSUS"),
        "temporal_dynamics": fresh_temporal,
        "cached": False,
    }


@router.get("/global-temporal-telemetry")
async def get_global_temporal_telemetry(db: AsyncSession = Depends(get_db)):
    """
    Get live, system-wide temporal telemetry & cross-platform cascade metrics
    aggregated across the most recent social posts, comments, and wire news.
    Powers the Cyber Command Dashboard with real-time operational momentum and astroturf metrics.
    """
    post_stmt = select(SocialPost).order_by(SocialPost.scraped_at.desc()).limit(150)
    posts = (await db.execute(post_stmt)).scalars().all()

    comment_stmt = select(PostComment).order_by(PostComment.scraped_at.desc()).limit(150)
    comments = (await db.execute(comment_stmt)).scalars().all()

    news_stmt = select(NewsArticle).order_by(NewsArticle.scraped_at.desc()).limit(80)
    news = (await db.execute(news_stmt)).scalars().all()

    news_list = [
        {
            "published_at": n.published_at.isoformat() if n.published_at else (n.scraped_at.isoformat() if n.scraped_at else None),
            "title": n.title,
            "summary": n.summary or "",
            "publisher_domain": n.publisher_domain,
            "url": n.url,
            "cluster_id": n.cluster_id,
        }
        for n in news
    ]

    posts_list = [
        {
            "posted_at": p.posted_at.isoformat() if p.posted_at else (p.scraped_at.isoformat() if p.scraped_at else None),
            "platform": p.platform,
            "author_handle": p.author_handle,
            "content_text": p.content_text,
            "post_url": p.post_url,
            "sentiment_score": p.sentiment_score,
            "current_metrics": p.current_metrics or {},
        }
        for p in posts
    ]

    comments_list = [
        {
            "commented_at": c.commented_at.isoformat() if c.commented_at else (c.scraped_at.isoformat() if c.scraped_at else None),
            "author_handle": c.author_handle,
            "comment_text": c.comment_text,
            "sentiment_score": c.sentiment_score,
            "is_bot_suspected": c.is_bot_suspected,
        }
        for c in comments
    ]

    temporal = temporal_analyzer.analyze_timeline(news_list, posts_list, comments_list)
    sentiment = comment_analyzer.analyze_comment_corpus(comments_list)

    return {
        "global_momentum": temporal.get("momentum_metrics", {}),
        "platform_cascade": temporal.get("platform_propagation", {}),
        "sentiment_integrity": {
            "organic_sentiment": sentiment.get("organic_sentiment", 0.0),
            "raw_sentiment": sentiment.get("raw_sentiment", 0.0),
            "astroturf_divergence": sentiment.get("astroturf_divergence", 0.0),
            "astroturf_skew_type": sentiment.get("astroturf_skew_type", "NATURAL_CONSENSUS"),
            "suspected_bot_ratio": sentiment.get("suspected_bot_ratio", 0.0),
            "organic_sentiment_distribution": sentiment.get("organic_sentiment_distribution", {}),
        },
        "active_inflections": temporal.get("changepoint_detection", {}),
        "total_records_analyzed": len(news_list) + len(posts_list) + len(comments_list),
    }
