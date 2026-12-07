"""
Trinetra // Investigation API Routes.
Handles the core intelligence query lifecycle:
  POST /api/investigate      — Check cache → scrape or serve instant dossier
  GET  /api/investigate/{id} — Get investigation status and full dossier
  POST /api/investigate/refresh/{id} — Force re-scrape bypassing cache
"""
import asyncio
import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.db.models_vault import Investigation
from app.services.cache_manager import cache_manager, normalize_query
from app.admin.auth import get_current_user
from app.db.schemas import User
from sqlalchemy import select, or_, update

logger = logging.getLogger("trinetra.investigate")

router = APIRouter(prefix="/api/investigate", tags=["investigate"])


# ─── Request / Response Models ────────────────────────────────────────────────

class InvestigateRequest(BaseModel):
    query: str
    force_refresh: bool = False
    engine: str = Field(default="fast", description="fast | osam | historical")
    download_media: bool = Field(default=False, description="Download post media locally in Osam mode")
    max_comments: int = Field(default=10, ge=0, le=100, description="Max comments per post in Osam mode")
    osam_platforms: Optional[List[str]] = Field(default=None, description="Platforms to scrape in Osam mode (x, instagram, reddit, facebook, telegram)")
    historical_days: int = Field(default=90, ge=7, le=365, description="Historical lookback window in days (Method 1: Temporal Slicing)")


class RefreshInvestigationRequest(BaseModel):
    engine: str = Field(default="fast", description="fast | osam | historical")
    download_media: bool = Field(default=False, description="Download post media locally in Osam mode")
    max_comments: int = Field(default=10, ge=0, le=100, description="Max comments per post in Osam mode")
    osam_platforms: Optional[List[str]] = Field(default=None, description="Platforms to scrape in Osam mode")
    historical_days: int = Field(default=90, ge=7, le=365, description="Historical lookback window in days (Method 1: Temporal Slicing)")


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

