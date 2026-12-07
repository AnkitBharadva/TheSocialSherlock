"""
Trinetra // Fleet Proxy — Reverse proxy to Osam ScrapeFleet backend.
Forwards all /api/fleet/* HTTP requests and /ws/fleet/* WebSocket
connections to the Osam GUI server running at OSAM_FLEET_URL.
"""
import os
import json
import asyncio
import logging
import httpx
from fastapi import APIRouter, Request, Response, WebSocket, WebSocketDisconnect

logger = logging.getLogger("trinetra.fleet_proxy")

OSAM_FLEET_URL = os.getenv("OSAM_FLEET_URL", "http://127.0.0.1:8080").rstrip("/")
OSAM_WS_URL = OSAM_FLEET_URL.replace("http://", "ws://").replace("https://", "wss://")

router = APIRouter(prefix="/api/fleet", tags=["fleet-proxy"])
media_router = APIRouter(prefix="/api/media", tags=["fleet-media-proxy"])


@media_router.api_route("/{path:path}", methods=["GET", "HEAD"])
async def proxy_media_to_osam(request: Request, path: str):
    """Forward /api/media/{path} to Osam's /api/media/{path}."""
    return await proxy_to_osam(request, f"media/{path}")


@router.post("/data/{platform}/{target:path}/sync-to-vault")
async def sync_target_to_vault(platform: str, target: str):
    """
    Import/Sync scraped Osam target data into PostgreSQL (investigations, social_posts, post_comments).
    """
    from pathlib import Path
    import json
    import uuid
    import re
    from datetime import datetime, timezone
    from dateutil import parser as date_parser
    from sqlalchemy import select
    from fastapi import HTTPException
    from app.db.database import AsyncSessionLocal
    from app.db.models_vault import Investigation, SocialPost, PostComment

    PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
    DATA_DIR = PROJECT_ROOT / "scrapper" / "Osam" / "data"
    plat_lower = platform.lower()
    clean_target = target.strip().lstrip("@#")
    target_dir = (DATA_DIR / plat_lower / clean_target).resolve()

    if not target_dir.exists() or not target_dir.is_relative_to(DATA_DIR.resolve()):
        raise HTTPException(status_code=404, detail=f"Scraped target directory not found: {plat_lower}/{clean_target}")

    profile_data = {}
    prof_file = target_dir / "profile.json"
    if prof_file.exists():
        try:
            with open(prof_file, "r", encoding="utf-8") as f:
                profile_data = json.load(f)
        except Exception:
            pass

    ident = profile_data.get("identity", {}) if isinstance(profile_data, dict) else {}
    author_full_name = ident.get("full_name") or profile_data.get("full_name") or clean_target
    author_avatar = ident.get("profile_pic_url") or profile_data.get("profile_pic_url")

    posts_to_import = []
    
    # 1. Monolithic posts.json
    pjson_file = target_dir / "posts.json"
    if pjson_file.exists():
        try:
            with open(pjson_file, "r", encoding="utf-8") as f:
                p_arr = json.load(f)
                if isinstance(p_arr, list):
                    posts_to_import.extend(p_arr)
        except Exception:
            pass

    # 2. Level 3 isolated directories
    NON_POST_DIRS = {"media", "comment_media", "network", "stories", "highlights", "profile_banner"}
    for d in sorted(target_dir.iterdir(), reverse=True):
        if d.is_dir() and d.name.lower() not in NON_POST_DIRS:
            det_file = d / "post_details.json"
            if det_file.exists():
                try:
                    with open(det_file, "r", encoding="utf-8") as f:
                        det = json.load(f)
                    comm_file = d / "comments.json"
                    if comm_file.exists():
                        try:
                            with open(comm_file, "r", encoding="utf-8") as cf:
                                det["comments"] = json.load(cf)
                        except Exception:
                            pass
                    posts_to_import.append(det)
                except Exception:
                    pass

    if not posts_to_import:
        return {"status": "no_data", "message": "No posts found in target folder to sync.", "imported_posts": 0}

    async with AsyncSessionLocal() as session:
        try:
            inv_raw_query = f"Fleet Scrape: @{clean_target} ({plat_lower})"
            inv_norm = f"fleet_{plat_lower}_{re.sub(r'[^a-zA-Z0-9_]', '_', clean_target[:30])}"

            stmt_find = select(Investigation).where(Investigation.normalized_query == inv_norm).limit(1)
            existing_inv = (await session.execute(stmt_find)).scalar_one_or_none()

            if existing_inv:
                inv_id = existing_inv.id
                existing_inv.last_scraped_at = datetime.now(timezone.utc)
            else:
                new_inv = Investigation(
                    raw_query=inv_raw_query,
                    normalized_query=inv_norm,
                    status="COMPLETED",
                    last_scraped_at=datetime.now(timezone.utc)
                )
                session.add(new_inv)
                await session.flush()
                inv_id = new_inv.id

            imported_posts_count = 0
            imported_comments_count = 0

            for p in posts_to_import:
                pid = str(p.get("post_id") or "")
                if not pid:
                    continue

                eng = p.get("engagement") or {}
                metrics = {
                    "likes": eng.get("like_count", 0) or 0,
                    "comments": eng.get("comment_count", 0) or 0,
                    "shares": eng.get("share_count", 0) or 0,
                    "views": eng.get("view_count", 0) or 0,
                    "plays": eng.get("play_count", 0) or 0,
                    "scraped_by": "OsamFleetStudio",
                }

                media_assets = []
                for m in p.get("media", []) or []:
                    m_loc = m.get("local_path", "")
                    media_assets.append({
                        "url": m.get("media_url", ""),
                        "type": m.get("media_type", "photo"),
                        "local_path": m_loc,
                    })

                content_text = p.get("caption") or p.get("text") or ""
                p_url = p.get("post_url") or f"https://www.{plat_lower}.com/p/{pid}"

                posted_at_dt = None
                if p.get("posted_at"):
                    try:
                        posted_at_dt = date_parser.parse(str(p["posted_at"]))
                        if posted_at_dt.tzinfo is None:
                            posted_at_dt = posted_at_dt.replace(tzinfo=timezone.utc)
                    except Exception:
                        posted_at_dt = datetime.now(timezone.utc)

                stmt_p = select(SocialPost).where(
                    SocialPost.investigation_id == inv_id,
                    SocialPost.platform == plat_lower,
                    SocialPost.post_id == pid
                )
                post_record = (await session.execute(stmt_p)).scalar_one_or_none()

                if not post_record:
                    post_record = SocialPost(
                        investigation_id=inv_id,
                        platform=plat_lower,
                        post_id=pid,
                        author_handle=f"@{clean_target}",
                        author_name=author_full_name,
                        author_avatar_url=author_avatar,
                        post_url=p_url,
                        content_text=content_text,
                        posted_at=posted_at_dt or datetime.now(timezone.utc),
                        current_metrics=metrics,
                        media_assets=media_assets,
                    )
                    session.add(post_record)
                    await session.flush()
                    imported_posts_count += 1
                else:
                    post_record.current_metrics = metrics
                    post_record.media_assets = media_assets
                    if content_text:
                        post_record.content_text = content_text

                raw_comments = p.get("comments") or []
                for c in raw_comments:
                    c_text = c.get("text") or c.get("content") or ""
                    if not c_text:
                        continue

                    c_author = f"@{c.get('username') or c.get('author') or 'anonymous'}"
                    stmt_c = select(PostComment).where(
                        PostComment.post_id == post_record.id,
                        PostComment.comment_text == c_text
                    )
                    existing_c = (await session.execute(stmt_c)).scalar_one_or_none()
                    if not existing_c:
                        c_dt = None
                        if c.get("posted_at"):
                            try:
                                c_dt = date_parser.parse(str(c["posted_at"]))
                                if c_dt.tzinfo is None:
                                    c_dt = c_dt.replace(tzinfo=timezone.utc)
                            except Exception:
                                c_dt = None

                        new_c = PostComment(
                            investigation_id=inv_id,
                            post_id=post_record.id,
                            author_handle=c_author,
                            commented_at=c_dt or datetime.now(timezone.utc),
                            comment_text=c_text,
                        )
                        session.add(new_c)
                        imported_comments_count += 1

            await session.commit()
            return {
                "status": "success",
                "message": f"Successfully synced {imported_posts_count} posts and {imported_comments_count} comments into Investigation Vault!",
                "investigation_id": str(inv_id),
                "imported_posts": imported_posts_count,
                "imported_comments": imported_comments_count
            }
        except Exception as e:
            await session.rollback()
            logger.error(f"Failed to sync target {target} to vault: {e}")
            raise HTTPException(status_code=500, detail=f"Database sync failed: {str(e)}")


