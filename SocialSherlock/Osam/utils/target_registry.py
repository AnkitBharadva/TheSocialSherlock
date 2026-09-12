import os
import re
import json
import time
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Any, Union
from pydantic import BaseModel, Field

from utils.storage import sanitize_path_segment, _atomic_write_text

MANIFEST_PATH = os.path.join("data", "targets_manifest.json")
DEFAULT_INTERVAL_SEC = 4 * 3600  # 4 hours


def parse_time_interval(val: Union[str, int, float]) -> int:
    """Parse human-readable interval like '30m', '2h', '12h', '1d', '3600' into integer seconds.
    
    Supports:
      - '30s', '45sec' -> seconds
      - '15m', '30min', '30m' -> minutes
      - '1h', '2hr', '4hours' -> hours
      - '1d', '2days' -> days
      - Raw integer / float seconds
    """
    if val is None:
        return DEFAULT_INTERVAL_SEC
        
    if isinstance(val, (int, float)):
        return max(60, int(val))
        
    raw = str(val).strip().lower()
    if not raw:
        return DEFAULT_INTERVAL_SEC
        
    # Check if purely numeric
    if raw.isdigit():
        return max(60, int(raw))
        
    m = re.match(r'^([\d.]+)\s*([a-z]+)$', raw)
    if not m:
        try:
            return max(60, int(float(raw)))
        except ValueError:
            return DEFAULT_INTERVAL_SEC
            
    num = float(m.group(1))
    unit = m.group(2)
    
    if unit in ("s", "sec", "secs", "second", "seconds"):
        return max(60, int(num))
    elif unit in ("m", "min", "mins", "minute", "minutes"):
        return max(60, int(num * 60))
    elif unit in ("h", "hr", "hrs", "hour", "hours"):
        return max(60, int(num * 3600))
    elif unit in ("d", "day", "days"):
        return max(60, int(num * 86400))
    elif unit in ("w", "week", "weeks"):
        return max(60, int(num * 604800))
    else:
        return DEFAULT_INTERVAL_SEC


def format_seconds_human(seconds: int) -> str:
    """Format seconds into human-readable compact string like '30m', '2h', '1d'."""
    if seconds < 60:
        return f"{seconds}s"
    elif seconds < 3600:
        mins = seconds // 60
        return f"{mins}m"
    elif seconds < 86400:
        hours = seconds / 3600
        return f"{int(hours) if hours.is_integer() else round(hours, 1)}h"
    else:
        days = seconds / 86400
        return f"{int(days) if days.is_integer() else round(days, 1)}d"


class TargetManifestEntry(BaseModel):
    """Catalog entry representing a monitored profile or hashtag target."""
    platform: str
    target_name: str
    is_hashtag: bool = False
    enabled: bool = True
    last_scraped_at: Optional[str] = None
    next_run_at: Optional[str] = None
    rescrape_interval_sec: int = DEFAULT_INTERVAL_SEC
    active_window_days: int = 7
    total_posts: int = 0
    total_comments: int = 0
    status: str = "idle"  # idle | scraping | cooldown | error
    last_error: Optional[str] = None

    @property
    def target_key(self) -> str:
        """Unique identifier key for platform and target combination."""
        tag_prefix = "tag_" if self.is_hashtag else "user_"
        return f"{self.platform}:{tag_prefix}{self.target_name.lower()}"

    def to_dict(self) -> dict:
        d = self.model_dump()
        d["target_key"] = self.target_key
        d["interval_human"] = format_seconds_human(self.rescrape_interval_sec)
        
        # Calculate time remaining until next run
        if self.next_run_at:
            try:
                next_dt = datetime.fromisoformat(self.next_run_at.replace("Z", "+00:00"))
                now_dt = datetime.now(timezone.utc)
                diff = (next_dt - now_dt).total_seconds()
                d["seconds_until_next_run"] = max(0, int(diff))
                d["is_due"] = diff <= 0
            except Exception:
                d["seconds_until_next_run"] = 0
                d["is_due"] = True
        else:
            d["seconds_until_next_run"] = 0
            d["is_due"] = True
            
        return d


