"""
OSINT Pipeline — FastAPI Application Entrypoint.
Assembles all routes, middleware, and startup hooks.
"""
import os
import sys
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config


# ─── Lifespan (startup/shutdown) ─────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown hooks."""
    print("=" * 60)
    print("  [+] OSINT / Social Sherlock Pipeline -- Starting Up")
    print("=" * 60)

    # 1. Initialize PostgreSQL tables
    try:
        from app.db.database import init_db
        await init_db()
        print("  [OK] PostgreSQL tables initialized")
    except Exception as e:
        print(f"  [WARN] PostgreSQL init failed: {e}")
        print("         Make sure PostgreSQL is running and DATABASE_URL is correct")

    # 2. Initialize Qdrant collection
    try:
        from app.db.qdrant_client import qdrant_manager
        qdrant_manager.ensure_collection()
        print("  [OK] Qdrant collection ready")
    except Exception as e:
        print(f"  [WARN] Qdrant init failed: {e}")
        print("         Make sure Qdrant is running and QDRANT_URL is correct")

    # 2b. Initialize FalkorDB graph
    try:
        from app.db.falkordb_client import falkordb_client
        fstats = falkordb_client.get_graph_stats()
        print(f"  [OK] FalkorDB graph ready -- Nodes/Edges: {fstats['users']} users, {fstats['posts']} posts, {fstats['edges']} edges")
    except Exception as e:
        print(f"  [WARN] FalkorDB init failed: {e}")
        print("         Make sure FalkorDB container is running on port 6379")

    # 3. Create default superuser if none exist
    try:
        from app.db.database import AsyncSessionLocal
        from app.db.schemas import User, UserRole
        from app.admin.auth import hash_password
        from sqlalchemy import select, func

        async with AsyncSessionLocal() as session:
            count = (await session.execute(select(func.count(User.id)))).scalar()
            if count == 0:
                admin = User(
                    username="admin",
                    email="admin@osint.local",
                    hashed_password=hash_password("admin123"),
                    role=UserRole.SUPERUSER,
                )
                session.add(admin)
                await session.commit()
                print("  [OK] Default superuser created (admin / admin123)")
            else:
                print(f"  [OK] Found {count} existing users")
    except Exception as e:
        print(f"  [WARN] User setup failed: {e}")

    # 4. Check LLM connectivity
    try:
        import httpx
        async with httpx.AsyncClient(timeout=5) as client:
            resp = await client.get(f"{config.LLM_BASE_URL}/models")
            if resp.status_code == 200:
                models = resp.json().get("data", [])
                model_names = [m.get("id", "?") for m in models]
                print(f"  [OK] LLM Server connected -- Models: {', '.join(model_names)}")
            else:
                print(f"  [WARN] LLM Server responded with {resp.status_code}")
    except Exception:
        print(f"  [WARN] LLM Server unreachable at {config.LLM_BASE_URL}")
        print("         Start LM Studio and load Qwen 3.5 to enable classification & chat")

    # 5. Start background scheduler
    try:
        from app.scheduler import start_scheduler
        start_scheduler(interval_minutes=config.CRAWL_INTERVAL_MIN, run_immediately=True)
        print(f"  [OK] Background scheduler started (crawling every {config.CRAWL_INTERVAL_MIN} min)")
    except Exception as e:
        print(f"  [WARN] Scheduler failed to start: {e}")

    # 6. Start continuous streaming daemon
    try:
        from app.services.streaming_daemon import streaming_daemon
        await streaming_daemon.start(poll_interval_seconds=config.STREAMING_POLL_SEC)
        print(f"  [OK] Continuous streaming daemon active (polling priority feeds every {config.STREAMING_POLL_SEC}s)")
    except Exception as e:
        print(f"  [WARN] Streaming daemon failed to start: {e}")

    print("=" * 60)
    print(f"  [*] Admin Panel: http://localhost:{config.APP_PORT}")
    print(f"  [*] API Docs:    http://localhost:{config.APP_PORT}/docs")
    print("=" * 60)

    yield  # App runs here

    # Shutdown
    try:
        from app.services.streaming_daemon import streaming_daemon
        await streaming_daemon.stop()
    except Exception:
        pass

    try:
        from app.scheduler import stop_scheduler
        stop_scheduler()
    except Exception:
        pass
    print("\n[+] OSINT / Social Sherlock Pipeline -- Shutting Down")


