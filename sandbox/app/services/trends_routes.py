"""
Trinetra // Real-Time Trend & Topic Detection Routes.
Exposes endpoints for:
  - Live trending topic ranking & chronological trajectories (Way 2: Autonomous Discovery)
  - Keyword trend & sub-topic micro-clustering (Way 1: Search-Driven Analysis)
  - Immediate background sweeps & refreshes
  - Post timeline exploration
  - One-click Osam deep scrape triggers
"""
import re
from fastapi import APIRouter, HTTPException, BackgroundTasks, Query, Depends
from app.admin.auth import require_role, get_current_user
from app.db.schemas import UserRole
from pydantic import BaseModel
from typing import Dict, Any, Optional, List

from app.services.analysis.semantic_trend_engine import global_semantic_engine
from app.services.analysis.search_trend_analyzer import global_search_trend_analyzer
from app.services.analysis.trend_store import global_trend_store
from app.scrapers.social.osam_bridge import osam_bridge

router = APIRouter(prefix="/api/trends", tags=["trends"])


def clean_trend_search_target(raw_target: str) -> str:
    """Sanitizes multi-word headlines into high-recall entity and keyword search queries."""
    target = raw_target.strip().strip('"\'')
    if not target or target.startswith(("#", "@")):
        return target

    # Strip prefixes like "Breaking: Live Updates - ", "Breaking News:", "Watch:", "Report:"
    for _ in range(2):
        target = re.sub(r'^(breaking(\s*news)?|live(\s*updates?)?|watch|video|report|exclusive|just\s*in)[\s:|\-–—]+', '', target, flags=re.I).strip()

    # Strip trailing news organization / site branding at the END of headlines (e.g. " - BBC News", " - CNN", " | Reuters")
    target = re.sub(r'\s+[-–—|]\s+[A-Za-z0-9\s.]{2,30}$', '', target).strip()

    if ":" in target:
        target = target.split(":")[0].strip()

    clean_text = re.sub(r'["\'`“”‘’«»()\[\]{}]', '', target)
    words = clean_text.split()
    if len(words) <= 4:
        return " ".join(words)

    STOP_WORDS = {
        "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for",
        "of", "with", "by", "from", "up", "about", "into", "over", "after",
        "is", "are", "was", "were", "be", "been", "being", "have", "has", "had",
        "do", "does", "did", "this", "that", "these", "those", "it", "its", "as"
    }

    # Extract core meaningful non-stop words (entities and actions)
    significant = [w for w in words if w.lower() not in STOP_WORDS]
    if len(significant) >= 2:
        return " ".join(significant[:4])
    else:
        res = words[:4]
        while res and res[-1].lower() in STOP_WORDS:
            res.pop()
        return " ".join(res or words[:3])



class KeywordSearchRequest(BaseModel):
    keyword: str
    limit: Optional[int] = 40


@router.get("/live")
async def get_live_trends():
    """
    Way 2 (Autonomous Discovery):
    Return currently ranked real-time semantic trends, velocity derivatives,
    chronological milestones, and virality predictions from PostgreSQL Vault.
    """
    data = await global_semantic_engine.get_cached_trends()
    if not data.get("trends"):
        # If cache is empty (first boot), run initial sweep
        trends = await global_semantic_engine.run_trend_detection_cycle()
        data = await global_semantic_engine.get_cached_trends()
    return data


@router.post("/refresh", dependencies=[Depends(require_role(UserRole.SUPERUSER, UserRole.ANALYST))])
async def refresh_trends(background_tasks: BackgroundTasks):
    """Trigger an immediate multi-platform sweep and recalculate semantic trend trajectories."""
    trends = await global_semantic_engine.run_trend_detection_cycle()
    return {
        "success": True,
        "message": f"Semantic sweep complete. Ranked {len(trends)} trending topics.",
        "trends": trends,
    }


@router.post("/search-analyze")
async def search_analyze_keyword(req: KeywordSearchRequest):
    """
    Way 1 (Search-Driven Trend Detection):
    Given a search keyword (e.g. 'DeepSeek', 'Nvidia', 'Election'),
    identify matching real-time macro-trends, compute sub-topic micro-clusters,
    build a chronological narrative timeline, and measure sentiment trajectory/drift.
    """
    if not req.keyword or not req.keyword.strip():
        raise HTTPException(status_code=400, detail="Keyword cannot be empty")
    
    result = await global_search_trend_analyzer.analyze_keyword(req.keyword, limit=req.limit or 40)
    return result


# ── Dynamic Ingestion Source Configuration Routes ─────────────────────────────

from app.services.analysis.trend_source_manager import global_source_manager


class AddSourceRequest(BaseModel):
    platform: str
    name: str
    target: str
    target_type: Optional[str] = "channel"
    category: Optional[str] = "General"
    enabled: Optional[bool] = True


class ToggleSourceRequest(BaseModel):
    enabled: Optional[bool] = None


