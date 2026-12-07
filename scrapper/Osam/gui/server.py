"""
Social Scraper GUI — FastAPI Backend Server
Wraps the CLI scraper as a subprocess for zero-coupling with real-time WebSocket streaming.
"""
import asyncio
import json
import logging
import os
import re
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import uvicorn

# ──────────────────────────────────────────────────────
# Path Resolution
# ──────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent  # social_scraper/
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))
DATA_DIR = BASE_DIR / "data"
COOKIES_DIR = BASE_DIR / "cookies"
STATIC_DIR = Path(__file__).resolve().parent / "static"
PYTHON_EXE = sys.executable
MAIN_PY = str(BASE_DIR / "main.py")

# ──────────────────────────────────────────────────────
# FastAPI App
# ──────────────────────────────────────────────────────
app = FastAPI(title="Social Scraper Dashboard")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8000", "http://127.0.0.1:8000",
        "http://localhost:8080", "http://127.0.0.1:8080",
        "http://localhost:3000", "http://127.0.0.1:3000",
        "http://localhost:5173", "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global event loop reference (set at startup)
_loop: Optional[asyncio.AbstractEventLoop] = None

@app.on_event("startup")
async def on_startup():
    global _loop
    _loop = asyncio.get_running_loop()


# ──────────────────────────────────────────────────────
# Request/Response Models
# ──────────────────────────────────────────────────────
class ScrapeRequest(BaseModel):
    platform: str
    target: Optional[str] = None
    targets: Optional[List[str]] = None
    is_hashtag: bool = False
    max_posts: int = Field(default=12, ge=1, le=100000)
    max_comments: int = Field(default=10, ge=0, le=10000)
    all_posts: bool = False
    all_comments: bool = False
    download_media: bool = True
    force: bool = False
    concurrency: int = Field(default=3, ge=1, le=10)
    cookies: Optional[str] = None
    proxy: Optional[str] = None
    pacing: Optional[str] = "balanced"
    scrape_stories: bool = False
    scrape_highlights: bool = False
    max_followers: int = Field(default=0, ge=0, le=100000)
    max_following: int = Field(default=0, ge=0, le=100000)


class AddProxiesRequest(BaseModel):
    raw_proxies: str


class AutoSyncConfigRequest(BaseModel):
    interval: Optional[str] = "4h"
    active_window_days: Optional[int] = 7
    pacing: Optional[str] = "balanced"
    concurrency: Optional[int] = 2


class TargetIntervalRequest(BaseModel):
    interval: str


class TargetToggleRequest(BaseModel):
    enabled: Optional[bool] = None


def _redact_command(cmd: list) -> str:
    """Mask credentials and sensitive parameters in CLI command for safe API disclosure."""
    redacted = []
    skip_mask = False
    for arg in cmd:
        if skip_mask:
            if "@" in arg:
                parsed = urlparse(arg)
                masked_netloc = f"{parsed.username}:***@{parsed.hostname}:{parsed.port}"
                redacted.append(f"{parsed.scheme}://{masked_netloc}")
            else:
                redacted.append(arg)
            skip_mask = False
        elif arg in ("-pr", "--proxy"):
            redacted.append(arg)
            skip_mask = True
        else:
            redacted.append(arg)
    return " ".join(redacted)


def _validate_ws_origin(websocket: WebSocket) -> bool:
    """Validate WebSocket handshake Origin header to prevent Cross-Site WebSocket Hijacking (CSWSH)."""
    origin = websocket.headers.get("origin")
    if not origin:
        return True  # Native/CLI WebSocket clients or same-origin without header
    try:
        parsed = urlparse(origin)
        origin_host = (parsed.hostname or "").lower()
        host_header = websocket.headers.get("host", "")
        server_host = host_header.split(":")[0].lower() if host_header else ""
        if origin_host in ("localhost", "127.0.0.1", "::1", server_host):
            return True
        return False
    except Exception:
        return False


# ──────────────────────────────────────────────────────
# ScrapeJob — Subprocess Manager
# ──────────────────────────────────────────────────────
class ScrapeJob:
    """Manages a single scraping subprocess lifecycle with real-time log streaming."""

    def __init__(
        self,
        job_id: str,
        command: list,
        platform: str = "instagram",
        targets: list = None,
        target_type: str = "profile",
        max_posts_target: int = 0,
        proxy: Optional[str] = None,
        pacing: str = "balanced",
        concurrency: int = 3
    ):
        self.job_id = job_id
        self.command = command
        self.platform = platform
        self.targets = targets or []
        self.target_type = target_type
        self.proxy = proxy
        self.pacing = pacing
        self.concurrency = concurrency
        self.process: Optional[subprocess.Popen] = None
        self.status = "pending"  # pending | running | completed | failed | cancelled
        self.started_at: Optional[str] = None
        self.ended_at: Optional[str] = None
        self.logs: list = []  # Backlog of log dicts
        self.max_posts_target = max_posts_target
        self.stats = {
            "posts_discovered": 0,
            "posts_scraped": 0,
            "posts_skipped": 0,
            "comments_scraped": 0,
            "media_downloaded": 0,
            "workers_active": 0,
            "workers_total": concurrency,
        }
        self.ws_clients: set = set()  # Connected WebSocket clients
        self._reader_thread: Optional[threading.Thread] = None

    def to_dict(self) -> dict:
        """Serialize job state into a JSON-serializable dictionary."""
        return {
            "job_id": self.job_id,
            "platform": self.platform,
            "targets": self.targets,
            "target_type": self.target_type,
            "status": self.status,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "max_posts_target": self.max_posts_target,
            "stats": dict(self.stats),
            "proxy": "configured" if self.proxy else None,
            "pacing": self.pacing,
            "concurrency": self.concurrency,
            "command": _redact_command(self.command),
            "log_count": len(self.logs)
        }

    def start(self):
        """Launch the subprocess and start the reader thread."""
        self.status = "running"
        self.started_at = datetime.now().isoformat()

        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"

        self.process = subprocess.Popen(
            self.command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            cwd=str(BASE_DIR),
            env=env,
            text=True,
            errors="replace",
            bufsize=1,  # Line-buffered
        )

        self._reader_thread = threading.Thread(target=self._read_output, daemon=True)
        self._reader_thread.start()

    def stop(self, graceful_timeout: float = 6.0):
        """Gracefully request subprocess termination via IPC stop flag, escalating to force kill only if needed."""
        if not self.process or self.status != "running":
            return

        self.status = "cancelling"
        control_dir = DATA_DIR / ".control"
        control_dir.mkdir(parents=True, exist_ok=True)
        stop_flag = control_dir / f"{self.job_id}.stop"
        try:
            stop_flag.touch(exist_ok=True)
        except Exception:
            pass

        self._schedule_broadcast({
            "type": "stopping",
            "status": "cancelling",
            "message": f"Stop requested for mission #{self.job_id}. Draining workers...",
            "stats": self.stats
        })

        def _escalate_monitor():
            start_time = time.time()
            while time.time() - start_time < graceful_timeout:
                if self.process.poll() is not None:
                    break
                time.sleep(0.3)

            # If process has not exited gracefully within timeout, escalate to kill
            if self.process.poll() is None:
                try:
                    if os.name == "nt":
                        subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.process.pid)], capture_output=True)
                    else:
                        import signal
                        os.killpg(os.getpgid(self.process.pid), signal.SIGKILL)
                except Exception:
                    try:
                        self.process.kill()
                    except Exception:
                        pass

            try:
                if stop_flag.exists():
                    stop_flag.unlink()
            except Exception:
                pass

            # Release any cookie leases registered to this job ID in SQLite
            try:
                from utils.cookie_pool import global_cookie_pool
                global_cookie_pool.release_by_job(self.job_id)
            except Exception:
                pass

            self.status = "cancelled"
            self.ended_at = datetime.now().isoformat()
            self._schedule_broadcast({
                "type": "complete",
                "status": "cancelled",
                "message": f"Mission #{self.job_id} stopped.",
                "stats": self.stats
            })

        threading.Thread(target=_escalate_monitor, daemon=True).start()

    def _read_output(self):
        """Reader thread: captures subprocess stdout line-by-line."""
        try:
            if self.process and self.process.stdout:
                for line in iter(self.process.stdout.readline, ''):
                    if not line:
                        break

                    line = line.rstrip('\r\n')
                    if not line:
                        continue

                    parsed = self._parse_log_line(line)
                    self._update_stats(parsed["message"])

                    payload = {
                        "type": "log",
                        "timestamp": parsed["timestamp"],
                        "level": parsed["level"],
                        "source": parsed["source"],
                        "message": parsed["message"],
                        "stats": dict(self.stats)
                    }

                    self.logs.append(payload)
                    # Keep backlog bounded to last 2000 lines
                    if len(self.logs) > 2000:
                        self.logs = self.logs[-1500:]

                    self._schedule_broadcast(payload)

        except Exception as e:
            print(f"[GUI] Reader thread error: {e}", file=sys.stderr)
        finally:
            # Wait for process to fully exit
            if self.process:
                self.process.wait()

            was_running = (self.status == "running")
            if was_running:
                self.status = "completed" if (self.process and self.process.returncode == 0) else "failed"
                self.ended_at = datetime.now().isoformat()
                self._schedule_broadcast({
                    "type": "complete",
                    "status": self.status,
                    "message": f"Scraping {self.status}.",
                    "stats": dict(self.stats)
                })

    def _parse_log_line(self, line: str) -> dict:
        """Parse the scraper's log format: [timestamp] [LEVEL] [source] message"""
        match = re.match(r'^\[(.+?)\]\s+\[(\w+)\]\s+\[(.+?)\]\s+(.*)$', line)
        if match:
            return {
                "timestamp": match.group(1),
                "level": match.group(2),
                "source": match.group(3),
                "message": match.group(4)
            }
        # Handle SCRAPING SUMMARY or plain output
        return {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "level": "INFO",
            "source": "stdout",
            "message": line.strip()
        }

    def _update_stats(self, msg: str):
        """Extract structured stats from log messages."""
        # Discovery complete
        if "Discovery complete. Found" in msg:
            m = re.search(r'Found (\d+) posts', msg)
            if m:
                self.stats["posts_discovered"] = int(m.group(1))

        # Incremental filtering result
        elif "new posts to scrape" in msg:
            m = re.search(r'(\d+) new posts to scrape', msg)
            if m:
                self.stats["posts_discovered"] = int(m.group(1))

        # Posts skipped (incremental)
        elif "Skipping post" in msg:
            self.stats["posts_skipped"] += 1

        # Worker pulling a post from queue (= starting to scrape it)
        elif "pulling post" in msg and "Worker-" in msg:
            self.stats["posts_scraped"] += 1

        # Worker started
        elif "Worker-" in msg and "started using cookie" in msg:
            self.stats["workers_active"] += 1
            self.stats["workers_total"] += 1

        # Worker finished
        elif "Worker-" in msg and "finished/exited" in msg:
            self.stats["workers_active"] = max(0, self.stats["workers_active"] - 1)

        # Spawning workers
        elif "Spawning" in msg and "Worker Agents" in msg:
            m = re.search(r'Spawning (\d+) Worker', msg)
            if m:
                self.stats["workers_total"] = int(m.group(1))

        # Media downloads
        elif "Downloaded profile photo" in msg:
            self.stats["media_downloaded"] += 1
        elif "Downloaded" in msg and "media" in msg.lower():
            m = re.search(r'Downloaded (\d+) media', msg)
            if m:
                self.stats["media_downloaded"] += int(m.group(1))

        # SCRAPING SUMMARY parsing
        elif "Total Posts Scraped:" in msg:
            m = re.search(r'Total Posts Scraped:\s*(\d+)', msg)
            if m:
                self.stats["posts_scraped"] = int(m.group(1))
        elif "Total Comments Scraped:" in msg:
            m = re.search(r'Total Comments Scraped:\s*(\d+)', msg)
            if m:
                self.stats["comments_scraped"] = int(m.group(1))
        elif "Total Media Files Downloaded:" in msg:
            m = re.search(r'Total Media Files Downloaded:\s*(\d+)', msg)
            if m:
                self.stats["media_downloaded"] = int(m.group(1))

    def _schedule_broadcast(self, payload: dict):
        """Thread-safe broadcast: schedule async broadcast on the main event loop."""
        if _loop and not _loop.is_closed():
            asyncio.run_coroutine_threadsafe(self._broadcast(payload), _loop)

    async def _broadcast(self, message: dict):
        """Send message to all connected WebSocket clients."""
        dead = set()
        for ws in list(self.ws_clients):
            try:
                await ws.send_json(message)
            except Exception:
                dead.add(ws)
        self.ws_clients -= dead