# ─── FastAPI App ──────────────────────────────────────────────────────────────

app = FastAPI(
    title="Social Sherlock Intelligence Pipeline",
    description="Multi-agent OSINT scraping, analysis, and predictive intelligence platform",
    version="1.0.0",
    lifespan=lifespan,
)

# ─── CORS ─────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Security Headers Middleware ──────────────────────────────────────────────

@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


# ─── Register API Routers ────────────────────────────────────────────────────

from app.admin.routes import router as admin_router
from app.chatbot.routes import router as chat_router
from app.services.investigate import router as investigate_router
from app.services.trends_routes import router as trends_router
from app.services.analytics_routes import router as analytics_router
from app.services.fleet_proxy import router as fleet_router, media_router
from app.services.config_routes import router as config_router

app.include_router(admin_router)
app.include_router(chat_router)
app.include_router(investigate_router)
app.include_router(trends_router)
app.include_router(analytics_router)
app.include_router(fleet_router)
app.include_router(media_router)
app.include_router(config_router)


# ─── Fleet WebSocket Proxy Relays ────────────────────────────────────────────

from app.services.fleet_proxy import proxy_fleet_websocket, proxy_auto_sync_websocket

@app.websocket("/ws/fleet/{job_id}")
async def ws_fleet_job(websocket: WebSocket, job_id: str):
    await proxy_fleet_websocket(websocket, job_id)

@app.websocket("/ws/fleet/auto-sync")
async def ws_fleet_sync(websocket: WebSocket):
    await proxy_auto_sync_websocket(websocket)


# ─── Health Check ─────────────────────────────────────────────────────────────

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    checks = {"status": "healthy", "services": {}}

    # Check PostgreSQL
    try:
        from app.db.database import AsyncSessionLocal
        from sqlalchemy import text
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
        checks["services"]["postgresql"] = "connected"
    except Exception as e:
        checks["services"]["postgresql"] = f"error: {str(e)}"
        checks["status"] = "degraded"

    # Check Qdrant
    try:
        from app.db.qdrant_client import qdrant_manager
        info = qdrant_manager.get_collection_info()
        checks["services"]["qdrant"] = info.get("status", "unknown")
    except Exception as e:
        checks["services"]["qdrant"] = f"error: {str(e)}"
        checks["status"] = "degraded"

    # Check FalkorDB
    try:
        from app.db.falkordb_client import falkordb_client
        fstats = falkordb_client.get_graph_stats()
        checks["services"]["falkordb"] = f"connected ({fstats['users']} users, {fstats['posts']} posts, {fstats['edges']} edges)"
    except Exception as e:
        checks["services"]["falkordb"] = f"error: {str(e)}"
        checks["status"] = "degraded"

    # Check LLM
    try:
        import httpx
        async with httpx.AsyncClient(timeout=3) as client:
            resp = await client.get(f"{config.LLM_BASE_URL}/models")
            checks["services"]["llm"] = "connected" if resp.status_code == 200 else "unreachable"
    except Exception:
        checks["services"]["llm"] = "unreachable"
        checks["status"] = "degraded"

    return checks


# ─── Serve React Frontend (Static Build) ─────────────────────────────────────

frontend_build = os.path.join(os.path.dirname(__file__), "frontend", "dist")
if os.path.exists(frontend_build):
    app.mount("/", StaticFiles(directory=frontend_build, html=True), name="frontend")


# ─── Run with Uvicorn ────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=config.APP_HOST,
        port=config.APP_PORT,
        reload=True,
        log_level="info",
    )
