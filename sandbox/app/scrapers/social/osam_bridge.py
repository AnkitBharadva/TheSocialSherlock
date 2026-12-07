"""
Osam ScrapeFleet Bridge for Sandbox OSINT.
Executes deep scraping missions via Osam, applies custom date/year/month filters,
and persists all scraped posts, comments, media, and engagement metrics directly
into PostgreSQL (social_posts, post_comments, engagement_history).
"""
import os
import re
import sys
import json
import uuid
import shutil
import asyncio
import logging
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any
from dateutil import parser as date_parser

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import AsyncSessionLocal
from app.db.models_vault import Investigation, SocialPost, PostComment, EngagementHistory
from app.scrapers.social.cookie_sync import sync_cookies_to_osam

logger = logging.getLogger("trinetra.osam_bridge")

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent
OSAM_DIR = PROJECT_ROOT / "scrapper" / "Osam"
OSAM_MAIN_PY = OSAM_DIR / "main.py"
MEDIA_OUTPUT_DIR = PROJECT_ROOT / "sandbox" / "output" / "media"
SCRATCH_BASE_DIR = PROJECT_ROOT / "sandbox" / "output" / "osam_scratch"


def _clean_handle(raw: str) -> str:
    """Cleans handle or channel string of @, #, and whitespace."""
    if not raw:
        return ""
    clean = raw.strip().lstrip("@#").strip()
    # If URL given, extract last path segment
    if "/" in clean:
        clean = [p for p in clean.split("/") if p][-1].split("?")[0]
    return clean


def _parse_iso_date(raw_date: Optional[str]) -> Optional[datetime]:
    """Safely parses timestamp string to timezone-aware datetime."""
    if not raw_date:
        return None
    try:
        dt = date_parser.parse(str(raw_date))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return datetime.now(timezone.utc)