# ──────────────────────────────────────────────────────
# ──────────────────────────────────────────────────────
# Multi-Job Fleet Tracker
# ──────────────────────────────────────────────────────
active_jobs: Dict[str, ScrapeJob] = {}  # job_id -> ScrapeJob


# ══════════════════════════════════════════════════════
# API ENDPOINTS
# ══════════════════════════════════════════════════════

# ── Multi-Job Fleet Control ───────────────────────────

@app.post("/api/scrape")
async def start_scrape(req: ScrapeRequest):
    """Build CLI command from GUI config and launch independent concurrent subprocess."""
    ALLOWED_PLATFORMS = {"instagram", "facebook", "x", "twitter", "reddit", "telegram"}
    plat_lower = req.platform.lower()
    if plat_lower not in ALLOWED_PLATFORMS:
        raise HTTPException(status_code=400, detail=f"Unsupported platform: {req.platform}")

    # Rate limiting: Cap active concurrent running jobs
    running_jobs = [j for j in active_jobs.values() if j.status == "running"]
    if len(running_jobs) >= 20:
        raise HTTPException(status_code=429, detail="Maximum concurrent active scraping missions reached (20). Please wait for active missions to complete.")

    target_list = []
    raw_targets = req.targets if req.targets else (re.split(r'[\r\n,]+', req.target) if req.target else [])
    for t in raw_targets:
        clean_t = t.strip().lstrip("@#")
        if clean_t:
            if clean_t.startswith("-"):
                raise HTTPException(status_code=400, detail=f"Invalid target format: {clean_t}")
            target_list.append(clean_t)

    if not target_list:
        raise HTTPException(status_code=400, detail="No target profile or hashtag provided.")

    # Build the CLI command
    cmd = [PYTHON_EXE, "-u", MAIN_PY, plat_lower]

    if req.is_hashtag:
        cmd.append("--hashtag")

    if req.all_posts:
        cmd.append("--all-posts")
    else:
        cmd.extend(["-p", str(max(1, req.max_posts))])

    if req.all_comments:
        cmd.append("--all-comments")
    else:
        cmd.extend(["-cm", str(max(0, req.max_comments))])

    if req.download_media:
        cmd.append("-m")
    else:
        cmd.append("-nm")

    if req.force:
        cmd.append("-f")

    # Safe cookie file resolution strictly within COOKIES_DIR
    if req.cookies and req.cookies != "auto":
        c_name = Path(req.cookies).name
        c_path = (COOKIES_DIR / plat_lower / c_name).resolve()
        if c_path.exists() and c_path.is_relative_to(COOKIES_DIR.resolve()):
            cmd.extend(["-c", str(c_path)])
        else:
            # Check general cookies dir
            c_direct = (COOKIES_DIR / c_name).resolve()
            if c_direct.exists() and c_direct.is_relative_to(COOKIES_DIR.resolve()):
                cmd.extend(["-c", str(c_direct)])
            else:
                raise HTTPException(status_code=400, detail=f"Specified cookie file '{c_name}' not found in cookies directory for {plat_lower}.")

    # Proxy resolution with pool ID lookup & protocol validation
    if req.proxy:
        if req.proxy == "auto":
            cmd.extend(["-pr", "auto"])
        elif req.proxy.startswith("pool:"):
            p_id = req.proxy.split("pool:", 1)[1]
            from utils.proxies import global_proxy_pool
            real_url = global_proxy_pool.resolve_proxy_url(p_id)
            if real_url:
                cmd.extend(["-pr", real_url])
        else:
            from utils.proxies import global_proxy_pool
            real_url = global_proxy_pool.resolve_proxy_url(req.proxy)
            if real_url:
                cmd.extend(["-pr", real_url])
            elif req.proxy.startswith(("http://", "https://", "socks5://", "socks4://")):
                cmd.extend(["-pr", req.proxy])

    if req.pacing and req.pacing.lower() in ("stealth", "balanced", "turbo"):
        cmd.extend(["--pacing", req.pacing.lower()])

    if req.scrape_stories:
        cmd.append("-st")

    if req.scrape_highlights:
        cmd.append("-hl")

    if req.max_followers > 0:
        cmd.extend(["-flw", str(req.max_followers)])

    if req.max_following > 0:
        cmd.extend(["-flg", str(req.max_following)])

    job_id = str(uuid.uuid4())[:8]
    cmd.extend(["-w", str(min(10, max(1, req.concurrency)))])
    cmd.extend(["--job-id", job_id])
    cmd.append("--")
    cmd.extend(target_list)

    # Create and start independent concurrent job
    max_target = 999999 if req.all_posts else (req.max_posts * len(target_list))
    
    job = ScrapeJob(
        job_id=job_id,
        command=cmd,
        platform=plat_lower,
        targets=target_list,
        target_type="hashtag" if req.is_hashtag else "profile",
        max_posts_target=max_target,
        proxy=req.proxy,
        pacing=req.pacing or "balanced",
        concurrency=req.concurrency
    )
    
    # Prune historical completed jobs to keep server memory bounded
    if len(active_jobs) > 100:
        finished_keys = [k for k, v in active_jobs.items() if v.status != "running"]
        for old_k in finished_keys[:-50]:
            active_jobs.pop(old_k, None)

    active_jobs[job_id] = job
    job.start()

    return {
        "status": "started",
        "job_id": job_id,
        "platform": plat_lower,
        "targets": target_list,
        "command": _redact_command(cmd),
        "job": job.to_dict()
    }


