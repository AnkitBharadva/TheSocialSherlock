"""
Cookie Synchronizer & Lease Router for Osam ScrapeFleet.
Automatically indexes all Netscape cookies from persona directories (e.g. Cookies/Aamanankit)
and organizes them into platform-specific directories expected by Osam (cookies/instagram, cookies/x, etc.).
"""
import os
import shutil
import logging
from pathlib import Path
from typing import Dict, List

logger = logging.getLogger("trinetra.cookie_sync")

# Root path discovery
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent
SOURCE_COOKIES_DIR = PROJECT_ROOT / "Cookies"
OSAM_COOKIES_DIR = PROJECT_ROOT / "scrapper" / "Osam" / "cookies"
SANDBOX_COOKIES_DIR = PROJECT_ROOT / "sandbox" / "cookies"

PLATFORM_PATTERNS = {
    "instagram": ["_ig.txt", "_instagram.txt", "instagram"],
    "x": ["_x.txt", "_twitter.txt", "twitter", "x.com"],
    "facebook": ["_fb.txt", "_facebook.txt", "facebook"],
    "reddit": ["_red.txt", "_reddit.txt", "reddit"],
    "telegram": ["_tg.txt", "_telegram.txt", "telegram"],
}


def detect_platform_from_file(file_path: Path) -> str:
    """Detects social platform from filename suffix or file content."""
    fname = file_path.name.lower()
    for plat, patterns in PLATFORM_PATTERNS.items():
        if any(p in fname for p in patterns):
            return plat

    # Content-based heuristic if filename is ambiguous
    try:
        content = file_path.read_text(encoding="utf-8", errors="ignore")[:2000].lower()
        if "instagram.com" in content:
            return "instagram"
        if "twitter.com" in content or "x.com" in content or "auth_token" in content:
            return "x"
        if "reddit.com" in content:
            return "reddit"
        if "facebook.com" in content or "c_user" in content:
            return "facebook"
        if "telegram.org" in content or "t.me" in content:
            return "telegram"
    except Exception:
        pass
    return "unknown"


def sync_cookies_to_osam(force: bool = False) -> Dict[str, int]:
    """
    Syncs all persona cookie files to Osam and Sandbox cookies directories.
    Returns count of synchronized cookies per platform.
    """
    synced_counts: Dict[str, int] = {
        "instagram": 0,
        "x": 0,
        "facebook": 0,
        "reddit": 0,
        "telegram": 0,
    }

    if not SOURCE_COOKIES_DIR.exists():
        logger.warning(f"Source cookies directory not found: {SOURCE_COOKIES_DIR}")
        return synced_counts

    target_dirs = [OSAM_COOKIES_DIR, SANDBOX_COOKIES_DIR]
    for td in target_dirs:
        for plat in synced_counts.keys():
            (td / plat).mkdir(parents=True, exist_ok=True)

    # Walk through all persona directories in Cookies/
    for persona_folder in SOURCE_COOKIES_DIR.iterdir():
        if not persona_folder.is_dir():
            continue
        persona_name = persona_folder.name

        for txt_file in persona_folder.glob("*.txt"):
            plat = detect_platform_from_file(txt_file)
            if plat not in synced_counts:
                continue

            target_filename = f"{persona_name.lower()}_{txt_file.name}"
            for td in target_dirs:
                dest = td / plat / target_filename
                try:
                    # Copy if modified or missing
                    if force or not dest.exists() or txt_file.stat().st_mtime > dest.stat().st_mtime:
                        shutil.copy2(txt_file, dest)
                except Exception as exc:
                    logger.debug(f"Failed to copy cookie {txt_file} to {dest}: {exc}")

            synced_counts[plat] += 1

    logger.info(f"Cookie sync completed: {synced_counts}")
    return synced_counts


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    counts = sync_cookies_to_osam(force=True)
    print("Synchronized cookies:", counts)
