"""
Trinetra // Investigation API Routes.
Handles the core intelligence query lifecycle:
  POST /api/investigate      — Check cache → scrape or serve instant dossier
  GET  /api/investigate/{id} — Get investigation status and full dossier
  POST /api/investigate/refresh/{id} — Force re-scrape bypassing cache
"""
import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.db.models_vault import Investigation
from app.services.cache_manager import cache_manager, normalize_query
from sqlalchemy import select

logger = logging.getLogger("trinetra.investigate")

router = APIRouter(prefix="/api/investigate", tags=["investigate"])


# ─── Request / Response Models ────────────────────────────────────────────────

class InvestigateRequest(BaseModel):
    query: str
    force_refresh: bool = False


class InvestigateResponse(BaseModel):
    investigation_id: str
    status: str  # "CACHED" | "STARTED" | "IN_PROGRESS" | "COMPLETED"
    cache_hit: bool
    message: str
    dossier: Optional[dict] = None


class OsamDeepScrapeRequest(BaseModel):
    investigation_id: Optional[str] = None
    platform: str = Field(default="instagram", description="instagram | x | reddit | facebook | telegram")
    target: str = Field(..., description="Target username, handle, or channel")
    max_posts: int = Field(default=20, ge=1, le=500, description="Number of posts to scrape (minimum 15-20 default)")
    max_comments: int = Field(default=10, ge=0, le=100, description="Comments per post")
    year_filter: Optional[int] = Field(default=None, description="Optional year filter e.g. 2024, 2025")
    month_filter: Optional[int] = Field(default=None, ge=1, le=12, description="Optional month filter (1-12)")
    download_media: bool = Field(default=True, description="Download post media locally")
    pacing: Optional[str] = Field(default="balanced", description="stealth | balanced | turbo")
    concurrency: int = Field(default=2, ge=1, le=10, description="Concurrent scraping workers")


# ─── Background Investigation Runner ─────────────────────────────────────────