@app.get("/api/health")
def get_health():
    """Health check endpoint for fleet proxy and monitoring."""
    return {"status": "ok", "service": "osam_fleet", "version": "2.0"}


@app.get("/api/jobs")
async def list_jobs():
    """List all active running scraping missions and recent history."""
    running = [j.to_dict() for j in active_jobs.values() if j.status == "running"]
    finished = [j.to_dict() for j in active_jobs.values() if j.status != "running"]
    return {
        "active_count": len(running),
        "total_count": len(active_jobs),
        "running_jobs": running,
        "finished_jobs": finished
    }


@app.get("/api/jobs/{job_id}")
async def get_job(job_id: str):
    """Get full state and telemetry of a specific job."""
    job = active_jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job.to_dict()


@app.get("/api/jobs/{job_id}/logs")
async def get_job_logs(job_id: str):
    """Get complete log history buffer for a specific job."""
    job = active_jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return {
        "job_id": job_id,
        "status": job.status,
        "platform": job.platform,
        "targets": job.targets,
        "logs": job.logs
    }


@app.post("/api/jobs/{job_id}/stop")
async def stop_single_job(job_id: str):
    """Gracefully cancel a specific scraping job by ID."""
    job = active_jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status == "running":
        job.stop()
        return {"status": "stopped", "job_id": job_id}
    return {"status": job.status, "job_id": job_id}


@app.post("/api/jobs/stop-all")
async def stop_all_jobs():
    """Cancel all currently running scraping jobs."""
    stopped = []
    for jid, job in list(active_jobs.items()):
        if job.status == "running":
            job.stop()
            stopped.append(jid)
    return {"status": "stopped_all", "stopped_jobs": stopped}


@app.get("/api/scrape/status")
async def scrape_status():
    """Get status of the latest job for backward compatibility."""
    if not active_jobs:
        return {"status": "idle", "stats": None}
    latest_job = list(active_jobs.values())[-1]
    return latest_job.to_dict()


@app.post("/api/scrape/stop")
async def stop_scrape():
    """Cancel the latest running scraping job for backward compatibility."""
    for job in reversed(list(active_jobs.values())):
        if job.status == "running":
            job.stop()
            return {"status": "stopped", "job_id": job.job_id}
    return {"status": "not_running"}


# ── Proxy Pool Management Endpoints ───────────────────

@app.get("/api/proxies")
async def get_proxies():
    """List all proxies in the pool with masked passwords and status."""
    from utils.proxies import global_proxy_pool
    return global_proxy_pool.list_proxies()


@app.post("/api/proxies")
async def add_proxies(req: AddProxiesRequest):
    """Add new proxies to the pool from a raw text block."""
    from utils.proxies import global_proxy_pool
    added = global_proxy_pool.add_raw_proxies(req.raw_proxies)
    return {"status": "success", "added_count": added, "total": len(global_proxy_pool.proxies)}