@router.get("/sources")
async def list_trend_sources(platform: Optional[str] = Query(None)):
    """List all configured ingestion channels/sources with platform counts."""
    sources = global_source_manager.get_sources(platform=platform)
    all_sources = global_source_manager.get_sources()

    # Calculate platform breakdown
    breakdown = {}
    enabled_count = 0
    for s in all_sources:
        p = s.get("platform", "other")
        breakdown[p] = breakdown.get(p, 0) + 1
        if s.get("enabled", True):
            enabled_count += 1

    return {
        "sources": sources,
        "total": len(sources),
        "total_enabled": enabled_count,
        "breakdown": breakdown,
    }


@router.post("/sources", dependencies=[Depends(require_role(UserRole.SUPERUSER, UserRole.ANALYST))])
async def add_trend_source(req: AddSourceRequest):
    """Add a new ingestion channel/source dynamically."""
    if not req.platform or not req.target:
        raise HTTPException(status_code=400, detail="platform and target are required")

    new_source = global_source_manager.add_source(
        platform=req.platform,
        name=req.name or req.target,
        target=req.target,
        target_type=req.target_type or "channel",
        category=req.category or "General",
        enabled=req.enabled if req.enabled is not None else True,
    )
    return {
        "success": True,
        "message": f"Added {req.platform} source '{new_source['name']}'",
        "source": new_source,
    }


@router.patch("/sources/{source_id}/toggle", dependencies=[Depends(require_role(UserRole.SUPERUSER, UserRole.ANALYST))])
async def toggle_trend_source(source_id: str, req: ToggleSourceRequest):
    """Toggle or update enabled state of an ingestion source."""
    updated = global_source_manager.toggle_source(source_id, enabled=req.enabled)
    if not updated:
        raise HTTPException(status_code=404, detail="Source not found")
    return {
        "success": True,
        "message": f"Source '{updated['name']}' is now {'enabled' if updated['enabled'] else 'disabled'}",
        "source": updated,
    }


@router.delete("/sources/{source_id}", dependencies=[Depends(require_role(UserRole.SUPERUSER, UserRole.ANALYST))])
async def delete_trend_source(source_id: str):
    """Delete an ingestion source."""
    deleted = global_source_manager.delete_source(source_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Source not found")
    return {
        "success": True,
        "message": f"Source {source_id} removed",
    }


@router.post("/sources/reset", dependencies=[Depends(require_role(UserRole.SUPERUSER, UserRole.ANALYST))])
async def reset_trend_sources():
    """Reset all ingestion sources to default fleet."""
    sources = global_source_manager.reset_to_defaults()
    return {
        "success": True,
        "message": f"Reset to default fleet with {len(sources)} sources",
        "sources": sources,
    }


@router.get("/{trend_id}")
async def get_trend_detail(trend_id: str):
    """Retrieve detailed chronological metrics and sources for a specific trend."""
    data = await global_semantic_engine.get_cached_trends()
    trend = next((t for t in data.get("trends", []) if t["trend_id"] == trend_id), None)
    if not trend:
        # Fallback to direct DB query
        all_trends = await global_trend_store.get_active_trends(limit=100)
        trend = next((t for t in all_trends if t["trend_id"] == trend_id), None)

    if not trend:
        raise HTTPException(status_code=404, detail="Trend not found")
    return trend


@router.get("/{trend_id}/mentions")
async def get_trend_mentions(trend_id: str, limit: int = Query(default=30, ge=1, le=100)):
    """Retrieve the raw post timeline captured for this trend cluster."""
    mentions = await global_trend_store.get_recent_mentions_for_trend(trend_id, limit=limit)
    return {
        "trend_id": trend_id,
        "count": len(mentions),
        "mentions": mentions,
    }


@router.post("/{trend_id}/deep-scrape", dependencies=[Depends(require_role(UserRole.SUPERUSER, UserRole.ANALYST))])
async def trigger_trend_deep_scrape(trend_id: str, platform: str = "x", posts_count: int = 15):
    """
    Bridge directly into Osam ScrapeFleet to deep-scrape the target hashtag
    or key entity associated with this detected trend.
    """
    data = await global_semantic_engine.get_cached_trends()
    trend = next((t for t in data.get("trends", []) if t["trend_id"] == trend_id), None)
    if not trend:
        all_trends = await global_trend_store.get_active_trends(limit=100)
        trend = next((t for t in all_trends if t["trend_id"] == trend_id), None)

    if not trend:
        raise HTTPException(status_code=404, detail="Trend not found")

    raw_target = trend.get("suggested_scrape_target") or trend.get("topic_name") or ""
    target = clean_trend_search_target(raw_target)
    is_hashtag = target.startswith("#")

    result = await osam_bridge.scrape_target_profile(
        platform=platform,
        target=target,
        min_posts=posts_count,
        max_posts=posts_count,
        download_media=False,
        is_hashtag=is_hashtag,
    )

    posts = result.get("posts", [])
    posts_ingested = result.get("posts_ingested", len(posts))

    return {
        "success": result.get("success", False),
        "trend_id": trend_id,
        "topic_name": trend["topic_name"],
        "target": target,
        "is_hashtag": is_hashtag,
        "posts_count": len(posts),
        "posts_ingested": posts_ingested,
        "posts": posts,
        "osam_result": result,
    }