@router.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def proxy_to_osam(request: Request, path: str):
    """Forward any /api/fleet/{path} to Osam's /api/{path}."""
    target_url = f"{OSAM_FLEET_URL}/api/{path}"
    if request.url.query:
        target_url += f"?{request.url.query}"

    body = await request.body()
    headers = dict(request.headers)
    headers.pop("host", None)
    headers.pop("content-length", None)

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.request(
                method=request.method,
                url=target_url,
                content=body if body else None,
                headers=headers,
            )
            content_type = resp.headers.get("content-type", "application/json")
            excluded = {"transfer-encoding", "content-encoding", "content-length", "connection"}
            resp_headers = {k: v for k, v in resp.headers.items() if k.lower() not in excluded}
            return Response(
                content=resp.content,
                status_code=resp.status_code,
                headers=resp_headers,
                media_type=content_type,
            )
    except httpx.ConnectError:
        return Response(
            content='{"error":"Osam Fleet server is offline","status":"offline"}',
            status_code=503,
            media_type="application/json",
        )
    except Exception as e:
        logger.error(f"[FleetProxy] Error forwarding to {target_url}: {e}")
        return Response(
            content=f'{{"error":"Fleet proxy request failed","detail":"{str(e)}"}}',
            status_code=502,
            media_type="application/json",
        )