@app.delete("/api/proxies/{proxy_id}")
async def delete_proxy(proxy_id: str):
    """Delete a proxy from the pool by ID."""
    from utils.proxies import global_proxy_pool
    deleted = global_proxy_pool.delete_proxy(proxy_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Proxy not found")
    return {"status": "deleted", "proxy_id": proxy_id}


@app.post("/api/proxies/test-all")
async def test_all_proxies():
    """Run concurrent health checks and latency tests on all proxies."""
    from utils.proxies import global_proxy_pool
    tested = await global_proxy_pool.test_all()
    return {"status": "completed", "proxies": tested}


@app.post("/api/proxies/test/{proxy_id}")
async def test_single_proxy(proxy_id: str):
    """Test a single proxy in the pool."""
    from utils.proxies import global_proxy_pool
    target = next((p for p in global_proxy_pool.proxies if p["id"] == proxy_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Proxy not found")
    tested = await global_proxy_pool.test_single_proxy(target)
    global_proxy_pool._save()
    return tested


@app.get("/api/cookies/leases")
async def get_cookie_leases():
    """Return real-time snapshot of CookiePool lease locks and cooldown states."""
    from utils.cookie_pool import global_cookie_pool
    global_cookie_pool.discover_cookies()
    raw_status = global_cookie_pool.get_status()
    flattened = []
    for plat, items in raw_status.items():
        if plat == "leases":
            continue
        for item in items:
            flattened.append({**item, "platform": plat, "filename": item.get("path") or item.get("name")})
    res = dict(raw_status)
    res["leases"] = flattened
    return res


# ── WebSocket ─────────────────────────────────────────

@app.websocket("/ws/{job_id}")
async def websocket_endpoint(websocket: WebSocket, job_id: str):
    """Real-time log streaming via WebSocket for specific job."""
    if not _validate_ws_origin(websocket):
        await websocket.close(code=1008)
        return

    await websocket.accept()

    job = active_jobs.get(job_id)
    if not job:
        await websocket.send_json({"type": "error", "message": "Job not found"})
        await websocket.close(code=1000)
        return

    # Register client
    job.ws_clients.add(websocket)

    try:
        # Send backlog of existing logs
        for log in job.logs:
            await websocket.send_json(log)

        # If job already finished, send completion
        if job.status != "running":
            await websocket.send_json({
                "type": "complete",
                "status": job.status,
                "message": f"Scraping {job.status}.",
                "stats": dict(job.stats)
            })

        # Keep connection alive
        while True:
            await websocket.receive_text()
    except (WebSocketDisconnect, Exception):
        pass
    finally:
        job.ws_clients.discard(websocket)

# ── Vault FTS5 Search & OSINT Entity API ───────────────

@app.get("/api/vault/search")
async def vault_search(
    q: str = "",
    platform: Optional[str] = None,
    target: Optional[str] = None,
    entity_type: Optional[str] = None,
    limit: int = 50,
    offset: int = 0
):
    """Executes SQLite FTS5 multi-field search and/or entity filtering across all targets."""
    try:
        from utils.search_index import get_vault_index
        index = get_vault_index(str(DATA_DIR))
        return index.search(
            query=q,
            platform=platform,
            target=target,
            entity_type=entity_type,
            limit=limit,
            offset=offset
        )
    except Exception as e:
        logger.error(f"Search API error: {e}")
        return {"total": 0, "limit": limit, "offset": offset, "results": [], "error": str(e)}


@app.get("/api/vault/entities/summary")
async def vault_entities_summary(
    platform: Optional[str] = None,
    target: Optional[str] = None
):
    """Returns aggregated breakdown of extracted crypto, phone, email, and invite IOCs."""
    try:
        from utils.search_index import get_vault_index
        index = get_vault_index(str(DATA_DIR))
        return index.get_entity_summary(target=target, platform=platform)
    except Exception as e:
        logger.error(f"Entities summary API error: {e}")
        return []


@app.get("/api/checkpoints")
async def list_checkpoints():
    """Lists current scraping checkpoints and watermarks."""
    try:
        from utils.checkpoint import get_checkpoint_ledger
        ledger = get_checkpoint_ledger(str(DATA_DIR))
        conn = ledger._get_conn()
        cur = conn.cursor()
        cur.execute("SELECT * FROM scrape_checkpoints ORDER BY updated_at DESC")
        return [dict(row) for row in cur.fetchall()]
    except Exception as e:
        logger.error(f"Checkpoints API error: {e}")
        return []


# ── OSINT Network Graph Correlation API ───────────────

@app.get("/api/graph/network")
async def get_network_graph(
    platform: Optional[str] = None,
    target: Optional[str] = None,
    max_nodes: int = 250,
    include_entities: bool = True
):
    """Generates cross-target multi-edge relationship graph formatted for Vis.js canvas."""
    try:
        from utils.graph import get_graph_engine
        engine = get_graph_engine(str(DATA_DIR))
        return engine.build_graph(
            platform_filter=platform,
            target_filter=target,
            max_nodes=max_nodes,
            include_entities=include_entities
        )
    except Exception as e:
        logger.error(f"Network graph API error: {e}")
        return {"nodes": [], "edges": [], "metrics": {}, "bridges": [], "error": str(e)}


@app.get("/api/graph/stats")
async def get_graph_stats():
    """Returns summarized network correlation metrics across all monitored profiles."""
    try:
        from utils.graph import get_graph_engine
        engine = get_graph_engine(str(DATA_DIR))
        data = engine.build_graph(max_nodes=100, include_entities=True)
        return data.get("metrics", {})
    except Exception as e:
        logger.error(f"Graph stats API error: {e}")
        return {}


# ── Intelligence & Forensic Export Endpoints ──────────

@app.get("/api/export/pdf")
async def export_target_pdf(platform: str, target: str, format: str = "pdf"):
    """
    Generates and downloads publication-grade Executive Intelligence Dossier for a target.
    Supports format='pdf' (binary PDF) or format='html' (print-ready preview).
    """
    clean_platform = Path(platform.lower().strip()).name
    clean_target = Path(target.strip()).name
    target_dir = DATA_DIR / clean_platform / clean_target
    if not target_dir.exists():
        raise HTTPException(status_code=404, detail=f"Target '{clean_target}' not found on platform '{clean_platform}'")

    from utils.pdf_report import build_dossier_data, render_html_dossier, generate_target_pdf

    if format.lower() == "html":
        dossier_data = build_dossier_data(clean_platform, clean_target, data_dir=str(DATA_DIR))
        html_content = render_html_dossier(dossier_data)
        return HTMLResponse(content=html_content)

    try:
        pdf_bytes = await generate_target_pdf(clean_platform, clean_target, data_dir=str(DATA_DIR))
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{clean_platform}_{clean_target}_dossier.pdf"'
            }
        )
    except Exception as e:
        logger.error(f"PDF generation error for {clean_platform}/{clean_target}: {e}")
        # Fallback to HTML preview if Chromium fails
        dossier_data = build_dossier_data(clean_platform, clean_target, data_dir=str(DATA_DIR))
        html_content = render_html_dossier(dossier_data)
        return HTMLResponse(content=html_content)


@app.get("/api/export/graph/{export_format}")
async def export_graph(export_format: str, platform: Optional[str] = None):
    """
    Exports cross-target relationship graph in standard forensic formats:
    - maltego: Maltego Entity-Link CSV
    - gephi_nodes: Gephi Nodes CSV
    - gephi_edges: Gephi Edges CSV
    - gexf: Standard Gephi GEXF 1.2 XML
    """
    fmt = export_format.lower().strip()
    try:
        if fmt == "maltego":
            from utils.graph_exporters import export_maltego_csv
            csv_data = export_maltego_csv(data_dir=str(DATA_DIR), platform_filter=platform)
            return Response(
                content=csv_data,
                media_type="text/csv",
                headers={"Content-Disposition": 'attachment; filename="maltego_osint_graph.csv"'}
            )
        elif fmt == "gephi_nodes":
            from utils.graph_exporters import export_gephi_nodes_csv
            csv_data = export_gephi_nodes_csv(data_dir=str(DATA_DIR), platform_filter=platform)
            return Response(
                content=csv_data,
                media_type="text/csv",
                headers={"Content-Disposition": 'attachment; filename="gephi_nodes.csv"'}
            )
        elif fmt == "gephi_edges":
            from utils.graph_exporters import export_gephi_edges_csv
            csv_data = export_gephi_edges_csv(data_dir=str(DATA_DIR), platform_filter=platform)
            return Response(
                content=csv_data,
                media_type="text/csv",
                headers={"Content-Disposition": 'attachment; filename="gephi_edges.csv"'}
            )
        elif fmt in ("gexf", "gephi"):
            from utils.graph_exporters import export_gexf_xml
            xml_data = export_gexf_xml(data_dir=str(DATA_DIR), platform_filter=platform)
            return Response(
                content=xml_data,
                media_type="application/xml",
                headers={"Content-Disposition": 'attachment; filename="osint_network_graph.gexf"'}
            )
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported format '{fmt}'. Supported: maltego, gephi_nodes, gephi_edges, gexf")
    except Exception as e:
        logger.error(f"Graph export error for format '{fmt}': {e}")
        raise HTTPException(status_code=500, detail=f"Graph export failed: {str(e)}")


# ── Data Browser ──────────────────────────────────────

@app.get("/api/data/platforms")
async def list_platforms():
    """List platforms that have scraped data directories."""
    if not DATA_DIR.exists():
        return []
    return [
        d.name for d in sorted(DATA_DIR.iterdir())
        if d.is_dir() and not d.name.startswith((".", "_"))
    ]


def _count_target_posts(target_dir: Path) -> int:
    """Helper to count posts regardless of monolithic or isolated folder storage."""
    posts_json = target_dir / "posts.json"
    if posts_json.exists():
        try:
            with open(posts_json, "r", encoding="utf-8") as f:
                data = json.load(f)
                return len(data) if isinstance(data, list) else 0
        except Exception:
            pass
    NON_POST_DIRS = {"media", "comment_media", "network", "stories", "highlights", "profile_banner"}
    return sum(1 for p in target_dir.iterdir() if p.is_dir() and p.name.lower() not in NON_POST_DIRS)


def _read_posts_sync(target_dir: Path, limit: int = 1000) -> list:
    posts = []
    posts_json = target_dir / "posts.json"

    # 1. Monolithic posts.json (used by older legacy dumps)
    if posts_json.exists():
        try:
            with open(posts_json, "r", encoding="utf-8") as f:
                posts_data = json.load(f)
            if isinstance(posts_data, list):
                for p in posts_data[:limit]:
                    post_id = str(p.get("post_id", ""))
                    eng = p.get("engagement", {}) or {}
                    media_list = p.get("media", []) or []
                    posts.append({
                        "post_id": post_id,
                        "caption": (p.get("caption") or "")[:200],
                        "posted_at": p.get("posted_at", ""),
                        "post_type": p.get("post_type", ""),
                        "post_url": p.get("post_url", ""),
                        "like_count": eng.get("like_count", 0),
                        "comment_count": eng.get("comment_count", 0),
                        "share_count": eng.get("share_count", 0) or 0,
                        "media_count": len(media_list)
                    })
                return posts
        except Exception:
            pass

    # 2. Level 3 isolated directories
    NON_POST_DIRS = {"media", "comment_media", "network", "stories", "highlights", "profile_banner"}
    count = 0
    for d in sorted(target_dir.iterdir(), reverse=True):
        if d.is_dir() and d.name.lower() not in NON_POST_DIRS:
            details_file = d / "post_details.json"
            if details_file.exists():
                post_info = {"post_id": d.name}
                try:
                    with open(details_file, "r", encoding="utf-8") as f:
                        details = json.load(f)
                    post_info["caption"] = (details.get("caption") or "")[:200]
                    post_info["posted_at"] = details.get("posted_at", "")
                    post_info["post_type"] = details.get("post_type", "")
                    post_info["post_url"] = details.get("post_url", "")
                    eng = details.get("engagement", {}) or {}
                    post_info["like_count"] = eng.get("like_count", 0)
                    post_info["comment_count"] = eng.get("comment_count", 0)
                    post_info["share_count"] = eng.get("share_count", 0) or 0
                    media_list = details.get("media", []) or []
                    post_info["media_count"] = len(media_list)
                    posts.append(post_info)
                    count += 1
                    if count >= limit:
                        break
                except Exception:
                    pass

    return posts


@app.get("/api/data/{platform}")
async def list_targets(platform: str):
    """List all scraped targets (profiles + hashtags) for a platform."""
    plat_dir = (DATA_DIR / platform).resolve()
    if not plat_dir.is_relative_to(DATA_DIR.resolve()) or not plat_dir.exists():
        return []

    targets = []

    # Regular profile directories
    for d in sorted(plat_dir.iterdir()):
        if d.is_dir() and d.name != "tags":
            post_count = _count_target_posts(d)
            has_profile = (d / "profile.json").exists()
            targets.append({
                "name": d.name,
                "type": "profile",
                "post_count": post_count,
                "has_profile": has_profile
            })

    # Hashtag directories under tags/
    tags_dir = plat_dir / "tags"
    if tags_dir.exists():
        for d in sorted(tags_dir.iterdir()):
            if d.is_dir():
                post_count = _count_target_posts(d)
                targets.append({
                    "name": f"tags/{d.name}",
                    "display_name": f"#{d.name}",
                    "type": "hashtag",
                    "post_count": post_count,
                    "has_profile": (d / "profile.json").exists()
                })

    return targets


@app.get("/api/data/{platform}/{target:path}/profile")
async def get_profile(platform: str, target: str):
    """Get profile.json for a target with strict path containment."""
    try:
        target_dir = (DATA_DIR / platform / target).resolve()
        if not target_dir.is_relative_to(DATA_DIR.resolve()):
            raise HTTPException(status_code=403, detail="Access denied")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid target path")

    profile_file = target_dir / "profile.json"
    if not profile_file.exists():
        raise HTTPException(status_code=404, detail="Profile not found")
    with open(profile_file, "r", encoding="utf-8") as f:
        return json.load(f)


@app.get("/api/data/{platform}/{target:path}/posts")
async def list_posts(platform: str, target: str, limit: int = 1000):
    """List all post directories or posts.json array for a target with basic metadata."""
    try:
        target_dir = (DATA_DIR / platform / target).resolve()
        if not target_dir.is_relative_to(DATA_DIR.resolve()):
            raise HTTPException(status_code=403, detail="Access denied")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid target path")

    if not target_dir.exists():
        raise HTTPException(status_code=404, detail="Target not found")

    return await asyncio.to_thread(_read_posts_sync, target_dir, limit)


@app.get("/api/data/{platform}/{target:path}/post/{post_id}")
async def get_post_details(platform: str, target: str, post_id: str):
    """Get full post details + comments for a specific post."""
    try:
        target_dir = (DATA_DIR / platform / target).resolve()
        if not target_dir.is_relative_to(DATA_DIR.resolve()):
            raise HTTPException(status_code=403, detail="Access denied")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid target path")

    if not target_dir.exists():
        raise HTTPException(status_code=404, detail="Target not found")

    posts_json = target_dir / "posts.json"

    # 1. Monolithic posts.json (used by X and Facebook)
    if posts_json.exists():
        try:
            with open(posts_json, "r", encoding="utf-8") as f:
                posts_data = json.load(f)
            if isinstance(posts_data, list):
                for p in posts_data:
                    if str(p.get("post_id")) == str(post_id):
                        media_files = []
                        for m in p.get("media", []) or []:
                            local_path = m.get("local_path")
                            full_media_path = (target_dir / local_path).resolve() if local_path else None
                            if full_media_path and full_media_path.exists() and full_media_path.is_relative_to(DATA_DIR.resolve()):
                                rel = os.path.relpath(full_media_path, DATA_DIR).replace("\\", "/")
                                media_files.append(f"/api/media/{rel}")
                            elif m.get("media_url"):
                                media_files.append(m.get("media_url"))

                        return {
                            "post_id": post_id,
                            "post_details": p,
                            "comments": p.get("comments", []),
                            "media_files": media_files
                        }
        except Exception:
            pass

    # 2. Level 3 isolated directories (used by Instagram, Reddit, Telegram)
    post_dir = (target_dir / Path(post_id).name).resolve()
    if not post_dir.is_relative_to(target_dir):
        raise HTTPException(status_code=403, detail="Access denied")
    if not post_dir.exists():
        raise HTTPException(status_code=404, detail="Post not found")

    result = {"post_id": post_id, "comments": [], "media_files": []}

    details_file = post_dir / "post_details.json"
    if details_file.exists():
        try:
            with open(details_file, "r", encoding="utf-8") as f:
                result["post_details"] = json.load(f)
        except Exception:
            result["post_details"] = {}
    else:
        result["post_details"] = {}

    comments_file = post_dir / "comments.json"
    if comments_file.exists():
        try:
            with open(comments_file, "r", encoding="utf-8") as f:
                result["comments"] = json.load(f)
        except Exception:
            pass

    if not result.get("comments") and isinstance(result.get("post_details"), dict):
        if "comments" in result["post_details"]:
            result["comments"] = result["post_details"]["comments"]

    media_dir = post_dir / "media"
    if media_dir.exists():
        rel_target = os.path.relpath(target_dir, DATA_DIR).replace("\\", "/")
        result["media_files"] = [
            f"/api/media/{rel_target}/{post_id}/media/{mf.name}"
            for mf in sorted(media_dir.iterdir()) if mf.is_file()
        ]
    else:
        result["media_files"] = []

    docs_dir = post_dir / "documents"
    if docs_dir.exists():
        rel_target = os.path.relpath(target_dir, DATA_DIR).replace("\\", "/")
        result["document_files"] = [
            f"/api/media/{rel_target}/{post_id}/documents/{df.name}"
            for df in sorted(docs_dir.iterdir()) if df.is_file()
        ]
    else:
        result["document_files"] = []

    return result


@app.get("/api/data/{platform}/{target:path}/export")
async def export_target_dossier(platform: str, target: str):
    """Generate consolidated JSON dossier for target archive."""
    try:
        target_dir = (DATA_DIR / platform / target).resolve()
        if not target_dir.is_relative_to(DATA_DIR.resolve()):
            raise HTTPException(status_code=403, detail="Access denied")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid target path")

    if not target_dir.exists():
        raise HTTPException(status_code=404, detail="Target not found")

    def _build_export():
        dossier = {
            "platform": platform,
            "target": target,
            "exported_at": datetime.now().isoformat(),
            "profile": None,
            "posts": [],
            "stories": [],
            "network": {}
        }
        prof_file = target_dir / "profile.json"
        if prof_file.exists():
            try:
                with open(prof_file, "r", encoding="utf-8") as f:
                    dossier["profile"] = json.load(f)
            except Exception:
                pass

        posts_json = target_dir / "posts.json"
        if posts_json.exists():
            try:
                with open(posts_json, "r", encoding="utf-8") as f:
                    dossier["posts"] = json.load(f)
            except Exception:
                pass
        else:
            NON_POST_DIRS = {"media", "comment_media", "network", "stories", "highlights", "profile_banner"}
            for d in sorted(target_dir.iterdir(), reverse=True):
                if d.is_dir() and d.name.lower() not in NON_POST_DIRS:
                    det_file = d / "post_details.json"
                    comm_file = d / "comments.json"
                    p_data = {"post_id": d.name}
                    if det_file.exists():
                        try:
                            with open(det_file, "r", encoding="utf-8") as f:
                                p_data.update(json.load(f))
                        except Exception:
                            pass
                    if comm_file.exists():
                        try:
                            with open(comm_file, "r", encoding="utf-8") as f:
                                p_data["comments"] = json.load(f)
                        except Exception:
                            pass
                    dossier["posts"].append(p_data)

        stories_file = target_dir / "stories" / "stories.json"
        if stories_file.exists():
            try:
                with open(stories_file, "r", encoding="utf-8") as f:
                    dossier["stories"] = json.load(f)
            except Exception:
                pass

        return dossier

    data = await asyncio.to_thread(_build_export)
    from fastapi.responses import JSONResponse
    clean_fn = target.replace("/", "_")
    return JSONResponse(
        content=data,
        headers={"Content-Disposition": f'attachment; filename="{platform}_{clean_fn}_dossier.json"'}
    )


@app.get("/api/data/{platform}/{target:path}/stories")
async def get_stories_data(platform: str, target: str):
    """Retrieve active 24-hour stories for target."""
    try:
        target_dir = (DATA_DIR / platform / target).resolve()
        if not target_dir.is_relative_to(DATA_DIR.resolve()):
            raise HTTPException(status_code=403, detail="Access denied")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid target path")

    stories_file = target_dir / "stories" / "stories.json"
    if not stories_file.exists():
        return {"target": target, "count": 0, "stories": []}

    try:
        with open(stories_file, "r", encoding="utf-8") as f:
            stories_data = json.load(f)
        rel_target = os.path.relpath(target_dir, DATA_DIR).replace("\\", "/")
        for s in stories_data:
            if s.get("local_path"):
                s["media_url_local"] = f"/api/media/{rel_target}/{s['local_path']}"
        return {"target": target, "count": len(stories_data), "stories": stories_data}
    except Exception as e:
        return {"target": target, "count": 0, "stories": [], "error": str(e)}


@app.get("/api/data/{platform}/{target:path}/highlights")
async def get_highlights_data(platform: str, target: str):
    """Retrieve curated highlight albums for target."""
    try:
        target_dir = (DATA_DIR / platform / target).resolve()
        if not target_dir.is_relative_to(DATA_DIR.resolve()):
            raise HTTPException(status_code=403, detail="Access denied")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid target path")

    hl_file = target_dir / "highlights" / "highlights.json"
    if not hl_file.exists():
        return {"target": target, "count": 0, "highlights": []}

    try:
        with open(hl_file, "r", encoding="utf-8") as f:
            hl_data = json.load(f)
        rel_target = os.path.relpath(target_dir, DATA_DIR).replace("\\", "/")
        for album in hl_data:
            for s in album.get("stories", []) or []:
                if s.get("local_path"):
                    s["media_url_local"] = f"/api/media/{rel_target}/{s['local_path']}"
        return {"target": target, "count": len(hl_data), "highlights": hl_data}
    except Exception as e:
        return {"target": target, "count": 0, "highlights": [], "error": str(e)}


@app.get("/api/data/{platform}/{target:path}/network/{network_type}")
async def get_network_data(platform: str, target: str, network_type: str):
    """Retrieve followers or following network list for target."""
    try:
        target_dir = (DATA_DIR / platform / target).resolve()
        if not target_dir.is_relative_to(DATA_DIR.resolve()):
            raise HTTPException(status_code=403, detail="Access denied")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid target path")

    clean_type = "followers" if "follower" in network_type.lower() else "following"
    net_file = target_dir / "network" / f"{clean_type}.json"
    if not net_file.exists():
        return {"target": target, "network_type": clean_type, "count": 0, "users": []}

    try:
        with open(net_file, "r", encoding="utf-8") as f:
            net_data = json.load(f)
        return {"target": target, "network_type": clean_type, "count": len(net_data), "users": net_data}
    except Exception as e:
        return {"target": target, "network_type": clean_type, "count": 0, "users": [], "error": str(e)}


# ── Media Serving ─────────────────────────────────────
 
@app.get("/api/media/{path:path}")
async def serve_media(path: str):
    """Serve downloaded media files from the data directory with path traversal protection and security headers."""
    ALLOWED_MEDIA_EXTENSIONS = {
        ".jpg", ".jpeg", ".png", ".webp", ".gif",
        ".mp4", ".webm", ".m4v", ".mov", ".avif",
        ".mp3", ".ogg", ".wav"
    }

    try:
        media_file = (DATA_DIR / path).resolve()
        if not media_file.is_relative_to(DATA_DIR.resolve()):
            raise HTTPException(status_code=403, detail="Access denied")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid path")

    if not media_file.exists() or not media_file.is_file():
        raise HTTPException(status_code=404, detail="Media not found")

    # Reject non-media file types to prevent sensitive file extraction (e.g. proxies.json, manifest, code)
    if media_file.suffix.lower() not in ALLOWED_MEDIA_EXTENSIONS:
        raise HTTPException(status_code=403, detail="Access denied: Only approved media file types can be served")

    response = FileResponse(str(media_file))
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = "default-src 'none'"
    return response


# ── Cookie Management ─────────────────────────────────

@app.get("/api/cookies")
async def list_cookies():
    """List all cookie files grouped by platform with metadata."""
    if not COOKIES_DIR.exists():
        return {"cookies": []}

    result = {}
    flattened = []
    for platform_dir in sorted(COOKIES_DIR.iterdir()):
        if platform_dir.is_dir():
            files = []
            for f in sorted(platform_dir.iterdir()):
                if f.is_file() and f.suffix == ".txt":
                    stat = f.stat()
                    file_info = {
                        "name": f.name,
                        "filename": f.name,
                        "platform": platform_dir.name,
                        "size_bytes": stat.st_size,
                        "modified": datetime.fromtimestamp(stat.st_mtime).isoformat()
                    }
                    files.append(file_info)
                    flattened.append(file_info)
            if files:
                result[platform_dir.name] = files
    result["cookies"] = flattened
    return result


@app.post("/api/cookies/upload")
async def upload_cookie(platform: str = Form(...), file: UploadFile = File(...)):
    """Upload a new Netscape-format cookie .txt file with safe filename handling and size limits."""
    ALLOWED_PLATFORMS = {"instagram", "facebook", "x", "twitter", "reddit", "telegram"}
    plat_lower = platform.lower().strip()
    if plat_lower not in ALLOWED_PLATFORMS:
        raise HTTPException(status_code=400, detail=f"Unsupported platform: {platform}")

    safe_filename = Path(file.filename or "").name
    if not safe_filename or not safe_filename.endswith(".txt"):
        raise HTTPException(status_code=400, detail="Only .txt cookie files are accepted")

    from utils.storage import sanitize_path_segment
    base_name = safe_filename[:-4]
    clean_base = sanitize_path_segment(base_name)
    safe_filename = f"{clean_base}.txt"

    platform_dir = (COOKIES_DIR / plat_lower).resolve()
    if not platform_dir.is_relative_to(COOKIES_DIR.resolve()):
        raise HTTPException(status_code=403, detail="Invalid platform directory")

    file_path = (platform_dir / safe_filename).resolve()
    if not file_path.is_relative_to(COOKIES_DIR.resolve()):
        raise HTTPException(status_code=403, detail="Access denied")

    platform_dir.mkdir(parents=True, exist_ok=True)
    content = await file.read()
    
    # Enforce maximum 5MB size limit on cookie files to prevent memory exhaustion
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Cookie file exceeds maximum allowed size (5 MB)")

    with open(file_path, "wb") as f:
        f.write(content)

    return {
        "status": "success",
        "filename": safe_filename,
        "platform": plat_lower,
        "size_bytes": len(content)
    }


@app.delete("/api/cookies/{platform}/{filename}")
async def delete_cookie(platform: str, filename: str):
    """Delete a specific cookie file with path safety checks and parameter validation."""
    clean_platform = Path(platform.lower().strip()).name
    clean_filename = Path(filename.strip()).name
    if not clean_platform or not clean_filename:
        raise HTTPException(status_code=400, detail="Invalid platform or filename parameter")

    file_path = (COOKIES_DIR / clean_platform / clean_filename).resolve()

    if not file_path.is_relative_to(COOKIES_DIR.resolve()):
        raise HTTPException(status_code=403, detail="Access denied")

    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail=f"Cookie file '{clean_filename}' not found for {clean_platform}")
    file_path.unlink()
    return {"status": "deleted", "filename": clean_filename, "platform": clean_platform}


