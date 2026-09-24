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
from app.db.models_vault import Investigation, SocialPost, PostComment, DemographicProfile
from app.services.analysis.emotion_engine import emotion_engine
from app.services.analysis.demographic_profiler import demographic_profiler
from app.services.analysis.network_topology import network_topology_engine
from app.services.streaming_daemon import streaming_daemon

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
        items.append({
            "content_text": p.content_text or "",
            "posted_at": p.posted_at or p.scraped_at,
        })
    for c in comments:
        items.append({
            "comment_text": c.comment_text or "",
            "commented_at": c.commented_at or c.scraped_at,
        })

    timeline = emotion_engine.analyze_corpus_timeline(items, bucket_hours=bucket_hours)

    return {
        "investigation_id": investigation_id,
        "bucket_hours": bucket_hours,
        "total_datapoints": len(items),
        "timeline": timeline,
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


@router.post("/daemon/targets")
async def add_daemon_target(req: AddTargetRequest):
    """Register a new live tracking target with the streaming daemon."""
    streaming_daemon.add_target(req.platform, req.target, req.max_posts)
    return {"success": True, "target": f"{req.platform}:{req.target}"}
