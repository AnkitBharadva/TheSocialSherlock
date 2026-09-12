"""
FastAPI REST & WebSocket Server for Trinetra Master Orchestrator.
Serves the unified Master Command Center Dashboard and decoupled coordination endpoints.
"""

from __future__ import annotations
import asyncio
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Query
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from master.config import master_config_mgr
from master.models import MasterConfigModel
from master.orchestrator import MasterOrchestrator

logger = logging.getLogger("trinetra.master.api")

app = FastAPI(
    title="Trinetra Master Command Center",
    description="Defense-grade Decoupled Master Orchestrator with Mandatory Human Command Gate",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

orchestrator = MasterOrchestrator()
DASHBOARD_FILE = Path(__file__).parent / "dashboard.html"


# Request / Response Schemas
class DiscoverRequest(BaseModel):
    keyword: str = Field(..., description="Topic or entity keyword to investigate")
    limit: int = Field(default=15, ge=1, le=50, description="Max news articles to ingest")


class AuthorizeRequest(BaseModel):
    authorized_account_ids: List[str] = Field(..., description="IDs of accounts authorized to be scraped")
    overrides: Optional[Dict[str, Dict[str, Any]]] = Field(default_factory=dict, description="Per-target scrape parameter overrides")


class AddTargetRequest(BaseModel):
    entity_name: str
    platform: str
    handle: str
    profile_url: Optional[str] = None


# Endpoints
@app.get("/", response_class=HTMLResponse)
@app.get("/dashboard", response_class=HTMLResponse)
def get_dashboard():
    """Serve the Master Command Center Dashboard."""
    if DASHBOARD_FILE.exists():
        return FileResponse(DASHBOARD_FILE)
    return HTMLResponse("<h1>Trinetra Master API Online</h1><p><a href='/docs'>Swagger API Docs</a></p>")


@app.get("/api/master/config")
def get_configuration():
    """Fetch active system configuration."""
    return master_config_mgr.current.model_dump()


@app.post("/api/master/config")
def update_configuration(updates: Dict[str, Any]):
    """Update and persist master configuration live at runtime."""
    try:
        updated = master_config_mgr.save(updates)
        return {"status": "success", "config": updated.model_dump()}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/master/services")
async def get_services_health():
    """Probe connectivity to news_aggregator_agent and Osam."""
    news_online = await orchestrator.news_client.is_online()
    osam_online = await orchestrator.osam_client.is_online()
    return {
        "master": {"status": "online", "port": master_config_mgr.current.master_port},
        "news_aggregator": {
            "status": "online" if news_online else "offline",
            "url": master_config_mgr.current.news_agent_url
        },
        "osam_scrapefleet": {
            "status": "online" if osam_online else "offline",
            "url": master_config_mgr.current.osam_url
        }
    }


@app.post("/api/master/discover")
async def discover_topic(req: DiscoverRequest):
    """Stage 1: Discover candidate accounts from news and stage in manifest."""
    try:
        manifest = orchestrator.init_mission(keyword=req.keyword)
        asyncio.create_task(
            orchestrator.run_discovery_background(
                mission_id=manifest.mission_id,
                keyword=req.keyword,
                limit=req.limit
            )
        )
        return manifest.model_dump()
    except Exception as e:
        err_msg = str(e).strip() or type(e).__name__
        logger.error(f"Discovery error: {err_msg}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Discovery initialization failed: {err_msg}")




@app.get("/api/master/missions")
def list_missions():
    """List all staged and historical missions."""
    return orchestrator.list_missions()


@app.get("/api/master/missions/{mission_id}")
def get_mission_manifest(mission_id: str):
    """Retrieve full manifest for a mission."""
    manifest = orchestrator.get_manifest(mission_id)
    if not manifest:
        raise HTTPException(status_code=404, detail=f"Mission '{mission_id}' not found")
    return manifest.model_dump()


@app.post("/api/master/missions/{mission_id}/target")
def add_custom_target(mission_id: str, req: AddTargetRequest):
    """Operator adds a manual account target into a staged manifest."""
    try:
        manifest = orchestrator.add_custom_target(
            mission_id=mission_id,
            entity_name=req.entity_name,
            platform=req.platform,
            handle=req.handle,
            profile_url=req.profile_url
        )
        return manifest.model_dump()
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/master/missions/{mission_id}/authorize")
def authorize_accounts(mission_id: str, req: AuthorizeRequest):
    """Stage 2: Human Command Gate - submit authorization and parameter overrides."""
    try:
        manifest = orchestrator.authorize_accounts(
            mission_id=mission_id,
            authorized_account_ids=req.authorized_account_ids,
            parameter_overrides=req.overrides
        )
        return manifest.model_dump()
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/master/missions/{mission_id}/execute")
async def execute_scraping(mission_id: str):
    """Stage 3: Dispatch authorized accounts to Osam fleet."""
    manifest = orchestrator.get_manifest(mission_id)
    if not manifest:
        raise HTTPException(status_code=404, detail=f"Mission '{mission_id}' not found")

    # Start background execution task
    asyncio.create_task(_run_mission_background(mission_id))
    return {
        "status": "started",
        "mission_id": mission_id,
        "authorized_accounts": manifest.total_accounts_authorized
    }


async def _run_mission_background(mission_id: str):
    """Background task running the generator and logging events."""
    try:
        async for event in orchestrator.execute_fleet_mission(mission_id):
            logger.info(f"Mission {mission_id} telemetry: {event.get('event')}")
    except Exception as e:
        logger.error(f"Error in background mission execution: {e}")


@app.post("/api/master/fleet/stop-all")
async def stop_all_fleet_jobs():
    """Emergency abort for all active scraper fleet jobs."""
    stopped = await orchestrator.osam_client.stop_all_jobs()
    return {"status": "stopped" if stopped else "failed"}


@app.websocket("/ws/master/mission/{mission_id}")
async def mission_websocket(websocket: WebSocket, mission_id: str):
    """WebSocket endpoint streaming live scraping events to the dashboard."""
    await websocket.accept()
    try:
        while True:
            manifest = orchestrator.get_manifest(mission_id)
            if manifest:
                await websocket.send_json({
                    "type": "MANIFEST_UPDATE",
                    "status": manifest.status.value if hasattr(manifest.status, "value") else str(manifest.status),
                    "total_accounts": manifest.total_accounts_discovered,
                    "authorized_count": manifest.total_accounts_authorized,
                    "scraped_count": manifest.total_accounts_scraped,
                    "posts_captured": manifest.total_posts_captured,
                    "comments_captured": manifest.total_comments_captured,
                    "accounts": [a.model_dump(mode="json") for a in manifest.accounts]
                })
                if manifest.status in ("COMPLETED", "FAILED", "ABORTED"):
                    break
            await asyncio.sleep(2.0)
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.debug(f"WS error: {e}")