# ──────────────────────────────────────────────────────
# Autonomous Re-scraping Engine & Comment Delta Manager
# ──────────────────────────────────────────────────────
class AutoSyncManager:
    """Manages the autonomous background scheduler daemon for periodic re-scraping and comment delta synchronization."""

    def __init__(self):
        self.running: bool = False
        self.task: Optional[asyncio.Task] = None
        self.stop_event: asyncio.Event = asyncio.Event()
        self.ws_clients: set = set()
        self.logs: list = []
        self.current_target: Optional[str] = None
        self.last_cycle_summary: Optional[dict] = None
        self.config = {
            "default_interval": "4h",
            "active_window_days": 7,
            "pacing": "balanced",
            "concurrency": 2,
            "proxy": None
        }
        self.stats = {
            "cycles_completed": 0,
            "targets_scraped": 0,
            "posts_found": 0,
            "comments_found": 0
        }

    def to_dict(self) -> dict:
        from utils.target_registry import load_target_manifest, format_seconds_human
        manifest = load_target_manifest(base_output_dir=str(DATA_DIR))
        due_entries = [e for e in manifest.values() if e.enabled and e.to_dict().get("is_due")]
        
        next_due_in = None
        now_dt = datetime.now(timezone.utc)
        for e in manifest.values():
            if e.enabled and e.next_run_at:
                try:
                    n_dt = datetime.fromisoformat(e.next_run_at.replace("Z", "+00:00"))
                    diff = (n_dt - now_dt).total_seconds()
                    if next_due_in is None or diff < next_due_in:
                        next_due_in = max(0, int(diff))
                except Exception:
                    pass

        return {
            "running": self.running,
            "current_target": self.current_target,
            "total_monitored": len(manifest),
            "due_count": len(due_entries),
            "next_due_in_sec": next_due_in,
            "next_due_in_human": format_seconds_human(next_due_in) if next_due_in is not None else "Now",
            "config": self.config,
            "stats": self.stats,
            "last_cycle": self.last_cycle_summary
        }

    def broadcast_sync(self, payload: dict):
        self.logs.append(payload)
        if len(self.logs) > 2000:
            self.logs = self.logs[-1500:]
        if _loop and not _loop.is_closed():
            asyncio.run_coroutine_threadsafe(self._broadcast(payload), _loop)

    async def _broadcast(self, payload: dict):
        dead = set()
        for ws in list(self.ws_clients):
            try:
                await ws.send_json(payload)
            except Exception:
                dead.add(ws)
        self.ws_clients -= dead

    def start(self):
        if self.running:
            return
        self.running = True
        self.stop_event.clear()
        self.task = asyncio.create_task(self._run_loop())

    def stop(self):
        if not self.running:
            return
        self.running = False
        self.stop_event.set()
        if self.task and not self.task.done():
            self.task.cancel()
        self.broadcast_sync({
            "type": "log",
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "level": "INFO",
            "message": "Autonomous Auto-Sync Engine paused."
        })

    async def _run_loop(self):
        from utils.target_registry import parse_time_interval, format_seconds_human, load_target_manifest
        from main import run_auto_sync_pass
        import random

        self.broadcast_sync({
            "type": "log",
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "level": "INFO",
            "message": f"Autonomous Engine activated (Cadence: {self.config.get('default_interval', '4h')}, Active Window: {self.config.get('active_window_days', 7)}d)."
        })

        while self.running:
            try:
                sec_interval = parse_time_interval(self.config.get("default_interval", "4h"))
                window_days = int(self.config.get("active_window_days", 7))
                
                # Execute single pass in dedicated worker thread
                summary = await asyncio.to_thread(
                    run_auto_sync_pass,
                    output_dir=str(DATA_DIR),
                    default_interval_sec=sec_interval,
                    active_window_days=window_days,
                    proxy=self.config.get("proxy"),
                    pacing=self.config.get("pacing", "balanced"),
                    concurrency=int(self.config.get("concurrency", 2)),
                    force_all=False
                )

                self.last_cycle_summary = summary
                self.stats["cycles_completed"] += 1
                self.stats["targets_scraped"] += summary["targets_succeeded"]
                self.stats["posts_found"] += summary["new_posts_total"]
                self.stats["comments_found"] += summary["new_comments_total"]

                self.broadcast_sync({
                    "type": "cycle_complete",
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "level": "INFO",
                    "message": f"Cycle complete: {summary['targets_succeeded']}/{summary['targets_due']} targets scraped. +{summary['new_posts_total']} posts, +{summary['new_comments_total']} comments.",
                    "summary": summary,
                    "stats": self.stats
                })

                # 5.3 Sentinel Watchlist: Check for high-risk IOCs on newly scraped items
                if summary.get("new_posts_total", 0) > 0:
                    try:
                        import sqlite3
                        db_p = DATA_DIR / "vault_index.db"
                        if db_p.exists():
                            conn = sqlite3.connect(f"file:{db_p}?mode=ro", uri=True)
                            cur = conn.cursor()
                            cur.execute("""
                                SELECT platform, target, entity_type, entity_value, post_id
                                FROM vault_entities
                                ORDER BY id DESC LIMIT 5
                            """)
                            for r_plat, r_tgt, r_etype, r_eval, r_pid in cur.fetchall():
                                if "crypto" in r_etype or "phone" in r_etype:
                                    self.broadcast_sync({
                                        "type": "sentinel_alert",
                                        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                                        "level": "WARNING",
                                        "message": f"🚨 Sentinel Watchlist Alert: High-risk {r_etype.upper()} detected on @{r_tgt} ({r_plat.upper()})! Value: {r_eval}"
                                    })
                            conn.close()
                    except Exception as ex:
                        logger.debug(f"Sentinel alert trigger check error: {ex}")

                manifest = load_target_manifest(base_output_dir=str(DATA_DIR), default_interval_sec=sec_interval)
                now_dt = datetime.now(timezone.utc)
                min_wait = sec_interval
                for entry in manifest.values():
                    if entry.enabled and entry.next_run_at:
                        try:
                            n_dt = datetime.fromisoformat(entry.next_run_at.replace("Z", "+00:00"))
                            diff = (n_dt - now_dt).total_seconds()
                            if 0 < diff < min_wait:
                                min_wait = diff
                        except Exception:
                            pass

                min_wait = max(30, int(min_wait))
                applied_wait = max(20, int(min_wait * random.uniform(0.95, 1.05)))
                self.broadcast_sync({
                    "type": "log",
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "level": "INFO",
                    "message": f"Scheduler sleeping for ~{format_seconds_human(applied_wait)} until next target is due."
                })

                try:
                    await asyncio.wait_for(self.stop_event.wait(), timeout=applied_wait)
                    if self.stop_event.is_set():
                        break
                except asyncio.TimeoutError:
                    pass

            except asyncio.CancelledError:
                break
            except Exception as e:
                self.broadcast_sync({
                    "type": "log",
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "level": "ERROR",
                    "message": f"Error in auto-sync cycle: {e}"
                })
                try:
                    await asyncio.wait_for(self.stop_event.wait(), timeout=60)
                except asyncio.TimeoutError:
                    pass


