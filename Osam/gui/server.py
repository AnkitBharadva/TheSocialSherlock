"""
Social Scraper GUI — FastAPI Backend Server
Wraps the CLI scraper as a subprocess for zero-coupling with real-time WebSocket streaming.
"""
import asyncio
import json
import os
import re
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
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
    allow_origins=["http://localhost:8000", "http://127.0.0.1:8000"],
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


class AddProxiesRequest(BaseModel):
    raw_proxies: str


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

    def stop(self):
        """Terminate the running subprocess tree cleanly across Windows and POSIX."""
        if self.process:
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
            self.status = "cancelled"
            self.ended_at = datetime.now().isoformat()
            self._schedule_broadcast({
                "type": "complete",
                "status": "cancelled",
                "message": "Scraping cancelled by user.",
                "stats": self.stats
            })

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

    cmd.extend(["-w", str(min(10, max(1, req.concurrency)))])
    cmd.append("--")
    cmd.extend(target_list)

    # Create and start independent concurrent job
    job_id = str(uuid.uuid4())[:8]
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
    return global_cookie_pool.get_status()


# ── WebSocket ─────────────────────────────────────────

@app.websocket("/ws/{job_id}")
async def websocket_endpoint(websocket: WebSocket, job_id: str):
    """Real-time log streaming via WebSocket for specific job."""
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
    except WebSocketDisconnect:
        pass
    finally:
        job.ws_clients.discard(websocket)


# ── Data Browser ──────────────────────────────────────

@app.get("/api/data/platforms")
async def list_platforms():
    """List platforms that have scraped data directories."""
    if not DATA_DIR.exists():
        return []
    return [
        d.name for d in sorted(DATA_DIR.iterdir())
        if d.is_dir() and d.name not in ("__pycache__",)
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
    return sum(1 for p in target_dir.iterdir() if p.is_dir() and p.name not in ("media", "comment_media"))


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
async def list_posts(platform: str, target: str, limit: int = 150):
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

    posts = []
    posts_json = target_dir / "posts.json"

    # 1. Monolithic posts.json (used by X and Facebook)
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

    # 2. Level 3 isolated directories (used by Instagram, Reddit, Telegram)
    count = 0
    for d in sorted(target_dir.iterdir(), reverse=True):
        if d.is_dir() and d.name not in ("media", "comment_media"):
            post_info = {"post_id": d.name}
            details_file = d / "post_details.json"
            if details_file.exists():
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
                except Exception:
                    pass
            posts.append(post_info)
            count += 1
            if count >= limit:
                break

    return posts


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


# ── Media Serving ─────────────────────────────────────
 
@app.get("/api/media/{path:path}")
async def serve_media(path: str):
    """Serve downloaded media files from the data directory with path traversal protection and security headers."""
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

    response = FileResponse(str(media_file))
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = "default-src 'none'"
    return response


# ── Cookie Management ─────────────────────────────────

@app.get("/api/cookies")
async def list_cookies():
    """List all cookie files grouped by platform with metadata."""
    if not COOKIES_DIR.exists():
        return {}

    result = {}
    for platform_dir in sorted(COOKIES_DIR.iterdir()):
        if platform_dir.is_dir():
            files = []
            for f in sorted(platform_dir.iterdir()):
                if f.is_file() and f.suffix == ".txt":
                    stat = f.stat()
                    files.append({
                        "name": f.name,
                        "size_bytes": stat.st_size,
                        "modified": datetime.fromtimestamp(stat.st_mtime).isoformat()
                    })
            if files:
                result[platform_dir.name] = files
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


# ── Static Files (must be last) ──────────────────────

if STATIC_DIR.exists():
    app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")


# ──────────────────────────────────────────────────────
# Entry Point
# ──────────────────────────────────────────────────────
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Social Scraper Dashboard")
    parser.add_argument("--port", type=int, default=8080, help="Port to listen on (default 8080)")
    parser.add_argument("--host", type=str, default="0.0.0.0", help="Host interface (default 0.0.0.0)")
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open browser")
    args, _ = parser.parse_known_args()

    print(f"\n  Social Scraper Dashboard")
    print(f"  ========================")
    print(f"  Server:  http://localhost:{args.port}")
    print(f"  Data:    {DATA_DIR}")
    print(f"  Cookies: {COOKIES_DIR}")
    print()
    if not args.no_browser:
        import webbrowser
        webbrowser.open(f"http://localhost:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port)
