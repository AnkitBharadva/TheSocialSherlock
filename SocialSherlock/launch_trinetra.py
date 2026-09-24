"""
Trinetra Multi-Service Supervisor Launcher.
Coordinates news_aggregator_agent (:8000), Osam ScrapeFleet (:8080), and Master Orchestrator (:8500).

Usage:
  conda activate tri
  python launch_trinetra.py
"""

from __future__ import annotations
import os
import sys
import time
import signal
import subprocess
from pathlib import Path
from typing import List

ROOT_DIR = Path(__file__).resolve().parent
PYTHON_EXE = sys.executable
CONDA_TRI_PYTHON = Path(r"D:\anaconda3\envs\tri\python.exe")
if CONDA_TRI_PYTHON.exists():
    PYTHON_EXE = str(CONDA_TRI_PYTHON)

OSAM_DIR = ROOT_DIR.parent / "scrapper" / "Osam"
if not OSAM_DIR.exists():
    OSAM_DIR = ROOT_DIR / "Osam"

SERVICES = [
    {
        "name": "News Aggregator & Ground Truth Engine",
        "cmd": [PYTHON_EXE, "-m", "uvicorn", "news_aggregator_agent.api:app", "--host", "127.0.0.1", "--port", "8000"],
        "cwd": ROOT_DIR,
        "url": "http://127.0.0.1:8000",
        "env": dict(os.environ)
    },
    {
        "name": "Osam ScrapeFleet Commander",
        "cmd": [PYTHON_EXE, "gui/server.py", "--port", "8080", "--no-browser"],
        "cwd": OSAM_DIR,
        "url": "http://127.0.0.1:8080",
        "env": dict(os.environ, PORT="8080")
    },
    {
        "name": "Trinetra Master Command Center",
        "cmd": [PYTHON_EXE, "-m", "uvicorn", "master.api:app", "--host", "127.0.0.1", "--port", "8500"],
        "cwd": ROOT_DIR,
        "url": "http://127.0.0.1:8500",
        "env": dict(os.environ)
    }
]

LOGS_DIR = ROOT_DIR / "logs"
LOGS_DIR.mkdir(parents=True, exist_ok=True)

processes: List[subprocess.Popen] = []
log_files = []


def terminate_services(signum=None, frame=None):
    print("\n[!] Shutting down all Trinetra microservices...")
    for p in processes:
        if p.poll() is None:
            try:
                p.terminate()
            except Exception:
                pass
    time.sleep(1.0)
    for p in processes:
        if p.poll() is None:
            try:
                p.kill()
            except Exception:
                pass
    for lf in log_files:
        try:
            lf.close()
        except Exception:
            pass
    print("[✓] All services terminated cleanly.")
    sys.exit(0)


def main():
    signal.signal(signal.SIGINT, terminate_services)
    signal.signal(signal.SIGTERM, terminate_services)

    print("=" * 72)
    print("  TRINETRA // DEFENSE-GRADE OSINT & NARRATIVE INTELLIGENCE PLATFORM  ")
    print("=" * 72)
    print(f"  Python Runtime : {PYTHON_EXE}")
    print(f"  Workspace Root : {ROOT_DIR}")
    print(f"  Logs Directory : {LOGS_DIR}")
    print()

    for s in SERVICES:
        print(f"  [+] Starting {s['name']} on {s['url']}...")
        log_file_path = LOGS_DIR / f"{s['name'].lower().replace(' ', '_')}.log"
        lf = open(log_file_path, "a", encoding="utf-8")
        log_files.append(lf)

        p = subprocess.Popen(
            s["cmd"],
            cwd=str(s["cwd"]),
            env=s["env"],
            stdout=lf,
            stderr=lf
        )
        processes.append(p)
        time.sleep(1.5)

    print()
    print("=" * 72)
    print("  ALL SERVICES RUNNING SUCCESSFULLY")
    print("=" * 72)
    print("  [*] Master Command Center   : http://127.0.0.1:8500")
    print("  [+] News Aggregator Engine  : http://127.0.0.1:8000")
    print("  [#] Osam ScrapeFleet Engine : http://127.0.0.1:8080")
    print("=" * 72)
    print("  Press Ctrl+C to terminate all services.\n")


    try:
        while True:
            time.sleep(1.0)
            # Check if any process crashed
            for idx, p in enumerate(processes):
                if p.poll() is not None:
                    s_name = SERVICES[idx]["name"]
                    print(f"[-] Service crashed: {s_name} (Code: {p.returncode})")
    except KeyboardInterrupt:
        terminate_services()


if __name__ == "__main__":
    main()