auto_sync_mgr = AutoSyncManager()


# ── Auto-Sync REST Endpoints ─────────────────────────

@app.get("/api/auto-sync/status")
async def get_auto_sync_status():
    """Get status of the autonomous background re-scraper."""
    return auto_sync_mgr.to_dict()


@app.get("/api/auto-sync/targets")
async def get_auto_sync_targets():
    """Return all cataloged targets with their sync schedules, post counts, and due times."""
    from utils.target_registry import load_target_manifest
    manifest = load_target_manifest(base_output_dir=str(DATA_DIR))
    targets_list = [entry.to_dict() for entry in manifest.values()]
    targets_list.sort(key=lambda t: (not t.get("is_due", False), t.get("platform", ""), t.get("target_name", "")))
    return {
        "count": len(targets_list),
        "targets": targets_list
    }


@app.post("/api/auto-sync/targets/{target_key}/interval")
async def set_target_interval(target_key: str, req: TargetIntervalRequest):
    """Set custom re-scrape interval for a specific target (e.g. '30m', '2h', '1d')."""
    from utils.target_registry import load_target_manifest, save_target_manifest, parse_time_interval
    manifest = load_target_manifest(base_output_dir=str(DATA_DIR))
    entry = manifest.get(target_key)
    if not entry:
        raise HTTPException(status_code=404, detail=f"Target '{target_key}' not found in catalog")

    new_sec = parse_time_interval(req.interval)
    entry.rescrape_interval_sec = new_sec
    now_dt = datetime.now(timezone.utc)
    if entry.last_scraped_at:
        try:
            last_dt = datetime.fromisoformat(entry.last_scraped_at.replace("Z", "+00:00"))
            entry.next_run_at = (last_dt + timedelta(seconds=new_sec)).isoformat().replace("+00:00", "Z")
        except Exception:
            entry.next_run_at = now_dt.isoformat().replace("+00:00", "Z")
    else:
        entry.next_run_at = now_dt.isoformat().replace("+00:00", "Z")

    save_target_manifest(manifest)
    return {"status": "success", "target": entry.to_dict()}


