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
        download_media: bool = True,
        investigation_id: Optional[str] = None,
        db_session: Optional[AsyncSession] = None,
    ) -> Dict[str, Any]:
        """
        Executes Osam scrape mission for target, persists to PostgreSQL, and cleans up local JSON.
        """
        plat_lower = "x" if platform.lower() in ("x", "twitter") else platform.lower()
        clean_target = _clean_handle(target)
        if not clean_target:
            return {"success": False, "error": "Invalid or empty target handle"}

        # 1. Ensure cookie leases are synced and fresh
        try:
            sync_cookies_to_osam()
        except Exception as ce:
            logger.warning(f"Cookie sync warning: {ce}")

        # 2. Setup isolated scratch directory for Osam CLI execution
        run_id = f"{plat_lower}_{clean_target}_{uuid.uuid4().hex[:8]}"
        scratch_dir = SCRATCH_BASE_DIR / run_id
        scratch_dir.mkdir(parents=True, exist_ok=True)

        # Enforce 15-20 minimum posts default
        posts_to_scrape = max(min_posts, max_posts)

        # Build Osam CLI Command
        cmd = [
            sys.executable,
            "-u",
            str(OSAM_MAIN_PY),
            plat_lower,
            clean_target,
            "-p", str(posts_to_scrape),
            "-cm", str(max_comments),
            "-o", str(scratch_dir),
            "--concurrency", "2",
        ]
        if download_media:
            cmd.append("-m")
        else:
            cmd.append("-nm")

        logger.info(f"Launching Osam ScrapeFleet mission: {plat_lower} @{clean_target} ({posts_to_scrape} posts)")

        # 3. Execute Osam as an async isolated subprocess
        stdout_lines = []
        stderr_lines = []
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=str(OSAM_DIR),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            stdout_bytes, stderr_bytes = await asyncio.wait_for(proc.communicate(), timeout=300.0)
            stdout_text = stdout_bytes.decode("utf-8", errors="replace") if stdout_bytes else ""
            stderr_text = stderr_bytes.decode("utf-8", errors="replace") if stderr_bytes else ""

            if proc.returncode != 0:
                logger.warning(f"Osam process exited with code {proc.returncode}. Stderr: {stderr_text[:500]}")
        except asyncio.TimeoutError:
            logger.error(f"Osam scraping timed out after 300s for @{clean_target}")
            try:
                proc.kill()
            except Exception:
                pass
            return {"success": False, "error": "Scraping timed out after 300s"}
        except Exception as exc:
            logger.error(f"Failed to launch Osam process: {exc}")
            return {"success": False, "error": str(exc)}

        # 4. Harvest Scraped Output
        target_out_dir = scratch_dir / plat_lower / clean_target
        posts_file = target_out_dir / "posts.json"
        profile_file = target_out_dir / "profile.json"
        media_dir = target_out_dir / "media"

        profile_data: Dict[str, Any] = {}
        if profile_file.exists():
            try:
                with open(profile_file, "r", encoding="utf-8") as pf:
                    profile_data = json.load(pf)
            except Exception as pe:
                logger.debug(f"Could not read profile.json: {pe}")

        posts_list: List[Dict[str, Any]] = []
        if posts_file.exists():
            try:
                with open(posts_file, "r", encoding="utf-8") as pf:
                    posts_list = json.load(pf)
            except Exception as pe:
                logger.warning(f"Could not read posts.json: {pe}")

        # Fallback: check individual post json files in target directory
        if not posts_list and target_out_dir.exists():
            for post_file in target_out_dir.glob("*.json"):
                if post_file.name != "profile.json":
                    try:
                        with open(post_file, "r", encoding="utf-8") as f:
                            p_data = json.load(f)
                            if isinstance(p_data, dict) and "post_id" in p_data:
                                posts_list.append(p_data)
                    except Exception:
                        pass

        logger.info(f"Osam extracted {len(posts_list)} raw posts for {plat_lower} @{clean_target}")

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
        if media_dir.exists():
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
                # Find latest active investigation or create dedicated target dossier investigation
                latest_inv = (await session.execute(
                    select(Investigation).order_by(Investigation.created_at.desc()).limit(1)
                )).scalar_one_or_none()

                if latest_inv:
                    target_inv_id = latest_inv.id
                else:
                    new_inv = Investigation(
                        raw_query=f"Target Profile Scraping: @{clean_target} ({plat_lower})",
                        normalized_query=f"osam_{plat_lower}_{clean_target}",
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
                p_url = post_item.get("post_url") or f"https://{plat_lower}.com/{clean_target}/status/{pid}"

                # Check if post already exists in PostgreSQL
                stmt = select(SocialPost).where(
                    SocialPost.investigation_id == target_inv_id,
                    SocialPost.platform == plat_lower,
                    SocialPost.post_id == pid,
                )
                existing_post = (await session.execute(stmt)).scalar_one_or_none()

                if existing_post:
                    # Update metrics & media
                    existing_post.current_metrics = metrics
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
                        author_handle=f"@{clean_target}",
                        author_name=author_full_name or clean_target,
                        author_avatar_url=author_avatar,
                        post_url=p_url,
                        posted_at=dt,
                        scraped_at=datetime.now(timezone.utc),
                        content_text=content_text,
                        media_assets=media_assets,
                        current_metrics=metrics,
                        sentiment_score=0.0,
                    )
                    session.add(post_row)
                    await session.flush()

                saved_posts.append({
                    "post_id": pid,
                    "platform": plat_lower,
                    "author": f"@{clean_target}",
                    "url": p_url,
                    "posted_at": dt.isoformat() if dt else None,
                    "metrics": metrics,
                    "snippet": content_text[:120] if content_text else "",
                })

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

                # Persist comments for this post
                comments_raw = post_item.get("comments") or []
                for c in comments_raw:
                    c_user = c.get("username") or c.get("author_handle") or "anonymous"
                    c_text = c.get("text") or c.get("comment_text") or ""
                    c_date = _parse_iso_date(c.get("created_at") or c.get("posted_at"))
                    c_likes = c.get("like_count", 0)

                    comm_row = PostComment(
                        post_id=post_row.id,
                        investigation_id=target_inv_id,
                        author_handle=f"@{c_user.lstrip('@')}",
                        commented_at=c_date,
                        scraped_at=datetime.now(timezone.utc),
                        comment_text=c_text,
                        sentiment_score=0.0,
                    )
                    session.add(comm_row)
                    saved_comments_count += 1

            # Commit all changes directly to PostgreSQL
            await session.commit()
            logger.info(
                f"PostgreSQL direct persistence complete: {len(saved_posts)} posts, "
                f"{saved_comments_count} comments saved for {plat_lower} @{clean_target}"
            )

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
            "posts": saved_posts[:10],
        }


# Singleton Bridge Instance
osam_bridge = OsamBridge()
