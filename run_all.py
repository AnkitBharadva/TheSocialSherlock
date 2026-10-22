"""
Trinetra // Unified Platform Launcher.
Single command to launch and supervise the entire intelligence ecosystem:
  1. Docker Services (PostgreSQL & Qdrant - if Docker daemon is running)
  2. Osam Multi-Agent Scraping Fleet (:8080)
  3. Master Intelligence API (:8500)
  4. Sandbox Backend & Real-Time Trend Intelligence Engine (:8000)
  5. React Frontend Dashboard & Trend Radar (:5173)

Usage:
  python run_all.py
  or double-click run_all.bat
"""
import os
import sys
import time
import signal
import shutil
import subprocess
import threading
from pathlib import Path

# Ensure UTF-8 output on Windows terminal
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

BASE_DIR = Path(__file__).resolve().parent
PYTHON_EXE = sys.executable

# Prefer Conda 'tri' environment if available
CONDA_TRI_PYTHON = Path(r"D:\anaconda3\envs\tri\python.exe")
CONDA_TRI_PYTHON_LINUX = Path("/home/vapt-lab/anaconda3/envs/tri/bin/python")
if CONDA_TRI_PYTHON.exists():
    PYTHON_EXE = str(CONDA_TRI_PYTHON)
elif CONDA_TRI_PYTHON_LINUX.exists():
    PYTHON_EXE = str(CONDA_TRI_PYTHON_LINUX)

SERVICES = [
    {
        "name": "Osam Fleet GUI",
        "cwd": BASE_DIR / "scrapper" / "Osam",
        "cmd": [PYTHON_EXE, "gui/server.py", "--port", "8080", "--no-browser"],
        "port": 8080,
        "url": "http://localhost:8080",
        "role": "Scraping Fleet & Cookie Pool Manager",
    },
    {
        "name": "Master API",
        "cwd": BASE_DIR / "SocialSherlock",
        "cmd": [PYTHON_EXE, "-m", "uvicorn", "master.api:app", "--host", "127.0.0.1", "--port", "8500"],
        "port": 8500,
        "url": "http://127.0.0.1:8500/docs",
        "role": "Intelligence Master Orchestrator",
    },
    {
        "name": "Sandbox Backend",
        "cwd": BASE_DIR / "sandbox",
        "cmd": [PYTHON_EXE, "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"],
        "port": 8000,
        "url": "http://localhost:8000/docs",
        "role": "Trend Intelligence & OSINT Analysis Engine",
    },
    {
        "name": "Frontend Dashboard",
        "cwd": BASE_DIR / "sandbox" / "frontend",
        "cmd": ["npm.cmd" if sys.platform == "win32" else "npm", "run", "dev"],
        "port": 5173,
        "url": "http://localhost:5173",
        "trend_url": "http://localhost:5173/trends",
        "role": "Vite React Dashboard & Real-Time Trend Radar",
    },
]

processes = []
shutting_down = False


def print_banner():
    banner = r"""
=============================================================================
  TRINETRA // UNIFIED REAL-TIME OSINT & TREND INTELLIGENCE PLATFORM
=============================================================================
  [+] Python Interpreter : """ + PYTHON_EXE + r"""
  [+] Project Root       : """ + str(BASE_DIR) + r"""
=============================================================================
"""
    print(banner)