async def run_investigation_pipeline(investigation_id: uuid.UUID):
    """
    Background task: dispatches the complete multi-tier intelligence pipeline:
    1. DISCOVERING: AI Query Expansion via LM Studio / heuristic matrix
    2. SCRAPING: Parallel News Ingestion (Google News RSS / MinHash) + Social Fleet (Reddit)
    3. ANALYZING: Sentiment & Bot Detection, Temporal Dynamics, Knowledge Graph Synthesis
    4. SYNTHESIS: SENTINEL Executive Brief generation
    5. STORAGE: Full persistence into PostgreSQL vault for instant < 200ms subsequent cache hits
    """
    from app.db.database import AsyncSessionLocal
    from app.db.models_vault import (
        Investigation, NewsArticle, SocialPost, PostComment,
        KnowledgeNode, KnowledgeEdge
    )
    from app.services.dispatcher import expand_query
    from app.scrapers.news.news_engine import news_engine
    from app.scrapers.social.social_engine import social_engine
    from app.scrapers.dork import dork_engine
    from app.services.analysis.comment_analyzer import comment_analyzer
    from app.services.analysis.temporal_analyzer import temporal_analyzer
    from app.services.analysis.graph_builder import graph_builder
    from app.services.analysis.rag_engine import rag_engine
    from app.services.analysis.topic_clusterer import topic_clusterer

    async with AsyncSessionLocal() as session:
        try:
            # 1. Load investigation
            stmt = select(Investigation).where(Investigation.id == investigation_id)
            result = await session.execute(stmt)
            inv = result.scalar_one_or_none()
            if not inv:
                return

            # State: DISCOVERING
            inv.status = "DISCOVERING"
            await session.commit()

            # Call AI Query Expander
            matrix = await expand_query(inv.raw_query)

            # State: SCRAPING
            inv.status = "SCRAPING"
            await session.commit()

            # Execute parallel collection
            news_queries = matrix.get("news_queries", [inv.raw_query])
            subreddits = matrix.get("reddit_subreddits", ["news", "technology", "india"])
            raw_reddit_q = matrix.get("reddit_queries", [])
            reddit_queries = list(raw_reddit_q)
            dork_queries = matrix.get("dork_queries", [])
            if not dork_queries:
                dork_queries = [
                    f'"{inv.raw_query}" filetype:pdf',
                    f'"{inv.raw_query}" site:gov OR site:nic.in OR site:org',
                ]

            # Add focused entity keywords from matrix and relational query expansion
            from app.services.dispatcher import extract_entities_from_query
            extracted = extract_entities_from_query(inv.raw_query)
            for e in extracted:
                if e not in reddit_queries:
                    reddit_queries.insert(0, e)

            for ent in matrix.get("key_entities", []):
                ename = ent.get("name", "").strip()
                if ename and len(ename) > 2 and ename not in reddit_queries:
                    reddit_queries.append(ename)

            # Filter out short noise words or stopwords
            stopwords = {'connection', 'between', 'relationship', 'nexus', 'with', 'from', 'about', 'news'}
            reddit_queries = [q for q in reddit_queries if len(q.strip()) > 3 and q.lower() not in stopwords]

            # Detect person targets for direct account scraping
            person_targets: List[str] = []
            for ent in matrix.get("key_entities", []):
                if ent.get("type") == "person":
                    pname = ent.get("name", "").strip()
                    if pname and pname not in person_targets:
                        person_targets.append(pname)

            if not person_targets:
                for ep in extracted:
                    if len(ep.split()) <= 3 and ep.lower() not in stopwords and ep not in person_targets:
                        person_targets.append(ep)

            # Launch person account scrapers concurrently if person targets detected
            target_accounts = matrix.get("target_accounts", {})
            person_profile_tasks = []
            for pt in person_targets[:2]:
                person_profile_tasks.append(
                    social_engine.scrape_person_profiles(
                        person_name=pt,
                        target_accounts=target_accounts,
                        max_posts_per_account=8,
                    )
                )

            # Launch Osam ScrapeFleet bridge for discovered target accounts (15-20 posts)
            from app.scrapers.social.osam_bridge import osam_bridge
            osam_tasks = []
            if target_accounts:
                x_h = target_accounts.get("x_handle") or target_accounts.get("x")
                ig_h = target_accounts.get("instagram_handle") or target_accounts.get("instagram")
                if x_h:
                    osam_tasks.append(
                        osam_bridge.scrape_target_profile(
                            platform="x",
                            target=x_h,
                            min_posts=15,
                            max_posts=20,
                            max_comments=10,
                            investigation_id=str(inv.id),
                            db_session=None,
                        )
                    )
                if ig_h:
                    osam_tasks.append(
                        osam_bridge.scrape_target_profile(
                            platform="instagram",
                            target=ig_h,
                            min_posts=15,
                            max_posts=20,
                            max_comments=10,
                            investigation_id=str(inv.id),
                            db_session=None,
                        )
                    )

            news_task = news_engine.ingest_for_queries(news_queries, max_per_query=6)
            social_task = social_engine.ingest_social_fleet(
                subreddits=subreddits,
                reddit_queries=reddit_queries,
                x_hashtags=matrix.get("x_hashtags", []),
                key_entities=matrix.get("key_entities", []),
                raw_query=inv.raw_query,
                max_posts_per_source=6,
            )
            dork_task = dork_engine.execute_dork_matrix(dork_queries, max_results_per_dork=4)

            raw_results = await asyncio.gather(
                news_task,
                social_task,
                dork_task,
                *person_profile_tasks,
                *osam_tasks,
                return_exceptions=True,
            )
            raw_news = raw_results[0] if not isinstance(raw_results[0], Exception) and raw_results[0] else []
            raw_posts = raw_results[1] if not isinstance(raw_results[1], Exception) and raw_results[1] else []
            dork_artifacts = raw_results[2] if not isinstance(raw_results[2], Exception) and raw_results[2] else []

            # Gather all scraped direct person profile posts from both engines
            direct_person_posts: List[Dict[str, Any]] = []
            if len(raw_results) > 3:
                for pres in raw_results[3:]:
                    if not isinstance(pres, Exception) and pres:
                        if isinstance(pres, list):
                            direct_person_posts.extend(pres)
                        elif isinstance(pres, dict) and pres.get("success"):
                            for op in pres.get("posts", []):
                                direct_person_posts.append({
                                    "platform": op.get("platform"),
                                    "post_id": op.get("post_id"),
                                    "author_handle": op.get("author"),
                                    "post_url": op.get("url"),
                                    "posted_at": op.get("posted_at"),
                                    "content_text": op.get("snippet"),
                                    "current_metrics": op.get("metrics"),
                                    "is_target_profile_post": True,
                                })

            from app.services.disambiguator import agentic_osint

            # Apply Agentic Disambiguation to standard news & external social chatter
            verified_news, verified_posts, disambiguation_telemetry = agentic_osint.disambiguate_entities(
                query=inv.raw_query,
                candidate_posts=raw_posts,
                candidate_articles=raw_news,
                key_entities=matrix.get("key_entities", []),
            )

            # Direct Person Account Posts bypass disambiguation & analysis, directly preserved in DB
            seen_post_ids = {p.get("post_id") for p in verified_posts}
            for dp in direct_person_posts:
                if dp.get("post_id") not in seen_post_ids:
                    seen_post_ids.add(dp.get("post_id"))
                    dp["disambiguation_status"] = "OFFICIAL_TARGET_POST"
                    dp["relevance_confidence"] = 1.0
                    verified_posts.append(dp)

            logger.info(
                f"Investigation combined {len(verified_posts)} posts ({len(direct_person_posts)} direct account posts for {person_targets})"
            )

            # Apply Autonomous Lead Pivoting (Option B: Pivot Engine)
            pivots = agentic_osint.extract_and_pivot_leads(
                verified_posts=verified_posts,
                verified_articles=verified_news,
            )

            # State: ANALYZING
            inv.status = "ANALYZING"
            await session.commit()

            # Flatten all comments for analysis
            all_raw_comments = []
            for p in verified_posts:
                for c in p.get("comments", []):
                    c["post_id"] = p["post_id"]
                    all_raw_comments.append(c)

            # 1. Comment & Bot Intelligence
            sentiment_overview = comment_analyzer.analyze_comment_corpus(all_raw_comments)

            # 2. Temporal Velocity & Inflection Analysis
            temporal_dynamics = temporal_analyzer.analyze_timeline(
                verified_news, verified_posts, all_raw_comments, bucket_hours=4
            )

            # 3. Knowledge Graph Assembly
            graph_data = graph_builder.build_graph(
                inv.raw_query, verified_news, verified_posts, matrix.get("key_entities", [])
            )

            # 4. Thematic Topic Clustering (Cross-Platform Synthesis)
            thematic_clusters = topic_clusterer.cluster_investigation(
                inv.raw_query,
                verified_news,
                verified_posts,
                dork_artifacts,
            )

            # 5. SENTINEL Executive Brief (RAG)
            exec_brief = await rag_engine.generate_brief(
                inv.raw_query,
                verified_news,
                verified_posts,
                sentiment_overview,
                temporal_dynamics,
                pivots=pivots,
                disambiguation_telemetry=disambiguation_telemetry,
                dork_artifacts=dork_artifacts,
            )

            # 5. Persist Articles into Database
            for art in verified_news:
                article_row = NewsArticle(
                    investigation_id=inv.id,
                    title=art.get("title", ""),
                    url=art.get("url", ""),
                    publisher_domain=art.get("publisher_domain"),
                    published_at=art.get("published_at"),
                    scraped_at=art.get("scraped_at", datetime.now(timezone.utc)),
                    full_text=art.get("full_text"),
                    summary=art.get("summary"),
                    cluster_id=art.get("cluster_id"),
                    threat_score=art.get("threat_score", 0.0),
                )
                session.add(article_row)

            # 6. Persist Social Posts & Comments
            for p in verified_posts:
                metrics = dict(p.get("current_metrics") or {})
                if p.get("is_target_profile_post"):
                    metrics["post_type"] = "target_account"
                    metrics["is_target_profile_post"] = True

                post_row = SocialPost(
                    investigation_id=inv.id,
                    platform=p.get("platform", "social"),
                    post_id=str(p.get("post_id")),
                    author_handle=p.get("author_handle"),
                    author_name=p.get("author_name"),
                    author_avatar_url=p.get("author_avatar_url"),
                    post_url=p.get("post_url"),
                    posted_at=p.get("posted_at"),
                    scraped_at=p.get("scraped_at", datetime.now(timezone.utc)),
                    content_text=p.get("content_text"),
                    media_assets=p.get("media_assets"),
                    current_metrics=metrics,
                    sentiment_score=p.get("sentiment_score", 0.0),
                )
                session.add(post_row)
                await session.flush()  # Obtain post_row.id for comments foreign key

                for c in p.get("comments", []):
                    comment_row = PostComment(
                        investigation_id=inv.id,
                        post_id=post_row.id,
                        author_handle=c.get("author_handle"),
                        commented_at=c.get("commented_at"),
                        scraped_at=c.get("scraped_at", datetime.now(timezone.utc)),
                        comment_text=c.get("comment_text"),
                        sentiment_score=c.get("sentiment_score", 0.0),
                        toxicity_score=c.get("toxicity_score", 0.0),
                        is_bot_suspected=c.get("is_bot_suspected", False),
                        language=c.get("language", "en"),
                    )
                    session.add(comment_row)

            # 7. Persist Knowledge Graph Nodes & Edges
            for node in graph_data.get("nodes", []):
                knode = KnowledgeNode(
                    investigation_id=inv.id,
                    node_id=node["id"],
                    label=node["label"],
                    category=node["category"],
                    degree=node["degree"],
                    extra_data=node.get("metadata"),
                )
                session.add(knode)

            for edge in graph_data.get("edges", []):
                kedge = KnowledgeEdge(
                    investigation_id=inv.id,
                    source_node_id=edge["source"],
                    target_node_id=edge["target"],
                    relation=edge["relation"],
                    weight=edge["weight"],
                )
                session.add(kedge)

            # 5.1. Multi-Dimensional Emotion Timeline & Audience Demographics
            from app.services.analysis.emotion_engine import emotion_engine
            from app.services.analysis.demographic_profiler import demographic_profiler

            corpus_for_emotions = []
            for c in all_raw_comments:
                corpus_for_emotions.append({
                    "content_text": c.get("comment_text", ""),
                    "created_at": c.get("commented_at") or c.get("scraped_at"),
                })
            for p in verified_posts:
                corpus_for_emotions.append({
                    "content_text": p.get("content_text", ""),
                    "created_at": p.get("posted_at") or p.get("scraped_at"),
                })
            emotion_timeline = emotion_engine.analyze_corpus_timeline(corpus_for_emotions)

            corpus_for_demographics = []
            for p in verified_posts:
                corpus_for_demographics.append({
                    "author_handle": p.get("author_handle"),
                    "content_text": p.get("content_text"),
                })
            for c in all_raw_comments:
                corpus_for_demographics.append({
                    "author_handle": c.get("author_handle"),
                    "content_text": c.get("comment_text"),
                })
            demographic_summary = demographic_profiler.profile_corpus(corpus_for_demographics)

            # 8. Mark Investigation Completed with pre-computed payloads
            inv.status = "COMPLETED"
            inv.last_scraped_at = datetime.now(timezone.utc)
            inv.executive_brief = exec_brief
            inv.sentiment_overview = sentiment_overview
            inv.temporal_dynamics = temporal_dynamics
            inv.emotion_timeline = emotion_timeline
            inv.demographic_summary = demographic_summary
            timeline_meta = dict(temporal_dynamics.get("platform_breakdown", {}))
            timeline_meta["pivots"] = pivots
            timeline_meta["disambiguation"] = disambiguation_telemetry
            timeline_meta["dork_artifacts"] = dork_artifacts
            timeline_meta["thematic_clusters"] = thematic_clusters
            inv.dissemination_timeline = timeline_meta
            inv.knowledge_graph_data = graph_data

            await session.commit()
            logger.info(f"Investigation '{inv.raw_query}' successfully completed and vaulted!")

        except Exception as e:
            logger.exception(f"Investigation pipeline failed: {e}")
            try:
                inv.status = "FAILED"
                inv.executive_brief = {"error": str(e)}
                await session.commit()
            except Exception:
                pass