@app.post("/api/auto-sync/targets/{target_key}/toggle")
async def toggle_target_enabled(target_key: str, req: TargetToggleRequest):
    """Enable or pause autonomous scanning for a specific target."""
    from utils.target_registry import load_target_manifest, save_target_manifest
    manifest = load_target_manifest(base_output_dir=str(DATA_DIR))
    entry = manifest.get(target_key)
    if not entry:
        raise HTTPException(status_code=404, detail=f"Target '{target_key}' not found in catalog")

    if req.enabled is not None:
        entry.enabled = req.enabled
    else:
        entry.enabled = not entry.enabled

    save_target_manifest(manifest)
    return {"status": "success", "target": entry.to_dict()}


@app.post("/api/auto-sync/targets/{target_key}/scan-now")
async def scan_target_now(target_key: str):
    """Trigger immediate on-demand synchronization for a specific target in background thread."""
    from utils.target_registry import load_target_manifest, record_target_scrape_outcome
    from main import process_single_target, InstagramScraper, FacebookScraper, XScraper, TelegramScraper, RedditScraper
    manifest = load_target_manifest(base_output_dir=str(DATA_DIR))
    entry = manifest.get(target_key)
    if not entry:
        raise HTTPException(status_code=404, detail=f"Target '{target_key}' not found in catalog")

    entry.status = "scraping"
    auto_sync_mgr.broadcast_sync({
        "type": "log",
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "level": "INFO",
        "message": f"Manual on-demand sync triggered for {entry.platform.upper()} {entry.target_name}."
    })

    def _do_single_scan():
        plat_lower = entry.platform.lower()
        if plat_lower == "instagram": scraper_cls = InstagramScraper
        elif plat_lower in ("x", "twitter"): scraper_cls = XScraper
        elif plat_lower == "telegram": scraper_cls = TelegramScraper
        elif plat_lower == "reddit": scraper_cls = RedditScraper
        else: scraper_cls = FacebookScraper

        stats = {"attempted": 0, "succeeded": 0, "posts_scraped": 0, "comments_scraped": 0, "media_downloaded": 0, "errors": []}
        lock = threading.Lock()
        logger = logging.getLogger("social_scraper.auto_sync")

        try:
            process_single_target(
                platform=plat_lower,
                raw_username=entry.target_name,
                scraper_cls=scraper_cls,
                cookies_override=None,
                max_posts=50,
                max_comments=10,
                download_media=True,
                output_dir=str(DATA_DIR),
                hashtag=entry.is_hashtag,
                force=False,
                logger=logger,
                global_stats=stats,
                stats_lock=lock,
                worker_tag=f"SyncNow-{entry.target_name[:10]}",
                concurrency=2,
                active_window_days=entry.active_window_days
            )
            success = stats["succeeded"] > 0 or len(stats["errors"]) == 0
            err_msg = stats["errors"][0][2] if stats["errors"] else None
            record_target_scrape_outcome(
                platform=entry.platform,
                target_name=entry.target_name,
                is_hashtag=entry.is_hashtag,
                success=success,
                new_posts_scraped=stats["posts_scraped"],
                new_comments_scraped=stats["comments_scraped"],
                error_message=err_msg,
                base_output_dir=str(DATA_DIR)
            )
            auto_sync_mgr.broadcast_sync({
                "type": "log",
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "level": "INFO",
                "message": f"On-demand sync completed for {entry.target_name}: +{stats['posts_scraped']} posts, +{stats['comments_scraped']} comments."
            })
        except Exception as ex:
            record_target_scrape_outcome(
                platform=entry.platform,
                target_name=entry.target_name,
                is_hashtag=entry.is_hashtag,
                success=False,
                error_message=str(ex),
                base_output_dir=str(DATA_DIR)
            )

    threading.Thread(target=_do_single_scan, daemon=True).start()
    return {"status": "scanning", "target_key": target_key}


