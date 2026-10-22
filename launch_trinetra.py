"""
Trinetra Multi-Service Supervisor Launcher (Root Workspace Entry Point).
Coordinates news_aggregator_agent (:8000), Osam ScrapeFleet (:8080), and Master Orchestrator (:8500).

Usage:
  conda activate tri
  python launch_trinetra.py
"""
import os
import sys
import runpy
from pathlib import Path

root_dir = Path(__file__).resolve().parent
target_script = root_dir / "SocialSherlock" / "launch_trinetra.py"

if not target_script.exists():
    raise FileNotFoundError(f"Target script not found: {target_script}")

# Switch to SocialSherlock directory and run target launcher
os.chdir(str(target_script.parent))
sys.path.insert(0, str(target_script.parent))
runpy.run_path(str(target_script), run_name="__main__")