def count_posts_in_dir(target_dir: str) -> int:
    """Helper to count saved posts in target directory."""
    if not os.path.exists(target_dir):
        return 0
    posts_json = os.path.join(target_dir, "posts.json")
    if os.path.exists(posts_json) and os.path.getsize(posts_json) > 0:
        try:
            with open(posts_json, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return len(data)
        except Exception:
            pass
            
    # Count isolated post subdirectories containing post_details.json
    count = 0
    for item in os.listdir(target_dir):
        sub = os.path.join(target_dir, item)
        if os.path.isdir(sub) and item not in ("media", "comment_media", "network"):
            if os.path.exists(os.path.join(sub, "post_details.json")):
                count += 1
    return count


def get_latest_post_timestamp(target_dir: str) -> Optional[str]:
    """Retrieve newest post timestamp or folder modification time."""
    latest_dt = None
    profile_json = os.path.join(target_dir, "profile.json")
    if os.path.exists(profile_json):
        try:
            mtime = os.path.getmtime(profile_json)
            latest_dt = datetime.fromtimestamp(mtime, tz=timezone.utc)
        except Exception:
            pass
            
    # Check post_details.json files
    if os.path.isdir(target_dir):
        for item in os.listdir(target_dir):
            sub = os.path.join(target_dir, item)
            details_path = os.path.join(sub, "post_details.json")
            if os.path.exists(details_path):
                try:
                    mtime = os.path.getmtime(details_path)
                    dt = datetime.fromtimestamp(mtime, tz=timezone.utc)
                    if not latest_dt or dt > latest_dt:
                        latest_dt = dt
                except Exception:
                    pass
                    
    return latest_dt.isoformat().replace("+00:00", "Z") if latest_dt else None


def scan_data_directory(base_output_dir: str = "data", default_interval_sec: int = DEFAULT_INTERVAL_SEC) -> Dict[str, TargetManifestEntry]:
    """Discover all previously scraped targets across all platforms in data/."""
    discovered: Dict[str, TargetManifestEntry] = {}
    
    if not os.path.exists(base_output_dir):
        return discovered
        
    supported_platforms = {"instagram", "facebook", "x", "twitter", "reddit", "telegram"}
    
    for plat in os.listdir(base_output_dir):
        plat_lower = plat.lower()
        if plat_lower not in supported_platforms:
            continue
            
        plat_dir = os.path.join(base_output_dir, plat)
        if not os.path.isdir(plat_dir):
            continue
            
        # 1. Discover Profile Accounts
        for item in os.listdir(plat_dir):
            if item in ("tags", "__pycache__", ".git"):
                continue
            target_path = os.path.join(plat_dir, item)
            if os.path.isdir(target_path):
                posts_count = count_posts_in_dir(target_path)
                last_time = get_latest_post_timestamp(target_path)
                entry = TargetManifestEntry(
                    platform=plat_lower,
                    target_name=item,
                    is_hashtag=False,
                    last_scraped_at=last_time,
                    rescrape_interval_sec=default_interval_sec,
                    total_posts=posts_count
                )
                discovered[entry.target_key] = entry
                
        # 2. Discover Hashtags under tags/
        tags_dir = os.path.join(plat_dir, "tags")
        if os.path.isdir(tags_dir):
            for tag_item in os.listdir(tags_dir):
                tag_path = os.path.join(tags_dir, tag_item)
                if os.path.isdir(tag_path):
                    posts_count = count_posts_in_dir(tag_path)
                    last_time = get_latest_post_timestamp(tag_path)
                    entry = TargetManifestEntry(
                        platform=plat_lower,
                        target_name=tag_item,
                        is_hashtag=True,
                        last_scraped_at=last_time,
                        rescrape_interval_sec=default_interval_sec,
                        total_posts=posts_count
                    )
                    discovered[entry.target_key] = entry
                    
    return discovered


def load_target_manifest(
    manifest_path: str = MANIFEST_PATH,
    base_output_dir: str = "data",
    default_interval_sec: int = DEFAULT_INTERVAL_SEC
) -> Dict[str, TargetManifestEntry]:
    """Load targets manifest, automatically merging any newly discovered directories from data/."""
    existing_entries: Dict[str, TargetManifestEntry] = {}
    
    if os.path.exists(manifest_path):
        try:
            with open(manifest_path, "r", encoding="utf-8") as f:
                raw_data = json.load(f)
                if isinstance(raw_data, dict):
                    targets_dict = raw_data.get("targets", raw_data)
                    for key, val in targets_dict.items():
                        if isinstance(val, dict):
                            existing_entries[key] = TargetManifestEntry(**val)
        except Exception:
            pass
            
    # Auto-scan data/ for newly added targets and merge
    scanned = scan_data_directory(base_output_dir, default_interval_sec)
    for key, new_entry in scanned.items():
        if key not in existing_entries:
            existing_entries[key] = new_entry
        else:
            # Update post count and last scraped time if fresh
            existing = existing_entries[key]
            existing.total_posts = max(existing.total_posts, new_entry.total_posts)
            if not existing.last_scraped_at and new_entry.last_scraped_at:
                existing.last_scraped_at = new_entry.last_scraped_at
                
    # Update next_run_at for all entries
    for entry in existing_entries.values():
        if not entry.next_run_at and entry.last_scraped_at:
            try:
                last_dt = datetime.fromisoformat(entry.last_scraped_at.replace("Z", "+00:00"))
                next_dt = last_dt + timedelta(seconds=entry.rescrape_interval_sec)
                entry.next_run_at = next_dt.isoformat().replace("+00:00", "Z")
            except Exception:
                entry.next_run_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        elif not entry.next_run_at:
            entry.next_run_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            
    # Save merged manifest
    save_target_manifest(existing_entries, manifest_path)
    return existing_entries


def save_target_manifest(
    entries: Dict[str, TargetManifestEntry],
    manifest_path: str = MANIFEST_PATH,
    global_config: Optional[dict] = None
):
    """Atomically save the target manifest registry to disk."""
    parent = os.path.dirname(manifest_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
        
    data = {
        "updated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "total_targets": len(entries),
        "config": global_config or {
            "default_interval_sec": DEFAULT_INTERVAL_SEC,
            "active_window_days": 7
        },
        "targets": {k: v.model_dump() for k, v in entries.items()}
    }
    
    _atomic_write_text(manifest_path, json.dumps(data, indent=2, ensure_ascii=False))


def get_due_targets(
    manifest_path: str = MANIFEST_PATH,
    base_output_dir: str = "data",
    default_interval_sec: int = DEFAULT_INTERVAL_SEC,
    force_all: bool = False
) -> List[TargetManifestEntry]:
    """Retrieve all targets that are enabled and due for re-scraping."""
    manifest = load_target_manifest(manifest_path, base_output_dir, default_interval_sec)
    now_dt = datetime.now(timezone.utc)
    due_list = []
    
    for entry in manifest.values():
        if not entry.enabled:
            continue
            
        if force_all:
            due_list.append(entry)
            continue
            
        if not entry.next_run_at:
            due_list.append(entry)
            continue
            
        try:
            next_dt = datetime.fromisoformat(entry.next_run_at.replace("Z", "+00:00"))
            if now_dt >= next_dt:
                due_list.append(entry)
        except Exception:
            due_list.append(entry)
            
    return due_list


def record_target_scrape_outcome(
    platform: str,
    target_name: str,
    is_hashtag: bool,
    success: bool,
    new_posts_scraped: int = 0,
    new_comments_scraped: int = 0,
    error_message: Optional[str] = None,
    manifest_path: str = MANIFEST_PATH,
    base_output_dir: str = "data"
):
    """Update target manifest telemetry after a scrape pass."""
    manifest = load_target_manifest(manifest_path, base_output_dir)
    tag_prefix = "tag_" if is_hashtag else "user_"
    key = f"{platform.lower()}:{tag_prefix}{target_name.lower()}"
    
    entry = manifest.get(key)
    if not entry:
        entry = TargetManifestEntry(
            platform=platform.lower(),
            target_name=target_name,
            is_hashtag=is_hashtag
        )
        manifest[key] = entry
        
    now_dt = datetime.now(timezone.utc)
    if success:
        entry.last_scraped_at = now_dt.isoformat().replace("+00:00", "Z")
        next_dt = now_dt + timedelta(seconds=entry.rescrape_interval_sec)
        entry.next_run_at = next_dt.isoformat().replace("+00:00", "Z")
        entry.status = "idle"
        entry.last_error = None
        entry.total_posts += new_posts_scraped
        entry.total_comments += new_comments_scraped
    else:
        entry.status = "error"
        entry.last_error = error_message
        # On error or block, retry sooner (e.g. in 15-30 minutes)
        retry_delay = min(1800, max(300, entry.rescrape_interval_sec // 4))
        next_dt = now_dt + timedelta(seconds=retry_delay)
        entry.next_run_at = next_dt.isoformat().replace("+00:00", "Z")
        
    save_target_manifest(manifest, manifest_path)