async def _auto_sync_completed_job(job_id: str):
    """Automatically ingest completed Osam scraping mission targets into PostgreSQL."""
    try:
        await asyncio.sleep(1.0)
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{OSAM_FLEET_URL}/api/jobs/{job_id}")
            if resp.status_code == 200:
                job_data = resp.json()
                platform = job_data.get("platform")
                targets = job_data.get("targets", [])
                for tgt in targets:
                    logger.info(f"[AutoIngest] Automatically syncing {platform}/@{tgt} into PostgreSQL Vault...")
                    await sync_target_to_vault(platform, tgt)
    except Exception as e:
        logger.error(f"[AutoIngest] Error auto-syncing job {job_id} into vault: {e}")


# ─── WebSocket Proxy Handlers ────────────────────────────────────────────────

async def proxy_fleet_websocket(websocket: WebSocket, job_id: str):
    """Bidirectional WebSocket relay: client ↔ Osam /ws/{job_id}."""
    await websocket.accept()
    import websockets as ws_lib

    target_ws = f"{OSAM_WS_URL}/ws/{job_id}"
    try:
        async with ws_lib.connect(target_ws) as osam_ws:
            async def fwd_to_client():
                try:
                    async for msg in osam_ws:
                        await websocket.send_text(msg)
                        try:
                            d = json.loads(msg)
                            if d.get("type") == "complete" and d.get("status") == "completed":
                                asyncio.create_task(_auto_sync_completed_job(job_id))
                        except Exception:
                            pass
                except Exception:
                    pass

            async def fwd_to_osam():
                try:
                    while True:
                        data = await websocket.receive_text()
                        await osam_ws.send(data)
                except Exception:
                    pass

            await asyncio.gather(fwd_to_client(), fwd_to_osam())
    except (WebSocketDisconnect, Exception) as err:
        logger.debug(f"[FleetProxy WS] WebSocket relay ended: {err}")
    finally:
        try:
            await websocket.close()
        except Exception:
            pass


async def proxy_auto_sync_websocket(websocket: WebSocket):
    """Bidirectional WebSocket relay: client ↔ Osam /ws/auto-sync."""
    await websocket.accept()
    import websockets as ws_lib

    target_ws = f"{OSAM_WS_URL}/ws/auto-sync"
    try:
        async with ws_lib.connect(target_ws) as osam_ws:
            async def fwd_to_client():
                try:
                    async for msg in osam_ws:
                        await websocket.send_text(msg)
                except Exception:
                    pass

            async def fwd_to_osam():
                try:
                    while True:
                        data = await websocket.receive_text()
                        await osam_ws.send(data)
                except Exception:
                    pass

            await asyncio.gather(fwd_to_client(), fwd_to_osam())
    except (WebSocketDisconnect, Exception) as err:
        logger.debug(f"[FleetProxy AutoSync WS] WebSocket relay ended: {err}")
    finally:
        try:
            await websocket.close()
        except Exception:
            pass