async def run_investigation_pipeline(
    investigation_id: uuid.UUID,
    engine: str = "fast",
    download_media: bool = False,
    max_comments: int = 10,
    osam_platforms: Optional[List[str]] = None,
    historical_days: int = 90,
):
    """
    Background task: dispatches the complete multi-tier intelligence pipeline:
    1. DISCOVERING: AI Query Expansion via LM Studio / heuristic matrix
    2. SCRAPING: Parallel News Ingestion + Social Fleet (Fast API/RSS or Osam Playwright Forensic)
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

            # Launch Osam ScrapeFleet bridge
            from app.scrapers.social.osam_bridge import osam_bridge
            osam_tasks = []

            # Normalize selected platforms
            selected_osam_plats = [p.lower().strip() for p in (osam_platforms or ["x", "instagram", "reddit"])]
            selected_osam_plats = ["x" if p in ("twitter", "x") else p for p in selected_osam_plats]

            async def _scrape_osam_bounded(plat: str, target_h: str, min_p: int = 15, max_p: int = 20, comms: int = 10, dl_media: bool = False, timeout_sec: float = 120.0):
                try:
                    return await asyncio.wait_for(
                        osam_bridge.scrape_target_profile(
                            platform=plat,
                            target=target_h,
                            min_posts=min_p,
                            max_posts=max_p,
                            max_comments=comms,
                            download_media=dl_media,
                            investigation_id=str(inv.id),
                            db_session=None,
                            pacing="balanced",
                            concurrency=2,
                        ),
                        timeout=timeout_sec,
                    )
                except asyncio.TimeoutError:
                    logger.warning(f"Osam scraping mission timed out ({timeout_sec}s) for {plat} target '{target_h}'")
                    return None
                except Exception as oe:
                    logger.warning(f"Osam scraping error for {plat} target '{target_h}': {oe}")
                    return None

            if engine == "osam":
                # Option A: Deep Forensic Scraping via Osam Fleet across all selected platforms
                for plat in selected_osam_plats:
                    osam_tasks.append(
                        _scrape_osam_bounded(
                            plat=plat,
                            target_h=inv.raw_query,
                            min_p=15,
                            max_p=20,
                            comms=max_comments,
                            dl_media=download_media,
                            timeout_sec=120.0,
                        )
                    )

                # Also harvest official discovered target account profiles if available
                if target_accounts:
                    x_h = target_accounts.get("x_handle") or target_accounts.get("x")
                    ig_h = target_accounts.get("instagram_handle") or target_accounts.get("instagram")
                    if x_h and "x" in selected_osam_plats:
                        osam_tasks.append(_scrape_osam_bounded("x", x_h, 10, 15, max_comments, download_media, 90.0))
                    if ig_h and "instagram" in selected_osam_plats:
                        osam_tasks.append(_scrape_osam_bounded("instagram", ig_h, 10, 15, max_comments, download_media, 90.0))
            else:
                # Fast Mode: Speculative targeted Osam scrapes with strict 35s timeout
                if target_accounts:
                    x_h = target_accounts.get("x_handle") or target_accounts.get("x")
                    ig_h = target_accounts.get("instagram_handle") or target_accounts.get("instagram")
                    if x_h:
                        osam_tasks.append(_scrape_osam_bounded("x", x_h, 10, 15, 5, False, 35.0))
                    if ig_h:
                        osam_tasks.append(_scrape_osam_bounded("instagram", ig_h, 10, 15, 5, False, 35.0))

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

            # Method 1: Temporal Window Slicing (if engine == 'historical')
            historical_task = None
            if engine in ("historical", "deep_history"):
                from app.services.analysis.temporal_slicer import temporal_slicer
                historical_task = temporal_slicer.harvest_90_day_corpus(
                    query=inv.raw_query,
                    days=historical_days,
                    slice_days=7,
                    max_concurrency=3,
                    subreddits=subreddits,
                )

            tasks_to_gather = [
                news_task,
                social_task,
                dork_task,
                *person_profile_tasks,
                *osam_tasks,
            ]
            if historical_task:
                tasks_to_gather.append(historical_task)

            raw_results = await asyncio.gather(
                *tasks_to_gather,
                return_exceptions=True,
            )
            raw_news = raw_results[0] if not isinstance(raw_results[0], Exception) and raw_results[0] else []
            raw_posts = raw_results[1] if not isinstance(raw_results[1], Exception) and raw_results[1] else []
            dork_artifacts = raw_results[2] if not isinstance(raw_results[2], Exception) and raw_results[2] else []

            # Gather all scraped direct person profile and Osam posts
            direct_person_posts: List[Dict[str, Any]] = []
            num_osam_results = len(person_profile_tasks) + len(osam_tasks)
            if len(raw_results) > 3:
                for pres in raw_results[3:3 + num_osam_results]:
                    if not isinstance(pres, Exception) and pres:
                        if isinstance(pres, list):
                            direct_person_posts.extend(pres)
                        elif isinstance(pres, dict) and pres.get("success"):
                            for op in pres.get("posts", []):
                                direct_person_posts.append({
                                    "platform": op.get("platform"),
                                    "post_id": op.get("post_id"),
                                    "author_handle": op.get("author_handle") or op.get("author"),
                                    "author_name": op.get("author_name"),
                                    "author_avatar_url": op.get("author_avatar_url"),
                                    "post_url": op.get("post_url") or op.get("url"),
                                    "posted_at": op.get("posted_at"),
                                    "content_text": op.get("content_text") or op.get("content") or op.get("snippet"),
                                    "current_metrics": op.get("current_metrics") or op.get("metrics"),
                                    "media_assets": op.get("media_assets", []),
                                    "comments": op.get("comments", []),
                                    "sentiment_score": op.get("sentiment_score", 0.0),
                                    "is_target_profile_post": True,
                                    "disambiguation_status": "OFFICIAL_TARGET_POST",
                                    "relevance_confidence": 1.0,
                                })

            # If historical slicer was executed, merge sliced news and posts
            hist_telemetry = None
            if historical_task and len(raw_results) == len(tasks_to_gather):
                hist_res = raw_results[-1]
                if isinstance(hist_res, dict) and not isinstance(hist_res, Exception):
                    hist_telemetry = {
                        "days_covered": hist_res.get("days_covered", historical_days),
                        "total_slices": hist_res.get("total_slices", 0),
                        "slice_interval_days": hist_res.get("slice_interval_days", 7),
                        "slices": hist_res.get("slices", []),
                    }
                    if hist_res.get("news_articles"):
                        raw_news.extend(hist_res["news_articles"])
                    if hist_res.get("social_posts"):
                        raw_posts.extend(hist_res["social_posts"])

            from app.services.disambiguator import agentic_osint

            # Apply Agentic Disambiguation to standard news & external social chatter
            verified_news, verified_posts, disambiguation_telemetry = agentic_osint.disambiguate_entities(
                query=inv.raw_query,
                candidate_posts=raw_posts,
                candidate_articles=raw_news,
                key_entities=matrix.get("key_entities", []),
            )

            # Direct Person Account Posts bypass disambiguation & analysis, directly preserved in DB
            seen_post_ids = {re.sub(r'_(?:prof)_', '_', str(p.get("post_id") or "")) for p in verified_posts}
            seen_post_urls = {p.get("post_url") for p in verified_posts if p.get("post_url") and p.get("post_url") != "#" and "news.google.com" not in p.get("post_url")}
            seen_snippets = {re.sub(r'\s+', ' ', (p.get("content_text") or "")[:100].lower().strip()) for p in verified_posts if p.get("content_text")}

            for dp in direct_person_posts:
                dp_pid = re.sub(r'_(?:prof)_', '_', str(dp.get("post_id") or ""))
                dp_url = dp.get("post_url") if (dp.get("post_url") and dp.get("post_url") != "#" and "news.google.com" not in dp.get("post_url")) else None
                dp_snip = re.sub(r'\s+', ' ', (dp.get("content_text") or "")[:100].lower().strip())

                is_dup = (
                    (dp_pid and dp_pid in seen_post_ids) or
                    (dp_url and dp_url in seen_post_urls) or
                    (dp_snip and len(dp_snip) > 25 and dp_snip in seen_snippets)
                )
                if not is_dup:
                    if dp_pid:
                        seen_post_ids.add(dp_pid)
                    if dp_url:
                        seen_post_urls.add(dp_url)
                    if dp_snip:
                        seen_snippets.add(dp_snip)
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

            # -------------------------------------------------------------
            # STAGE 1: IMMEDIATE DATABASE PERSISTENCE
            # Persist raw scraped posts, news, and media paths into DB immediately
            # so data is viewable and safe right away!
            # -------------------------------------------------------------
            for art in verified_news:
                a_url = art.get("url", "")
                stmt_art = select(NewsArticle).where(
                    NewsArticle.investigation_id == inv.id,
                    NewsArticle.url == a_url,
                )
                existing_art = (await session.execute(stmt_art)).scalar_one_or_none()
                if not existing_art:
                    article_row = NewsArticle(
                        investigation_id=inv.id,
                        title=art.get("title", ""),
                        url=a_url,
                        publisher_domain=art.get("publisher_domain"),
                        published_at=art.get("published_at"),
                        scraped_at=art.get("scraped_at", datetime.now(timezone.utc)),
                        full_text=art.get("full_text"),
                        summary=art.get("summary"),
                        cluster_id=art.get("cluster_id"),
                        threat_score=art.get("threat_score", 0.0),
                    )
                    session.add(article_row)

            for p in verified_posts:
                metrics = dict(p.get("current_metrics") or {})
                if p.get("is_target_profile_post"):
                    metrics["post_type"] = "target_account"
                    metrics["is_target_profile_post"] = True

                plat = p.get("platform", "social")
                pid = str(p.get("post_id"))

                canon_pid = re.sub(r'_(?:prof)_', '_', pid)
                stmt_post = select(SocialPost).where(
                    SocialPost.investigation_id == inv.id,
                    SocialPost.platform == plat,
                    or_(
                        SocialPost.post_id == pid,
                        SocialPost.post_id == canon_pid,
                    )
                )
                existing_post = (await session.execute(stmt_post)).scalar_one_or_none()

                from app.services.analysis.emotion_engine import emotion_engine
                text_to_score = p.get("content_text") or ""
                scored = emotion_engine.analyze_text(text_to_score)
                p_emo_scores = scored.get("emotion_scores", {})
                p_primary_emo = scored.get("primary_emotion", "neutral")
                if p.get("sentiment_score") is None or p.get("sentiment_score") == 0.0:
                    pos = p_emo_scores.get("supportive", 0.0) + p_emo_scores.get("excitement", 0.0)
                    neg = p_emo_scores.get("against", 0.0) + p_emo_scores.get("anxiety", 0.0) + p_emo_scores.get("sarcasm", 0.0) * 0.5
                    p_sent = round(pos - neg, 3)
                else:
                    p_sent = p.get("sentiment_score")

                p["sentiment_score"] = p_sent
                p["emotion_scores"] = p_emo_scores
                p["primary_emotion"] = p_primary_emo

                if existing_post:
                    post_row = existing_post
                    post_row.current_metrics = metrics
                    post_row.sentiment_score = p_sent
                    post_row.emotion_scores = p_emo_scores
                    post_row.primary_emotion = p_primary_emo
                    if p.get("media_assets"):
                        post_row.media_assets = p.get("media_assets")
                    if p.get("content_text") and not post_row.content_text:
                        post_row.content_text = p.get("content_text")
                else:
                    post_row = SocialPost(
                        investigation_id=inv.id,
                        platform=plat,
                        post_id=pid,
                        author_handle=p.get("author_handle"),
                        author_name=p.get("author_name"),
                        author_avatar_url=p.get("author_avatar_url"),
                        post_url=p.get("post_url"),
                        posted_at=p.get("posted_at"),
                        scraped_at=p.get("scraped_at", datetime.now(timezone.utc)),
                        content_text=p.get("content_text"),
                        media_assets=p.get("media_assets"),
                        current_metrics=metrics,
                        sentiment_score=p_sent,
                        emotion_scores=p_emo_scores,
                        primary_emotion=p_primary_emo,
                    )
                    session.add(post_row)
                    await session.flush()  # Obtain post_row.id for comments foreign key

                p["_db_id"] = post_row.id

                for c in p.get("comments", []):
                    c_author = c.get("author_handle") or "anonymous"
                    c_text = c.get("comment_text", "")
                    stmt_comm = select(PostComment).where(
                        PostComment.post_id == post_row.id,
                        PostComment.author_handle == c_author,
                        PostComment.comment_text == c_text,
                    )
                    existing_comm = (await session.execute(stmt_comm)).scalar_one_or_none()
                    if not existing_comm:
                        c_scored = emotion_engine.analyze_text(c_text)
                        c_emo_scores = c_scored.get("emotion_scores", {})
                        c_primary_emo = c_scored.get("primary_emotion", "neutral")
                        c_pos = c_emo_scores.get("supportive", 0.0) + c_emo_scores.get("excitement", 0.0)
                        c_neg = c_emo_scores.get("against", 0.0) + c_emo_scores.get("anxiety", 0.0) + c_emo_scores.get("sarcasm", 0.0) * 0.5
                        c_sent = c.get("sentiment_score") or round(c_pos - c_neg, 3)

                        comment_row = PostComment(
                            investigation_id=inv.id,
                            post_id=post_row.id,
                            author_handle=c_author,
                            commented_at=c.get("commented_at"),
                            scraped_at=c.get("scraped_at", datetime.now(timezone.utc)),
                            comment_text=c_text,
                            sentiment_score=c_sent,
                            toxicity_score=c.get("toxicity_score", 0.0),
                            is_bot_suspected=c.get("is_bot_suspected", False),
                            language=c.get("language", "en"),
                            emotion_scores=c_emo_scores,
                            primary_emotion=c_primary_emo,
                        )
                        session.add(comment_row)

            # Immediate Commit: Data is securely persisted into the vault before heavy analysis
            await session.commit()
            logger.info(
                f"Immediate vault persistence complete: {len(verified_news)} articles, "
                f"{len(verified_posts)} posts stored in database."
            )

            # -------------------------------------------------------------
            # STAGE 2: PARALLEL ANALYSIS & MULTIMODAL PERCEPTION
            # -------------------------------------------------------------
            inv.status = "ANALYZING"
            await session.commit()

            # Multimodal Perception Task: Runs Qwen3-VL 4-bit and Nemotron ASR concurrently
            async def _run_multimodal_perception():
                try:
                    from app.services.analysis.multimodal_engine import multimodal_engine

                    async def _enrich_post_worker(post_item):
                        try:
                            enrichment = await multimodal_engine.enrich_post_record(post_item)
                            post_item["multimodal_context"] = enrichment.get("multimodal_context")
                            post_item["visual_analysis"] = enrichment.get("visual_analysis")
                            post_item["ocr_text"] = enrichment.get("ocr_text")
                            post_item["audio_transcript"] = enrichment.get("audio_transcript")

                            p_db_id = post_item.get("_db_id")
                            if p_db_id:
                                async with AsyncSessionLocal() as upd_session:
                                    await upd_session.execute(
                                        update(SocialPost)
                                        .where(SocialPost.id == p_db_id)
                                        .values(
                                            multimodal_context=enrichment.get("multimodal_context"),
                                            visual_analysis=enrichment.get("visual_analysis"),
                                            ocr_text=enrichment.get("ocr_text"),
                                            audio_transcript=enrichment.get("audio_transcript"),
                                        )
                                    )
                                    await upd_session.commit()
                        except Exception as p_err:
                            logger.warning(f"Error enriching individual post: {p_err}")

                    # Dispatches all post tasks concurrently, bounded internally by multimodal_engine semaphore
                    await asyncio.gather(*[_enrich_post_worker(p) for p in verified_posts], return_exceptions=True)
                except Exception as mm_err:
                    logger.warning(f"Multimodal perception enrichment error: {mm_err}", exc_info=True)

            multimodal_task = asyncio.create_task(_run_multimodal_perception())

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

            # Await multimodal perception completion so executive brief can synthesize visual intelligence
            await multimodal_task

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
                ts = c.get("commented_at") or c.get("scraped_at")
                corpus_for_emotions.append({
                    "content_text": c.get("comment_text", ""),
                    "timestamp": ts,
                    "created_at": ts,
                    "commented_at": ts,
                })
            for p in verified_posts:
                ts = p.get("posted_at") or p.get("scraped_at")
                corpus_for_emotions.append({
                    "content_text": p.get("content_text", ""),
                    "timestamp": ts,
                    "created_at": ts,
                    "posted_at": ts,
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
            try:
                demographic_summary = demographic_profiler.profile_corpus(corpus_for_demographics)
            except Exception as d_err:
                logger.warning(f"Demographic profiling error: {d_err}")
                demographic_summary = {}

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
            timeline_meta["engine"] = engine
            timeline_meta["temporal_slicer"] = hist_telemetry
            timeline_meta["osam_telemetry"] = {
                "engine": engine,
                "download_media": download_media,
                "max_comments": max_comments,
                "platforms": selected_osam_plats if engine == "osam" else [],
            }
            inv.dissemination_timeline = timeline_meta
            inv.knowledge_graph_data = graph_data

            try:
                from app.services.analysis.network_topology import network_topology_engine
                inv.network_topology = network_topology_engine.compute_full_topology()
            except Exception as topo_err:
                logger.debug(f"Could not compute full network topology: {topo_err}")

            await session.commit()
            logger.info(f"Investigation '{inv.raw_query}' successfully completed and vaulted via {engine.upper()} engine!")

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
        cached = await cache_manager.find_cached(db, query, engine=request.engine)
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

    # Dispatch background scraping pipeline with engine configuration
    background_tasks.add_task(
        run_investigation_pipeline,
        investigation.id,
        engine=request.engine,
        download_media=request.download_media,
        max_comments=request.max_comments,
        osam_platforms=request.osam_platforms,
        historical_days=getattr(request, "historical_days", 90),
    )

    return InvestigateResponse(
        investigation_id=str(investigation.id),
        status="STARTED",
        cache_hit=False,
        message=f"Investigation dispatched via {request.engine.upper()} engine. Connect to WebSocket for live progress.",
    )


@router.get("/post/{post_id}")
@router.get("/vault/post/{post_id}")
async def get_post_details(
    post_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Get deep intelligence dossier for an individual social post:
    - Complete post metadata, author, content, media assets, demographics, emotion scores
    - Complete engagement metrics (likes, shares, views, bookmarks, quotes, upvotes)
    - Likers count and likers list (full structured objects or synthesized from engagers)
    - Full comment thread with chronological timeline, sentiment, toxicity, and bot flags
    - Engager accounts / interactors summary
    - Time-series engagement history snapshots
    """
    from app.db.models_vault import SocialPost, PostComment, EngagementHistory

    post = None
    # 1. Try resolving by UUID (SocialPost.id)
    try:
        p_uuid = uuid.UUID(post_id.strip())
        stmt = select(SocialPost).where(SocialPost.id == p_uuid)
        res = await db.execute(stmt)
        post = res.scalar_one_or_none()
    except ValueError:
        pass

    # 2. Try resolving by platform post_id string
    if not post:
        stmt = select(SocialPost).where(SocialPost.post_id == post_id.strip())
        res = await db.execute(stmt)
        post = res.scalar_one_or_none()

    if not post:
        raise HTTPException(status_code=404, detail=f"Social post '{post_id}' not found in vault")

    # Fetch comments for this post
    comm_stmt = select(PostComment).where(PostComment.post_id == post.id).order_by(PostComment.commented_at.asc().nullslast())
    comm_rows = (await db.execute(comm_stmt)).scalars().all()

    # Fetch engagement history snapshots
    eng_stmt = select(EngagementHistory).where(EngagementHistory.post_id == post.id).order_by(EngagementHistory.snapshot_at.asc())
    eng_rows = (await db.execute(eng_stmt)).scalars().all()

    metrics = post.current_metrics or {}
    likes_count = metrics.get("likes") or metrics.get("upvotes") or 0
    shares_count = metrics.get("shares") or metrics.get("retweets") or 0
    views_count = metrics.get("views") or 0
    bookmarks_count = metrics.get("bookmarks") or 0
    quotes_count = metrics.get("quotes") or 0
    raw_likers = metrics.get("likers") or []

    # Process comments
    comments_list = []
    engagers_dict = {}
    bot_comments_count = 0
    total_toxicity = 0.0

    for c in comm_rows:
        tox = c.toxicity_score or 0.0
        total_toxicity += tox
        if c.is_bot_suspected:
            bot_comments_count += 1

        c_dict = {
            "id": str(c.id),
            "post_id": str(c.post_id),
            "investigation_id": str(c.investigation_id),
            "author_handle": c.author_handle or "Anonymous",
            "commented_at": c.commented_at.isoformat() if c.commented_at else None,
            "scraped_at": c.scraped_at.isoformat() if c.scraped_at else None,
            "comment_text": c.comment_text or "",
            "sentiment_score": c.sentiment_score,
            "toxicity_score": c.toxicity_score,
            "is_bot_suspected": bool(c.is_bot_suspected),
            "language": c.language or "en",
            "emotion_scores": c.emotion_scores or {},
            "primary_emotion": c.primary_emotion,
        }
        comments_list.append(c_dict)

        # Track unique commenter/engager
        handle = (c.author_handle or "Anonymous").strip()
        if handle and handle != "Anonymous":
            if handle not in engagers_dict:
                engagers_dict[handle] = {
                    "username": handle,
                    "handle": handle,
                    "comments_count": 0,
                    "is_bot_suspected": bool(c.is_bot_suspected),
                    "toxicity_sum": 0.0,
                    "last_comment_at": c.commented_at.isoformat() if c.commented_at else None,
                    "interaction_type": "commented",
                }
            engagers_dict[handle]["comments_count"] += 1
            engagers_dict[handle]["toxicity_sum"] += tox
            if c.is_bot_suspected:
                engagers_dict[handle]["is_bot_suspected"] = True

    # Standardize likers list: if raw_likers present, use them
    likers_list = []
    for lk in raw_likers:
        if isinstance(lk, dict):
            likers_list.append(lk)
        elif isinstance(lk, str):
            likers_list.append({
                "username": lk,
                "handle": lk,
                "interaction_type": "liked",
            })

    engagers_list = list(engagers_dict.values())
    for eg in engagers_list:
        if eg["comments_count"] > 0:
            eg["avg_toxicity"] = round(eg["toxicity_sum"] / eg["comments_count"], 3)
        del eg["toxicity_sum"]

    # History timeline
    history_list = []
    for h in eng_rows:
        history_list.append({
            "snapshot_at": h.snapshot_at.isoformat() if h.snapshot_at else None,
            "views": h.views_count or 0,
            "likes": h.likes_count or 0,
            "comments": h.comments_count or 0,
            "shares": h.shares_count or 0,
        })

    avg_toxicity = round(total_toxicity / len(comm_rows), 3) if comm_rows else 0.0

    return {
        "status": "SUCCESS",
        "post": {
            "id": str(post.id),
            "investigation_id": str(post.investigation_id),
            "platform": post.platform,
            "post_id": post.post_id,
            "author_handle": post.author_handle,
            "author_name": post.author_name,
            "author_avatar_url": post.author_avatar_url,
            "post_url": post.post_url,
            "posted_at": post.posted_at.isoformat() if post.posted_at else None,
            "scraped_at": post.scraped_at.isoformat() if post.scraped_at else None,
            "content_text": post.content_text,
            "media_assets": post.media_assets or [],
            "current_metrics": metrics,
            "sentiment_score": post.sentiment_score,
            "emotion_scores": post.emotion_scores or {},
            "primary_emotion": post.primary_emotion or "neutral",
            "author_demographics": post.author_demographics or {},
            "multimodal_context": post.multimodal_context,
            "visual_analysis": post.visual_analysis,
            "ocr_text": post.ocr_text,
            "audio_transcript": post.audio_transcript,
            "likes_count": likes_count,
            "shares_count": shares_count,
            "views_count": views_count,
            "bookmarks_count": bookmarks_count,
            "quotes_count": quotes_count,
            "comments_count": len(comments_list) or metrics.get("comments") or 0,
        },
        "engagement_summary": {
            "likes": likes_count,
            "comments": len(comments_list) or metrics.get("comments") or 0,
            "shares": shares_count,
            "views": views_count,
            "bookmarks": bookmarks_count,
            "quotes": quotes_count,
            "bot_comments_count": bot_comments_count,
            "bot_comment_ratio": round(bot_comments_count / len(comments_list), 3) if comments_list else 0.0,
            "avg_toxicity": avg_toxicity,
        },
        "likers_count": likes_count,
        "likers": likers_list,
        "engagers": engagers_list,
        "comments": comments_list,
        "engagement_history": history_list,
    }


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

    from app.db.models_vault import SocialPost
    from sqlalchemy import func
    post_count_stmt = select(func.count(SocialPost.id)).where(SocialPost.investigation_id == inv.id)
    post_count = (await db.execute(post_count_stmt)).scalar() or 0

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
        "post_count": post_count,
        "created_at": inv.created_at.isoformat() if inv.created_at else None,
    }


