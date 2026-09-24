"""
Trinetra // Fleet Proxy — Reverse proxy to Osam ScrapeFleet backend.
Forwards all /api/fleet/* HTTP requests and /ws/fleet/* WebSocket
connections to the Osam GUI server running at OSAM_FLEET_URL.
"""
import os
import asyncio
import logging
import httpx
from fastapi import APIRouter, Request, Response, WebSocket, WebSocketDisconnect

logger = logging.getLogger("trinetra.fleet_proxy")

OSAM_FLEET_URL = os.getenv("OSAM_FLEET_URL", "http://localhost:8080").rstrip("/")
OSAM_WS_URL = OSAM_FLEET_URL.replace("http://", "ws://").replace("https://", "wss://")

router = APIRouter(prefix="/api/fleet", tags=["fleet-proxy"])


@router.get("/health")
async def fleet_health():
    """Check if Osam backend is reachable."""
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            r = await client.get(f"{OSAM_FLEET_URL}/api/jobs")
            return {
                "status": "online",
                "osam_url": OSAM_FLEET_URL,
                "http_status": r.status_code
            }
    except Exception as e:
        return {
            "status": "offline",
            "osam_url": OSAM_FLEET_URL,
            "error": str(e)
        }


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