@app.post("/api/auto-sync/config")
async def update_auto_sync_config(req: AutoSyncConfigRequest):
    """Update global auto-sync configuration."""
    from utils.target_registry import parse_time_interval, save_target_manifest, load_target_manifest
    if req.interval:
        auto_sync_mgr.config["default_interval"] = req.interval
    if req.active_window_days is not None:
        auto_sync_mgr.config["active_window_days"] = max(1, req.active_window_days)
    if req.pacing:
        auto_sync_mgr.config["pacing"] = req.pacing
    if req.concurrency:
        auto_sync_mgr.config["concurrency"] = min(10, max(1, req.concurrency))

    manifest = load_target_manifest(base_output_dir=str(DATA_DIR))
    save_target_manifest(
        manifest,
        global_config={
            "default_interval_sec": parse_time_interval(auto_sync_mgr.config["default_interval"]),
            "active_window_days": auto_sync_mgr.config["active_window_days"]
        }
    )
    return {"status": "success", "config": auto_sync_mgr.config}


@app.post("/api/auto-sync/start")
async def start_auto_sync(req: Optional[AutoSyncConfigRequest] = None):
    """Start the autonomous auto-sync engine loop."""
    if req:
        if req.interval:
            auto_sync_mgr.config["default_interval"] = req.interval
        if req.active_window_days is not None:
            auto_sync_mgr.config["active_window_days"] = max(1, req.active_window_days)
        if req.pacing:
            auto_sync_mgr.config["pacing"] = req.pacing
        if req.concurrency:
            auto_sync_mgr.config["concurrency"] = min(10, max(1, req.concurrency))

    auto_sync_mgr.start()
    return {"status": "started", "config": auto_sync_mgr.config}


@app.post("/api/auto-sync/stop")
async def stop_auto_sync():
    """Stop/pause the autonomous auto-sync engine loop."""
    auto_sync_mgr.stop()
    return {"status": "stopped"}


@app.websocket("/ws/auto-sync")
async def websocket_auto_sync(websocket: WebSocket):
    """WebSocket stream for real-time auto-sync engine telemetry and logs."""
    if not _validate_ws_origin(websocket):
        await websocket.close(code=1008)
        return

    await websocket.accept()
    auto_sync_mgr.ws_clients.add(websocket)
    try:
        for log in auto_sync_mgr.logs[-100:]:
            await websocket.send_json(log)
        while True:
            await websocket.receive_text()
    except (WebSocketDisconnect, Exception):
        pass
    finally:
        auto_sync_mgr.ws_clients.discard(websocket)


# ── Telemetry & Reliability Endpoints ─────────────────

@app.get("/api/telemetry/stats")
def get_telemetry_stats(platform: Optional[str] = None, hours: int = 24):
    """Query aggregate scraping reliability statistics."""
    safe_hours = max(1, min(int(hours or 24), 8760))
    from utils.telemetry import get_telemetry_db
    from config import TELEMETRY_DB_DIR
    db = get_telemetry_db(TELEMETRY_DB_DIR)
    return db.query_stats(platform=platform, hours=safe_hours)


@app.get("/api/telemetry/recent")
def get_recent_telemetry(platform: Optional[str] = None, limit: int = 50):
    """Query recent scrape telemetry attempts for inspection."""
    safe_limit = max(1, min(int(limit or 50), 500))
    from utils.telemetry import get_telemetry_db
    from config import TELEMETRY_DB_DIR
    db = get_telemetry_db(TELEMETRY_DB_DIR)
    return db.get_recent_attempts(limit=safe_limit, platform=platform)


@app.get("/api/telemetry/missing-fields")
def get_telemetry_missing_fields(platform: str, content_type: str = "post", hours: int = 168):
    """Analyze missing field frequencies for early schema drift warning."""
    safe_hours = max(1, min(int(hours or 168), 8760))
    from utils.telemetry import get_telemetry_db
    from config import TELEMETRY_DB_DIR
    db = get_telemetry_db(TELEMETRY_DB_DIR)
    return db.get_field_missing_rates(platform=platform, content_type=content_type, hours=safe_hours)


@app.get("/api/telemetry/sentry-rate")
def get_sentry_rate(hours: int = 1):
    """Query recent LLM sentry escalation rate."""
    safe_hours = max(1, min(int(hours or 1), 8760))
    from utils.telemetry import get_telemetry_db
    from config import TELEMETRY_DB_DIR
    db = get_telemetry_db(TELEMETRY_DB_DIR)
    return {"sentry_invocation_rate": db.get_sentry_invocation_rate(hours=safe_hours)}


# ── Static Files (must be last) ──────────────────────

if STATIC_DIR.exists():
    app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")


# ──────────────────────────────────────────────────────
# Entry Point
# ──────────────────────────────────────────────────────
if __name__ == "__main__":
    import webbrowser
    import argparse
    parser = argparse.ArgumentParser(description="Osam Social Scraper Dashboard")
    parser.add_argument("--host", "-H", type=str, default=os.environ.get("HOST", "127.0.0.1"), help="Host IP to bind to (default: 127.0.0.1)")
    parser.add_argument("--port", "-p", type=int, default=int(os.environ.get("PORT", 8000)), help="Port to run on")
    parser.add_argument("--no-browser", action="store_true", help="Don't open browser")
    args, _ = parser.parse_known_args()
    host = args.host
    port = args.port

    print(f"\n  Social Scraper Dashboard")
    print(f"  ========================")
    print(f"  Server:  http://{host}:{port}")
    print(f"  Data:    {DATA_DIR}")
    print(f"  Cookies: {COOKIES_DIR}")
    print()
    if not args.no_browser:
        webbrowser.open(f"http://localhost:{port}")
    uvicorn.run(app, host=host, port=port)