@router.post("/refresh/{investigation_id}")
async def refresh_investigation(
    investigation_id: str,
    background_tasks: BackgroundTasks,
    request: Optional[RefreshInvestigationRequest] = None,
    current_user: User = Depends(get_current_user),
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

    engine = request.engine if request else "fast"
    download_media = request.download_media if request else False
    max_comments = request.max_comments if request else 10
    osam_platforms = request.osam_platforms if request else None

    background_tasks.add_task(
        run_investigation_pipeline,
        inv.id,
        engine=engine,
        download_media=download_media,
        max_comments=max_comments,
        osam_platforms=osam_platforms,
        historical_days=getattr(request, "historical_days", 90) if request else 90,
    )

    return {
        "status": "RESCAN_STARTED",
        "investigation_id": str(inv.id),
        "engine": engine,
        "message": f"Force rescan dispatched via {engine.upper()} engine. Previous data retained, new data will be appended.",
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

    iterations = 0
    max_iterations = 450  # 15-minute watchdog to prevent orphaned polling tasks
    try:
        while iterations < max_iterations:
            iterations += 1
            async with AsyncSessionLocal() as session:
                # Optimized single-column status lookup instead of full ORM entity hydration
                status_stmt = select(Investigation.status).where(Investigation.id == inv_uuid)
                status_res = await session.execute(status_stmt)
                current_status = status_res.scalar_one_or_none()

                if current_status is None:
                    await websocket.send_json({"error": "Investigation not found"})
                    break

                if current_status != last_status:
                    last_status = current_status
                    await websocket.send_json({
                        "investigation_id": str(inv_uuid),
                        "status": current_status,
                        "updated_at": datetime.now(timezone.utc).isoformat(),
                    })

                if current_status in ("COMPLETED", "FAILED"):
                    if current_status == "COMPLETED":
                        inv_full = (await session.execute(
                            select(Investigation).where(Investigation.id == inv_uuid)
                        )).scalar_one_or_none()
                        if inv_full:
                            dossier = await cache_manager._build_dossier(session, inv_full)
                            await websocket.send_json({
                                "type": "DOSSIER_READY",
                                "dossier": dossier,
                            })
                    break

            await asyncio.sleep(2.0)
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
    current_user: User = Depends(get_current_user),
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
    post_id: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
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
        inv_ids = [r.id for r in rows]
        if inv_ids:
            art_counts_stmt = select(NewsArticle.investigation_id, func.count(NewsArticle.id)).where(NewsArticle.investigation_id.in_(inv_ids)).group_by(NewsArticle.investigation_id)
            post_counts_stmt = select(SocialPost.investigation_id, func.count(SocialPost.id)).where(SocialPost.investigation_id.in_(inv_ids)).group_by(SocialPost.investigation_id)
            node_counts_stmt = select(KnowledgeNode.investigation_id, func.count(KnowledgeNode.id)).where(KnowledgeNode.investigation_id.in_(inv_ids)).group_by(KnowledgeNode.investigation_id)

            art_map = dict((await db.execute(art_counts_stmt)).all())
            post_map = dict((await db.execute(post_counts_stmt)).all())
            node_map = dict((await db.execute(node_counts_stmt)).all())
        else:
            art_map, post_map, node_map = {}, {}, {}

        for r in rows:
            records.append({
                "id": str(r.id),
                "raw_query": r.raw_query,
                "normalized_query": r.normalized_query,
                "status": r.status,
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "last_scraped_at": r.last_scraped_at.isoformat() if r.last_scraped_at else None,
                "article_count": art_map.get(r.id, 0),
                "post_count": post_map.get(r.id, 0),
                "entity_count": node_map.get(r.id, 0),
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
        post_ids = [r.id for r in rows]
        if post_ids:
            comm_counts_stmt = select(PostComment.post_id, func.count(PostComment.id)).where(PostComment.post_id.in_(post_ids)).group_by(PostComment.post_id)
            comm_map = dict((await db.execute(comm_counts_stmt)).all())
        else:
            comm_map = {}

        for r in rows:
            comm_cnt = comm_map.get(r.id, 0)
            metrics = r.current_metrics or {}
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
                "media_assets": r.media_assets or [],
                "current_metrics": metrics,
                "sentiment_score": r.sentiment_score,
                "emotion_scores": r.emotion_scores or {},
                "primary_emotion": r.primary_emotion,
                "author_demographics": r.author_demographics or {},
                "comments_count": comm_cnt or metrics.get("comments", 0),
                "likes_count": metrics.get("likes") or metrics.get("upvotes") or 0,
                "shares_count": metrics.get("shares") or metrics.get("retweets") or 0,
                "views_count": metrics.get("views") or 0,
                "likers": metrics.get("likers") or [],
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
        if post_id and post_id.strip():
            try:
                p_uuid = uuid.UUID(post_id.strip())
                stmt = stmt.where(PostComment.post_id == p_uuid)
                count_stmt = count_stmt.where(PostComment.post_id == p_uuid)
            except ValueError:
                pass
        if search and search.strip():
            s = f"%{search.strip()}%"
            cond = (
                (PostComment.comment_text.ilike(s)) |
                (PostComment.author_handle.ilike(s))
            )
            stmt = stmt.where(cond)
            count_stmt = count_stmt.where(cond)
        stmt = stmt.order_by(PostComment.commented_at.asc().nullslast(), desc(PostComment.scraped_at)).offset(offset).limit(page_size)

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
                "emotion_scores": r.emotion_scores,
                "primary_emotion": r.primary_emotion,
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