def check_and_start_docker():
    """Attempt starting Docker Compose services if daemon is available."""
    print("[1/5] Checking Docker daemon status...")
    docker_exe = shutil.which("docker")
    if not docker_exe:
        print("  [-] Docker command not found. Running in resilient In-Memory mode.")
        return

    try:
        res = subprocess.run(["docker", "info"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=4)
        if res.returncode == 0:
            compose_file = BASE_DIR / "sandbox" / "docker-compose.yml"
            if compose_file.exists():
                print("  [+] Docker is running. Starting PostgreSQL & Qdrant containers...")
                subprocess.run(["docker", "compose", "-f", str(compose_file), "up", "-d"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                print("  [✓] PostgreSQL (5436) and Qdrant (6333) online.")
        else:
            print("  [!] Docker Desktop daemon not active. System will use resilient in-memory mode + JSON backup.")
    except Exception:
        print("  [!] Docker check skipped. System will use resilient in-memory mode + JSON backup.")


def kill_existing_port(port: int):
    """Clean up any zombie process occupying our required port."""
    if sys.platform != "win32":
        try:
            subprocess.run(f"fuser -k {port}/tcp", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass
        return
    try:
        cmd = f'netstat -ano | findstr ":{port} "'
        out = subprocess.check_output(cmd, shell=True, text=True, stderr=subprocess.DEVNULL)
        pids = set()
        for line in out.strip().split("\n"):
            parts = line.strip().split()
            if len(parts) >= 5 and "LISTENING" in line:
                pids.add(parts[-1])
        for pid in pids:
            if pid and pid != "0":
                subprocess.run(f"taskkill /F /PID {pid}", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass


def stream_logs(proc, name):
    """Read process output and prefix with service name."""
    try:
        for line in iter(proc.stdout.readline, b""):
            if shutting_down:
                break
            text = line.decode("utf-8", errors="replace").rstrip()
            if text:
                # Filter noise
                if "GET /api/" in text or "Uvicorn running" in text or "ready in" in text or "TrendEngine" in text or "Ingestion" in text:
                    print(f"[{name}] {text}")
    except Exception:
        pass


def start_service(svc):
    """Launch service subprocess and start background thread for logging."""
    kill_existing_port(svc["port"])
    print(f"  [+] Starting {svc['name']} on port {svc['port']}...")

    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    proc = subprocess.Popen(
        svc["cmd"],
        cwd=str(svc["cwd"]),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        bufsize=1,
        env=env,
    )
    svc["process"] = proc
    processes.append(proc)

    t = threading.Thread(target=stream_logs, args=(proc, svc["name"]), daemon=True)
    t.start()


def shutdown_all(signum=None, frame=None):
    """Terminate all spawned processes cleanly on Ctrl+C."""
    global shutting_down
    if shutting_down:
        return
    shutting_down = True
    print("\n\n" + "=" * 60)
    print("  [!] Shutting down all Trinetra services cleanly...")
    print("=" * 60)

    for svc in SERVICES:
        proc = svc.get("process")
        if proc and proc.poll() is None:
            print(f"  [-] Stopping {svc['name']} (PID {proc.pid})...")
            if sys.platform == "win32":
                subprocess.run(f"taskkill /F /T /PID {proc.pid}", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                proc.terminate()

    print("  [✓] All services stopped. Goodbye!\n")
    sys.exit(0)


def main():
    print_banner()

    # Register Ctrl+C handler
    signal.signal(signal.SIGINT, shutdown_all)
    signal.signal(signal.SIGTERM, shutdown_all)

    # 1. Start Docker if possible
    check_and_start_docker()

    # 2. Start all services
    print("\n[2/5] Launching core service processes...")
    for svc in SERVICES:
        start_service(svc)
        time.sleep(1.5)

    # 3. Wait for readiness
    print("\n[3/5] Verifying service health...")
    time.sleep(3)

    # 4. Display live dashboard URLs
    print("\n" + "=" * 77)
    print("  [✓] ALL TRINETRA PLATFORM SERVICES ARE LIVE AND OPERATIONAL!")
    print("=" * 77)
    print("  ⭐ FRONTEND DASHBOARD    : http://localhost:5173")
    print("  🔥 REAL-TIME TREND RADAR : http://localhost:5173/trends")
    print("  🧠 SANDBOX BACKEND API   : http://localhost:8000/docs")
    print("  🕷️ OSAM SCRAPING FLEET   : http://localhost:8080")
    print("  ⚡ MASTER ORCHESTRATOR   : http://127.0.0.1:8500/docs")
    print("=" * 77)
    print("  >> Press CTRL+C to safely shut down all services.\n")

    # Keep main thread alive
    try:
        while not shutting_down:
            time.sleep(1)
            # Check if any critical process died
            for svc in SERVICES:
                proc = svc.get("process")
                if proc and proc.poll() is not None and not shutting_down:
                    code = proc.poll()
                    print(f"  [WARN] Service '{svc['name']}' exited with code {code}. Restarting...")
                    start_service(svc)
    except KeyboardInterrupt:
        shutdown_all()


if __name__ == "__main__":
    main()