class OsamBridge:
    """Unified bridge connecting Sandbox profile discovery with Osam's scraping engine."""

    def __init__(self):
        MEDIA_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        SCRATCH_BASE_DIR.mkdir(parents=True, exist_ok=True)

    async def scrape_target_profile(
        self,
        platform: str,
        target: str,
        min_posts: int = 15,
        max_posts: int = 20,
        max_comments: int = 10,
        year_filter: Optional[int] = None,
        month_filter: Optional[int] = None,
        download_media: bool = False,
        investigation_id: Optional[str] = None,
        db_session: Optional[AsyncSession] = None,
        pacing: str = "balanced",
        concurrency: int = 2,
        is_hashtag: bool = False,
    ) -> Dict[str, Any]:
        """
        Executes Osam scrape mission for target (profile or hashtag), persists to PostgreSQL,
        and cleans up local scratch artifacts.
        """
        plat_lower = "x" if platform.lower() in ("x", "twitter") else platform.lower()
        raw_target = target.strip()
        is_explicit_ht = raw_target.startswith("#")
        
        # Determine if this should run in search mode:
        # If target does not explicitly start with '@', it is a search query / hashtag!
        # Only if target explicitly starts with '@' is it a user profile timeline scrape!
        if raw_target.startswith("@"):
            is_search_mode = False
        else:
            is_search_mode = True

        clean_target = _clean_handle(raw_target)
        if not clean_target:
            return {"success": False, "error": "Invalid or empty target handle"}

        # 1. Ensure cookie leases are synced and fresh
        try:
            sync_cookies_to_osam()
        except Exception as ce:
            logger.warning(f"Cookie sync warning: {ce}")

        # 2. Setup isolated scratch directory for Osam CLI execution
        run_id = f"{plat_lower}_{uuid.uuid4().hex[:12]}"
        scratch_dir = SCRATCH_BASE_DIR / run_id
        scratch_dir.mkdir(parents=True, exist_ok=True)

        # Enforce 15-20 minimum posts default
        posts_to_scrape = max(min_posts, max_posts)

        # Build Osam CLI Command: preserve # for explicit hashtags, clean text for keyword queries
        target_cli_arg = f"#{clean_target}" if is_explicit_ht else clean_target
        cmd = [
            sys.executable,
            "-u",
            str(OSAM_MAIN_PY),
            plat_lower,
            target_cli_arg,
            "-p", str(posts_to_scrape),
            "-cm", str(max_comments),
            "-o", str(scratch_dir),
            "--concurrency", str(concurrency),
            "--pacing", pacing if pacing in ("stealth", "balanced", "turbo") else "balanced",
        ]
        if is_search_mode:
            cmd.append("-t")
        if download_media:
            cmd.append("-m")
        else:
            cmd.append("-nm")

        target_desc = f"#{clean_target}" if is_explicit_ht else (f"query '{clean_target}'" if is_search_mode else f"@{clean_target}")
        logger.info(f"Launching Osam ScrapeFleet mission: {plat_lower} {target_desc} ({posts_to_scrape} posts)")

        # 3. Execute Osam as an async isolated subprocess (thread pool safe on Windows)
        try:
            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "utf-8"
            res = await asyncio.to_thread(
                subprocess.run,
                cmd,
                cwd=str(OSAM_DIR),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
                timeout=300.0,
            )
            stdout_text = res.stdout or ""
            stderr_text = res.stderr or ""

            if res.returncode != 0:
                logger.warning(f"Osam process exited with code {res.returncode}. Stderr: {stderr_text[:500]}")
        except subprocess.TimeoutExpired:
            logger.error(f"Osam scraping timed out after 300s for target '{clean_target}'")
            return {"success": False, "error": "Scraping timed out after 300s"}
        except Exception as exc:
            logger.error(f"Failed to launch Osam process: {exc}")
            return {"success": False, "error": str(exc)}

        # 4. Harvest Scraped Output (merge posts.json with post_details.json and comments.json)
        profile_data: Dict[str, Any] = {}
        for pf in scratch_dir.rglob("profile.json"):
            try:
                with open(pf, "r", encoding="utf-8") as f:
                    profile_data = json.load(f)
                break
            except Exception as pe:
                logger.debug(f"Could not read profile.json: {pe}")

        posts_by_id: Dict[str, Dict[str, Any]] = {}

        # 4a. Load all base posts from posts.json (contains true engagement metrics for all discovered posts)
        for pf in scratch_dir.rglob("posts.json"):
            try:
                with open(pf, "r", encoding="utf-8") as f:
                    p_data = json.load(f)
                    if isinstance(p_data, list):
                        for p in p_data:
                            if isinstance(p, dict) and "post_id" in p:
                                posts_by_id[str(p["post_id"])] = p
            except Exception as pe:
                logger.warning(f"Could not read posts.json: {pe}")

        # 4b. Enrich with detailed post files and comments.json from worker threads
        for details_file in scratch_dir.rglob("post_details.json"):
            try:
                with open(details_file, "r", encoding="utf-8") as f:
                    p_data = json.load(f)
                    if isinstance(p_data, dict) and "post_id" in p_data:
                        pid = str(p_data["post_id"])
                        comm_file = details_file.parent / "comments.json"
                        if comm_file.exists():
                            try:
                                with open(comm_file, "r", encoding="utf-8") as cf:
                                    p_data["comments"] = json.load(cf)
                            except Exception:
                                pass
                        
                        if pid in posts_by_id:
                            if p_data.get("comments"):
                                posts_by_id[pid]["comments"] = p_data["comments"]
                            if p_data.get("engagement") and (p_data["engagement"].get("like_count") or p_data["engagement"].get("comment_count")):
                                posts_by_id[pid]["engagement"] = p_data["engagement"]
                            # Only enrich caption if it's not a dummy placeholder
                            det_caption = p_data.get("caption")
                            if det_caption and not det_caption.startswith(f"Tweet {pid}"):
                                posts_by_id[pid]["caption"] = det_caption
                        else:
                            posts_by_id[pid] = p_data
            except Exception as ex:
                logger.debug(f"Could not read {details_file}: {ex}")

        # Fallback check for any other .json with post_id
        if not posts_by_id:
            for jf in scratch_dir.rglob("*.json"):
                if jf.name not in ("profile.json", "comments.json"):
                    try:
                        with open(jf, "r", encoding="utf-8") as f:
                            p_data = json.load(f)
                            if isinstance(p_data, dict) and "post_id" in p_data:
                                posts_by_id[str(p_data["post_id"])] = p_data
                    except Exception:
                        pass

        posts_list = list(posts_by_id.values())
        logger.info(f"Osam extracted {len(posts_list)} raw posts for {plat_lower} {target_desc}")

        # 5. Apply Date / Year / Month Filtering (if requested)
        filtered_posts = []
        for post in posts_list:
            dt = _parse_iso_date(post.get("posted_at"))
            if year_filter and dt and dt.year != year_filter:
                continue
            if month_filter and dt and dt.month != month_filter:
                continue
            filtered_posts.append((post, dt))

        if not filtered_posts and posts_list and (year_filter or month_filter):
            logger.info(f"Filter year={year_filter}, month={month_filter} matched 0 posts; preserving {len(posts_list)} raw posts")
            filtered_posts = [(p, _parse_iso_date(p.get("posted_at"))) for p in posts_list]

        # 6. Migrate Media to permanent media directory
        permanent_media_map: Dict[str, str] = {}
        for media_dir in scratch_dir.rglob("media"):
            if media_dir.is_dir():
                for mf in media_dir.iterdir():
                    if mf.is_file():
                        perm_dest = MEDIA_OUTPUT_DIR / f"{plat_lower}_{clean_target}_{mf.name}"
                        try:
                            shutil.copy2(mf, perm_dest)
                            permanent_media_map[mf.name] = str(perm_dest.relative_to(PROJECT_ROOT / "sandbox")).replace("\\", "/")
                        except Exception as me:
                            logger.debug(f"Media migration error: {me}")

        # 7. Direct PostgreSQL Storage
        should_close_session = False
        session = db_session
        if session is None:
            session = AsyncSessionLocal()
            should_close_session = True

        saved_posts = []
        saved_comments_count = 0

        try:
            # Resolve or create target investigation
            target_inv_id = None
            if investigation_id:
                try:
                    target_inv_id = uuid.UUID(str(investigation_id))
                except ValueError:
                    target_inv_id = None

            if not target_inv_id:
                inv_raw_query = f"Target Deep Scrape: #{clean_target}" if (is_search_mode and is_explicit_ht) else (f"Target Deep Scrape: '{clean_target}'" if is_search_mode else f"Target Profile: @{clean_target}")
                inv_raw_query += f" ({plat_lower})"
                
                # Check if dedicated investigation for this target already exists
                stmt_find = select(Investigation).where(Investigation.raw_query == inv_raw_query).limit(1)
                existing_inv = (await session.execute(stmt_find)).scalar_one_or_none()

                if existing_inv:
                    target_inv_id = existing_inv.id
                else:
                    new_inv = Investigation(
                        raw_query=inv_raw_query,
                        normalized_query=f"osam_{plat_lower}_{re.sub(r'[^a-zA-Z0-9_]', '_', clean_target[:30])}",
                        status="COMPLETED",
                    )
                    session.add(new_inv)
                    await session.flush()
                    target_inv_id = new_inv.id

            author_full_name = None
            author_avatar = None
            if profile_data:
                ident = profile_data.get("identity", {})
                author_full_name = ident.get("full_name") or ident.get("name")
                author_avatar = ident.get("profile_pic_url")

            # Ingest each post and its comments directly into PostgreSQL
            for post_item, dt in filtered_posts:
                pid = str(post_item.get("post_id", ""))
                if not pid:
                    pid = f"osam_{hash(post_item.get('post_url', clean_target))}"

                # Engagement metrics mapping
                eng = post_item.get("engagement") or {}
                metrics = {
                    "likes": eng.get("like_count", 0),
                    "comments": eng.get("comment_count", 0),
                    "shares": eng.get("retweet_count") or eng.get("share_count", 0),
                    "views": eng.get("view_count", 0),
                    "quotes": eng.get("quote_count", 0),
                    "bookmarks": eng.get("bookmark_count", 0),
                    "post_type": "target_account",
                    "is_target_profile_post": True,
                    "scraped_by": "OsamScrapeFleet",
                }

                # Media assets mapping
                media_assets = []
                for m in post_item.get("media", []):
                    m_url = m.get("media_url", "")
                    m_type = m.get("media_type", "photo")
                    m_loc = m.get("local_path", "")
                    filename = Path(m_loc).name if m_loc else ""
                    perm_path = permanent_media_map.get(filename, m_loc)
                    media_assets.append({
                        "url": m_url,
                        "type": m_type,
                        "local_path": perm_path,
                        "alt_text": m.get("alt_text"),
                    })

                content_text = post_item.get("caption") or post_item.get("full_text") or post_item.get("text") or ""
                p_url = post_item.get("post_url") or f"https://{plat_lower}.com/i/status/{pid}"
                if "/" in p_url:
                    path_segments = [seg for seg in p_url.split("/") if seg]
                    if any(not seg.isascii() or seg.startswith(("#", "@")) for seg in path_segments):
                        p_url = f"https://{plat_lower}.com/i/status/{pid}"

                # Resolve author for hashtag vs profile
                post_author = (
                    post_item.get("author_username")
                    or post_item.get("author")
                    or post_item.get("author_handle")
                    or post_item.get("screen_name")
                )
                if not post_author and p_url and ("x.com/" in p_url or "twitter.com/" in p_url):
                    m_auth = re.search(r'(?:x|twitter)\.com/([^/]+)/status', p_url)
                    if m_auth and m_auth.group(1).lower() not in ("i", "status", "intent"):
                        post_author = f"@{m_auth.group(1)}"

                if not post_author:
                    if is_search_mode:
                        post_author = f"#{clean_target}" if is_explicit_ht else f"Search: {clean_target}"
                    else:
                        post_author = f"@{clean_target}"

                if not post_author.startswith(("@", "#", "Search:")):
                    post_author = f"@{post_author}"
                post_author_name = (
                    post_item.get("author_name")
                    or (post_author if post_author and not post_author.startswith("@") else None)
                    or author_full_name
                    or clean_target
                )

                # Check if post already exists in PostgreSQL
                stmt = select(SocialPost).where(
                    SocialPost.investigation_id == target_inv_id,
                    SocialPost.platform == plat_lower,
                    SocialPost.post_id == pid,
                )
                existing_post = (await session.execute(stmt)).scalar_one_or_none()

                # Emotion & multi-dimensional sentiment analysis for post (Tier 2 DeBERTa prioritized)
                from app.services.analysis.tiered_sentiment_router import tiered_sentiment_router
                post_analysis = tiered_sentiment_router.route_single(
                    content_text or "",
                    author_handle=post_author,
                    is_parent_post=True,
                )
                p_sentiment = post_analysis["sentiment_score"]
                emo = {
                    "emotion_scores": post_analysis["emotion_scores"],
                    "primary_emotion": post_analysis["primary_emotion"],
                }

                if existing_post:
                    # Update metrics & media
                    existing_post.current_metrics = metrics
                    existing_post.sentiment_score = p_sentiment
                    existing_post.emotion_scores = emo["emotion_scores"]
                    existing_post.primary_emotion = emo["primary_emotion"]
                    if media_assets:
                        existing_post.media_assets = media_assets
                    if content_text and not existing_post.content_text:
                        existing_post.content_text = content_text
                    post_row = existing_post
                else:
                    post_row = SocialPost(
                        investigation_id=target_inv_id,
                        platform=plat_lower,
                        post_id=pid,
                        author_handle=post_author,
                        author_name=post_author_name,
                        author_avatar_url=author_avatar,
                        post_url=p_url,
                        posted_at=dt,
                        scraped_at=datetime.now(timezone.utc),
                        content_text=content_text,
                        media_assets=media_assets,
                        current_metrics=metrics,
                        sentiment_score=p_sentiment,
                        emotion_scores=emo["emotion_scores"],
                        primary_emotion=emo["primary_emotion"],
                    )
                    session.add(post_row)
                    await session.flush()

                # Persist engagement snapshot
                eng_history = EngagementHistory(
                    post_id=post_row.id,
                    snapshot_at=datetime.now(timezone.utc),
                    views_count=metrics.get("views", 0),
                    likes_count=metrics.get("likes", 0),
                    comments_count=metrics.get("comments", 0),
                    shares_count=metrics.get("shares", 0),
                )
                session.add(eng_history)

                # Persist comments for this post using batched 3-tier routing
                comments_raw = post_item.get("comments") or []
                comments_payload = [
                    {
                        "comment_text": c.get("text") or c.get("comment_text") or "",
                        "author_handle": c.get("username") or c.get("author_handle") or "anonymous",
                    }
                    for c in comments_raw
                ]
                comments_analyses = tiered_sentiment_router.route_batch(comments_payload)
                post_comments_list = []

                for c, c_analysis in zip(comments_raw, comments_analyses):
                    c_user = c.get("username") or c.get("author_handle") or "anonymous"
                    c_text = c.get("text") or c.get("comment_text") or ""
                    c_date = _parse_iso_date(c.get("created_at") or c.get("posted_at"))
                    c_likes = c.get("like_count", 0)

                    c_sentiment = c_analysis["sentiment_score"]
                    c_emo_scores = c_analysis["emotion_scores"]
                    c_primary = c_analysis["primary_emotion"]
                    c_bot = c_analysis.get("is_bot_suspected", False)
                    c_tox = c_analysis.get("toxicity_score", 0.0)

                    comm_row = PostComment(
                        post_id=post_row.id,
                        investigation_id=target_inv_id,
                        author_handle=f"@{c_user.lstrip('@')}",
                        commented_at=c_date,
                        scraped_at=datetime.now(timezone.utc),
                        comment_text=c_text,
                        sentiment_score=c_sentiment,
                        toxicity_score=c_tox,
                        is_bot_suspected=c_bot,
                        emotion_scores=c_emo_scores,
                        primary_emotion=c_primary,
                    )
                    session.add(comm_row)
                    saved_comments_count += 1
                    post_comments_list.append({
                        "author_handle": f"@{c_user.lstrip('@')}",
                        "comment_text": c_text,
                        "commented_at": c_date.isoformat() if c_date else None,
                        "sentiment_score": c_sentiment,
                        "emotion_scores": c_emo_scores,
                        "primary_emotion": c_primary,
                        "is_bot_suspected": c_bot,
                        "tier_provenance": c_analysis.get("tier_provenance", "TIER_1_RULE"),
                    })

                saved_posts.append({
                    "post_id": pid,
                    "platform": plat_lower,
                    "author": post_author,
                    "author_handle": post_author,
                    "author_name": post_author_name,
                    "author_avatar_url": author_avatar,
                    "url": p_url,
                    "post_url": p_url,
                    "posted_at": dt.isoformat() if dt else None,
                    "metrics": metrics,
                    "current_metrics": metrics,
                    "content": content_text,
                    "content_text": content_text,
                    "snippet": content_text[:140] if content_text else "",
                    "sentiment": p_sentiment,
                    "sentiment_score": p_sentiment,
                    "emotion_scores": emo["emotion_scores"],
                    "primary_emotion": emo["primary_emotion"],
                    "media_assets": media_assets,
                    "comments": post_comments_list,
                    "is_target_profile_post": True,
                    "disambiguation_status": "OFFICIAL_TARGET_POST",
                    "relevance_confidence": 1.0,
                })

            # Commit all changes directly to PostgreSQL
            await session.commit()
            logger.info(
                f"PostgreSQL direct persistence complete: {len(saved_posts)} posts, "
                f"{saved_comments_count} comments saved for {plat_lower} @{clean_target}"
            )

            # ─── Tri-Store Sync: FalkorDB (Graph) + Qdrant (Vectors) ──────────
            try:
                from app.db.falkordb_client import falkordb_client
                from app.db.qdrant_client import qdrant_manager

                for sp in saved_posts:
                    clean_author = sp.get("author", "").lstrip("@#")
                    # FalkorDB Node & Edge Ingestion
                    falkordb_client.upsert_user(
                        handle=clean_author,
                        platform=plat_lower,
                    )
                    falkordb_client.upsert_post(
                        post_id=sp["post_id"],
                        platform=plat_lower,
                        author_handle=clean_author,
                        content=sp.get("content", ""),
                        created_at=sp.get("posted_at", ""),
                        sentiment=sp.get("sentiment", 0.0),
                        primary_emotion=sp.get("primary_emotion", ""),
                        likes=sp.get("metrics", {}).get("likes", 0),
                        comments=sp.get("metrics", {}).get("comments", 0),
                        shares=sp.get("metrics", {}).get("shares", 0),
                    )

                    # Tag topic if search mode / hashtag
                    if is_search_mode or is_explicit_ht:
                        falkordb_client.tag_topic(sp["post_id"], clean_target)

                    # Qdrant Vector Embedding Ingestion
                    if sp.get("content"):
                        qdrant_manager.upsert_document(
                            text=sp["content"],
                            metadata={
                                "platform": plat_lower,
                                "author": clean_author,
                                "post_id": sp["post_id"],
                                "source_url": sp.get("url", ""),
                                "investigation_id": str(target_inv_id) if target_inv_id else "",
                                "sentiment": sp.get("sentiment", 0.0),
                                "primary_emotion": sp.get("primary_emotion", ""),
                                "emotion_scores": sp.get("emotion_scores", {}),
                            },
                            doc_id=sp["post_id"]
                        )

                logger.info(f"[Tri-Store] Synchronized {len(saved_posts)} items into FalkorDB and Qdrant.")
            except Exception as sync_err:
                logger.warning(f"[Tri-Store] Non-fatal graph/vector sync error: {sync_err}")

        except Exception as dbe:
            logger.error(f"Error persisting Osam posts to PostgreSQL: {dbe}")
            await session.rollback()
            return {"success": False, "error": f"Database error: {dbe}"}
        finally:
            if should_close_session:
                await session.close()

            # 8. Clean up temporary scratch directory (no residual local JSON clutter)
            try:
                if scratch_dir.exists():
                    shutil.rmtree(scratch_dir, ignore_errors=True)
            except Exception:
                pass

        return {
            "success": True,
            "platform": plat_lower,
            "target": clean_target,
            "posts_ingested": len(saved_posts),
            "comments_ingested": saved_comments_count,
            "investigation_id": str(target_inv_id) if target_inv_id else None,
            "posts": saved_posts,
        }


# Singleton Bridge Instance
osam_bridge = OsamBridge()