# ─── Routes ───────────────────────────────────────────────────────────────────

@router.post("/", response_model=InvestigateResponse)
async def investigate(
    request: InvestigateRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Main investigation endpoint.
    1. Normalizes the query
    2. Checks PostgreSQL cache (TTL = 24h)
    3. On cache HIT → returns complete dossier instantly (< 200ms)
    4. On cache MISS → creates investigation, dispatches background pipeline
    """
    query = request.query.strip()
    if not query or len(query) < 2:
        raise HTTPException(status_code=400, detail="Query must be at least 2 characters")

    # Check cache (unless force refresh requested)
    if not request.force_refresh:
        cached = await cache_manager.find_cached(db, query)
        if cached:
            return InvestigateResponse(
                investigation_id=cached["investigation"]["id"],
                status="CACHED",
                cache_hit=True,
                message=f"Instant cache hit. Scraped at {cached['investigation']['last_scraped_at']}",
                dossier=cached,
            )

    # Cache miss — create new investigation
    investigation = await cache_manager.create_investigation(db, query)
    await db.commit()

    # Dispatch background scraping pipeline
    background_tasks.add_task(run_investigation_pipeline, investigation.id)

    return InvestigateResponse(
        investigation_id=str(investigation.id),
        status="STARTED",
        cache_hit=False,
        message="Investigation dispatched. Connect to WebSocket for live progress.",
    )


@router.get("/{investigation_id}")
async def get_investigation(
    investigation_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get the current status and full dossier for an investigation."""
    try:
        inv_uuid = uuid.UUID(investigation_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid investigation ID format")

    stmt = select(Investigation).where(Investigation.id == inv_uuid)
    result = await db.execute(stmt)
    inv = result.scalar_one_or_none()

    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found")

    if inv.status == "COMPLETED":
        dossier = await cache_manager._build_dossier(db, inv)
        return {
            "status": inv.status,
            "cache_hit": False,
            "dossier": dossier,
        }

    return {
        "status": inv.status,
        "cache_hit": False,
        "investigation_id": str(inv.id),
        "raw_query": inv.raw_query,
        "created_at": inv.created_at.isoformat() if inv.created_at else None,
    }


@router.post("/refresh/{investigation_id}")
async def refresh_investigation(
    investigation_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Force re-scrape an existing investigation, bypassing cache."""
    try:
        inv_uuid = uuid.UUID(investigation_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid investigation ID format")

    stmt = select(Investigation).where(Investigation.id == inv_uuid)
    result = await db.execute(stmt)
    inv = result.scalar_one_or_none()

    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found")

    # Reset status and re-dispatch
    inv.status = "PENDING"
    await db.commit()

    background_tasks.add_task(run_investigation_pipeline, inv.id)

    return {
        "status": "RESCAN_STARTED",
        "investigation_id": str(inv.id),
        "message": "Force rescan dispatched. Previous data retained, new data will be appended.",
    }


# ─── WebSocket Live Pipeline Telemetry ────────────────────────────────────────

from fastapi import WebSocket, WebSocketDisconnect

@router.websocket("/ws/{investigation_id}")
async def investigate_ws(websocket: WebSocket, investigation_id: str):
    """
    WebSocket endpoint for real-time mission status streaming.
    Pushes status updates (PENDING -> DISCOVERING -> SCRAPING -> ANALYZING -> COMPLETED)
    and sends the complete dossier upon completion.
    """
    await websocket.accept()
    try:
        inv_uuid = uuid.UUID(investigation_id)
    except ValueError:
        await websocket.send_json({"error": "Invalid investigation ID"})
        await websocket.close()
        return

    from app.db.database import AsyncSessionLocal
    last_status = None

    try:
        while True:
            async with AsyncSessionLocal() as session:
                stmt = select(Investigation).where(Investigation.id == inv_uuid)
                result = await session.execute(stmt)
                inv = result.scalar_one_or_none()

                if not inv:
                    await websocket.send_json({"error": "Investigation not found"})
                    break

                if inv.status != last_status:
                    last_status = inv.status
                    await websocket.send_json({
                        "investigation_id": str(inv.id),
                        "status": inv.status,
                        "updated_at": datetime.now(timezone.utc).isoformat(),
                    })

                if inv.status in ("COMPLETED", "FAILED"):
                    if inv.status == "COMPLETED":
                        dossier = await cache_manager._build_dossier(session, inv)
                        await websocket.send_json({
                            "type": "DOSSIER_READY",
                            "dossier": dossier,
                        })
                    break

            await asyncio.sleep(1.0)
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        try:
            await websocket.send_json({"error": str(exc)})
        except Exception:
            pass
    finally:
        try:
            await websocket.close()
        except Exception:
            pass


# ─── PostgreSQL Intelligence Vault Explorer Endpoints ─────────────────────────

@router.get("/vault/summary")
async def get_vault_summary(db: AsyncSession = Depends(get_db)):
    """
    Returns aggregate counts and platform breakdown for all tables in the PostgreSQL vault.
    """
    from app.db.models_vault import (
        Investigation, NewsArticle, SocialPost, PostComment,
        KnowledgeNode, KnowledgeEdge
    )
    from sqlalchemy import func

    inv_count = (await db.execute(select(func.count(Investigation.id)))).scalar() or 0
    news_count = (await db.execute(select(func.count(NewsArticle.id)))).scalar() or 0
    post_count = (await db.execute(select(func.count(SocialPost.id)))).scalar() or 0
    comm_count = (await db.execute(select(func.count(PostComment.id)))).scalar() or 0
    node_count = (await db.execute(select(func.count(KnowledgeNode.id)))).scalar() or 0
    edge_count = (await db.execute(select(func.count(KnowledgeEdge.id)))).scalar() or 0

    plat_stmt = select(SocialPost.platform, func.count(SocialPost.id)).group_by(SocialPost.platform)
    plat_rows = (await db.execute(plat_stmt)).all()
    platforms = {row[0]: row[1] for row in plat_rows}

    status_stmt = select(Investigation.status, func.count(Investigation.id)).group_by(Investigation.status)
    status_rows = (await db.execute(status_stmt)).all()
    statuses = {row[0]: row[1] for row in status_rows}

    return {
        "counts": {
            "investigations": inv_count,
            "news_articles": news_count,
            "social_posts": post_count,
            "comments": comm_count,
            "knowledge_nodes": node_count,
            "knowledge_edges": edge_count,
        },
        "platforms": platforms,
        "investigation_statuses": statuses,
    }


@router.post("/osam-deep-scrape")
async def trigger_osam_deep_scrape(
    req: OsamDeepScrapeRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    On-demand deep scraping mission using Osam ScrapeFleet.
    Persists posts, comments, media, and engagement metrics directly into PostgreSQL.
    """
    from app.scrapers.social.osam_bridge import osam_bridge
    try:
        res = await osam_bridge.scrape_target_profile(
            platform=req.platform,
            target=req.target,
            min_posts=req.max_posts,
            max_posts=req.max_posts,
            max_comments=req.max_comments,
            year_filter=req.year_filter,
            month_filter=req.month_filter,
            download_media=req.download_media,
            investigation_id=req.investigation_id,
            db_session=db,
            pacing=req.pacing or "balanced",
            concurrency=req.concurrency or 2,
        )
        return res
    except Exception as exc:
        logger.error(f"Osam deep scrape endpoint error: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/vault/records")
async def get_vault_records(
    table: str = "investigations",
    investigation_id: Optional[str] = None,
    platform: Optional[str] = None,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 25,
    db: AsyncSession = Depends(get_db),
):
    """
    Returns paginated, formatted records from PostgreSQL tables.
    table options: 'investigations', 'social_posts', 'news_articles', 'comments', 'knowledge_nodes'
    """
    from app.db.models_vault import (
        Investigation, NewsArticle, SocialPost, PostComment,
        KnowledgeNode, KnowledgeEdge
    )
    from sqlalchemy import func, desc

    offset = max(0, (page - 1) * page_size)
    records = []
    total = 0

    inv_uuid = None
    if investigation_id and investigation_id.strip():
        try:
            inv_uuid = uuid.UUID(investigation_id.strip())
        except ValueError:
            pass

    if table == "investigations":
        stmt = select(Investigation)
        count_stmt = select(func.count(Investigation.id))
        if search and search.strip():
            s = f"%{search.strip()}%"
            stmt = stmt.where(Investigation.raw_query.ilike(s))
            count_stmt = count_stmt.where(Investigation.raw_query.ilike(s))
        stmt = stmt.order_by(desc(Investigation.created_at)).offset(offset).limit(page_size)

        total = (await db.execute(count_stmt)).scalar() or 0
        rows = (await db.execute(stmt)).scalars().all()
        for r in rows:
            art_c = (await db.execute(select(func.count(NewsArticle.id)).where(NewsArticle.investigation_id == r.id))).scalar() or 0
            post_c = (await db.execute(select(func.count(SocialPost.id)).where(SocialPost.investigation_id == r.id))).scalar() or 0
            node_c = (await db.execute(select(func.count(KnowledgeNode.id)).where(KnowledgeNode.investigation_id == r.id))).scalar() or 0

            records.append({
                "id": str(r.id),
                "raw_query": r.raw_query,
                "normalized_query": r.normalized_query,
                "status": r.status,
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "last_scraped_at": r.last_scraped_at.isoformat() if r.last_scraped_at else None,
                "article_count": art_c,
                "post_count": post_c,
                "entity_count": node_c,
                "has_executive_brief": bool(r.executive_brief),
            })

    elif table == "social_posts":
        stmt = select(SocialPost)
        count_stmt = select(func.count(SocialPost.id))
        if inv_uuid:
            stmt = stmt.where(SocialPost.investigation_id == inv_uuid)
            count_stmt = count_stmt.where(SocialPost.investigation_id == inv_uuid)
        if platform and platform.lower() != "all":
            stmt = stmt.where(SocialPost.platform == platform.lower())
            count_stmt = count_stmt.where(SocialPost.platform == platform.lower())
        if search and search.strip():
            s = f"%{search.strip()}%"
            cond = (
                (SocialPost.content_text.ilike(s)) |
                (SocialPost.author_handle.ilike(s)) |
                (SocialPost.author_name.ilike(s))
            )
            stmt = stmt.where(cond)
            count_stmt = count_stmt.where(cond)
        stmt = stmt.order_by(desc(SocialPost.scraped_at)).offset(offset).limit(page_size)

        total = (await db.execute(count_stmt)).scalar() or 0
        rows = (await db.execute(stmt)).scalars().all()
        for r in rows:
            records.append({
                "id": str(r.id),
                "investigation_id": str(r.investigation_id),
                "platform": r.platform,
                "post_id": r.post_id,
                "author_handle": r.author_handle,
                "author_name": r.author_name,
                "author_avatar_url": r.author_avatar_url,
                "post_url": r.post_url,
                "posted_at": r.posted_at.isoformat() if r.posted_at else None,
                "scraped_at": r.scraped_at.isoformat() if r.scraped_at else None,
                "content_text": r.content_text,
                "current_metrics": r.current_metrics or {},
                "sentiment_score": r.sentiment_score,
            })

    elif table == "news_articles":
        stmt = select(NewsArticle)
        count_stmt = select(func.count(NewsArticle.id))
        if inv_uuid:
            stmt = stmt.where(NewsArticle.investigation_id == inv_uuid)
            count_stmt = count_stmt.where(NewsArticle.investigation_id == inv_uuid)
        if search and search.strip():
            s = f"%{search.strip()}%"
            cond = (
                (NewsArticle.title.ilike(s)) |
                (NewsArticle.publisher_domain.ilike(s)) |
                (NewsArticle.summary.ilike(s))
            )
            stmt = stmt.where(cond)
            count_stmt = count_stmt.where(cond)
        stmt = stmt.order_by(desc(NewsArticle.scraped_at)).offset(offset).limit(page_size)

        total = (await db.execute(count_stmt)).scalar() or 0
        rows = (await db.execute(stmt)).scalars().all()
        for r in rows:
            records.append({
                "id": str(r.id),
                "investigation_id": str(r.investigation_id),
                "title": r.title,
                "url": r.url,
                "publisher_domain": r.publisher_domain,
                "published_at": r.published_at.isoformat() if r.published_at else None,
                "scraped_at": r.scraped_at.isoformat() if r.scraped_at else None,
                "summary": r.summary,
                "cluster_id": r.cluster_id,
                "threat_score": r.threat_score,
            })

    elif table == "comments":
        stmt = select(PostComment)
        count_stmt = select(func.count(PostComment.id))
        if inv_uuid:
            stmt = stmt.where(PostComment.investigation_id == inv_uuid)
            count_stmt = count_stmt.where(PostComment.investigation_id == inv_uuid)
        if search and search.strip():
            s = f"%{search.strip()}%"
            cond = (
                (PostComment.comment_text.ilike(s)) |
                (PostComment.author_handle.ilike(s))
            )
            stmt = stmt.where(cond)
            count_stmt = count_stmt.where(cond)
        stmt = stmt.order_by(desc(PostComment.scraped_at)).offset(offset).limit(page_size)

        total = (await db.execute(count_stmt)).scalar() or 0
        rows = (await db.execute(stmt)).scalars().all()
        for r in rows:
            records.append({
                "id": str(r.id),
                "investigation_id": str(r.investigation_id),
                "post_id": str(r.post_id),
                "author_handle": r.author_handle,
                "commented_at": r.commented_at.isoformat() if r.commented_at else None,
                "scraped_at": r.scraped_at.isoformat() if r.scraped_at else None,
                "comment_text": r.comment_text,
                "sentiment_score": r.sentiment_score,
                "toxicity_score": r.toxicity_score,
                "is_bot_suspected": r.is_bot_suspected,
                "language": r.language,
            })

    elif table == "knowledge_nodes":
        stmt = select(KnowledgeNode)
        count_stmt = select(func.count(KnowledgeNode.id))
        if inv_uuid:
            stmt = stmt.where(KnowledgeNode.investigation_id == inv_uuid)
            count_stmt = count_stmt.where(KnowledgeNode.investigation_id == inv_uuid)
        if search and search.strip():
            s = f"%{search.strip()}%"
            cond = (
                (KnowledgeNode.label.ilike(s)) |
                (KnowledgeNode.category.ilike(s))
            )
            stmt = stmt.where(cond)
            count_stmt = count_stmt.where(cond)
        stmt = stmt.order_by(desc(KnowledgeNode.degree)).offset(offset).limit(page_size)

        total = (await db.execute(count_stmt)).scalar() or 0
        rows = (await db.execute(stmt)).scalars().all()
        for r in rows:
            records.append({
                "id": str(r.id),
                "investigation_id": str(r.investigation_id),
                "node_id": r.node_id,
                "label": r.label,
                "category": r.category,
                "degree": r.degree,
                "extra_data": r.extra_data,
            })

    return {
        "table": table,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": max(1, (total + page_size - 1) // page_size),
        "records": records,
    }
