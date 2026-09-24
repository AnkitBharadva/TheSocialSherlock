import os
import re
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Set, Any, Optional, Tuple

from utils.storage import safe_target_dir, sanitize_path_segment, _atomic_write_text
from utils.media import download_file_sync, get_file_extension

logger = logging.getLogger("social_scraper.comment_sync")


def get_active_posts_for_target(
    platform: str,
    target_name: str,
    is_hashtag: bool = False,
    base_output_dir: str = "data",
    active_window_days: int = 7
) -> List[Dict[str, str]]:
    """Retrieve active posts for a target published within active_window_days."""
    active_posts: List[Dict[str, str]] = []
    
    save_name = f"tags/{target_name}" if is_hashtag else target_name
    try:
        target_dir = safe_target_dir(base_output_dir, platform, save_name)
    except Exception:
        return active_posts
        
    if not os.path.exists(target_dir):
        return active_posts
        
    cutoff_dt = datetime.now(timezone.utc) - timedelta(days=max(1, active_window_days))
    
    # 1. Check isolated post directory structure
    for item in os.listdir(target_dir):
        post_dir = os.path.join(target_dir, item)
        if not os.path.isdir(post_dir) or item in ("media", "comment_media", "network"):
            continue
            
        details_file = os.path.join(post_dir, "post_details.json")
        if os.path.exists(details_file):
            try:
                with open(details_file, "r", encoding="utf-8") as f:
                    post_data = json.load(f)
                    posted_at = post_data.get("posted_at")
                    is_active = False
                    if posted_at:
                        try:
                            p_dt = datetime.fromisoformat(str(posted_at).replace("Z", "+00:00"))
                            if p_dt.tzinfo is None:
                                p_dt = p_dt.replace(tzinfo=timezone.utc)
                            if p_dt >= cutoff_dt:
                                is_active = True
                        except Exception:
                            mtime = os.path.getmtime(details_file)
                            if datetime.fromtimestamp(mtime, tz=timezone.utc) >= cutoff_dt:
                                is_active = True
                    else:
                        mtime = os.path.getmtime(details_file)
                        if datetime.fromtimestamp(mtime, tz=timezone.utc) >= cutoff_dt:
                            is_active = True
                            
                    if is_active:
                        post_id = str(post_data.get("post_id") or item)
                        post_url = post_data.get("post_url") or ""
                        shortcode = item
                        if platform.lower() == "instagram" and post_url:
                            m = re.search(r'/(?:p|reel)/([a-zA-Z0-9_-]+)', post_url)
                            if m:
                                shortcode = m.group(1)
                        active_posts.append({
                            "post_id": item,
                            "shortcode": shortcode,
                            "post_url": post_url
                        })
            except Exception:
                pass
                
    # 2. Check monolithic posts.json if no isolated post directories found
    if not active_posts:
        posts_json = os.path.join(target_dir, "posts.json")
        if os.path.exists(posts_json):
            try:
                with open(posts_json, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        for p in data:
                            p_id = str(p.get("post_id", ""))
                            posted_at = p.get("posted_at")
                            if p_id and posted_at:
                                try:
                                    p_dt = datetime.fromisoformat(str(posted_at).replace("Z", "+00:00"))
                                    if p_dt.tzinfo is None:
                                        p_dt = p_dt.replace(tzinfo=timezone.utc)
                                    if p_dt >= cutoff_dt:
                                        post_url = p.get("post_url") or ""
                                        shortcode = p_id
                                        if platform.lower() == "instagram" and post_url:
                                            m = re.search(r'/(?:p|reel)/([a-zA-Z0-9_-]+)', post_url)
                                            if m:
                                                shortcode = m.group(1)
                                        active_posts.append({
                                            "post_id": p_id,
                                            "shortcode": shortcode,
                                            "post_url": post_url
                                        })
                                except Exception:
                                    pass
            except Exception:
                pass
                
    return active_posts


def merge_and_save_new_comments(
    platform: str,
    target_name: str,
    post_id: str,
    fresh_comments: list,
    fresh_engagement: Optional[dict] = None,
    base_output_dir: str = "data",
    proxy: Optional[str] = None
) -> int:
    """Compare fresh comments with existing comments.json and append new comments/replies."""
    save_name = target_name
    try:
        target_dir = safe_target_dir(base_output_dir, platform, save_name)
    except Exception:
        return 0
        
    post_id_clean = sanitize_path_segment(str(post_id))
    post_dir = os.path.join(target_dir, post_id_clean)
    comments_file = os.path.join(post_dir, "comments.json")
    details_file = os.path.join(post_dir, "post_details.json")
    comment_media_dir = os.path.join(post_dir, "comment_media")
    
    if not os.path.exists(post_dir):
        os.makedirs(post_dir, exist_ok=True)
        
    existing_comments: List[dict] = []
    known_comment_ids: Set[str] = set()
    known_reply_ids: Set[str] = set()
    
    if os.path.exists(comments_file) and os.path.getsize(comments_file) > 0:
        try:
            with open(comments_file, "r", encoding="utf-8") as f:
                raw = json.load(f)
                if isinstance(raw, list):
                    existing_comments = raw
                    for c in existing_comments:
                        cid = str(c.get("comment_id", ""))
                        if cid:
                            known_comment_ids.add(cid)
                        for r in c.get("replies", []):
                            rid = str(r.get("reply_id", ""))
                            if rid:
                                known_reply_ids.add(rid)
        except Exception as e:
            logger.warning(f"Error reading existing comments for post {post_id}: {e}")
            
    # Serialize fresh comments if passed as Pydantic objects
    clean_fresh: List[dict] = []
    for c in fresh_comments:
        if hasattr(c, "to_dict"):
            clean_fresh.append(c.to_dict())
        elif isinstance(c, dict):
            clean_fresh.append(c)
            
    new_comments_count = 0
    new_media_tasks: List[Tuple[str, str]] = []
    
    # Track comments by ID for fast lookup and reply merging
    comment_map: Dict[str, dict] = {str(c.get("comment_id")): c for c in existing_comments if c.get("comment_id")}
    
    for fresh_c in clean_fresh:
        cid = str(fresh_c.get("comment_id", ""))
        if not cid:
            continue
            
        if cid not in known_comment_ids:
            # Entirely new top-level comment
            existing_comments.append(fresh_c)
            known_comment_ids.add(cid)
            comment_map[cid] = fresh_c
            new_comments_count += 1
            
            # Queue media for download
            c_media = fresh_c.get("media_url")
            if c_media:
                ext = get_file_extension(c_media)
                dest = os.path.join(comment_media_dir, f"{cid}_image.{ext}")
                new_media_tasks.append((c_media, dest))
                fresh_c["media_local_path"] = f"comment_media/{cid}_image.{ext}"
                
            c_gif = fresh_c.get("gif_url")
            if c_gif:
                ext = get_file_extension(c_gif)
                dest = os.path.join(comment_media_dir, f"{cid}_gif.{ext}")
                new_media_tasks.append((c_gif, dest))
                fresh_c["gif_local_path"] = f"comment_media/{cid}_gif.{ext}"
        else:
            # Top-level comment already known; inspect its nested replies for new ones
            existing_c = comment_map[cid]
            existing_replies = existing_c.get("replies", [])
            for fresh_r in fresh_c.get("replies", []):
                rid = str(fresh_r.get("reply_id", ""))
                if rid and rid not in known_reply_ids:
                    existing_replies.append(fresh_r)
                    known_reply_ids.add(rid)
                    new_comments_count += 1
                    
                    r_media = fresh_r.get("media_url")
                    if r_media:
                        ext = get_file_extension(r_media)
                        dest = os.path.join(comment_media_dir, f"{rid}_image.{ext}")
                        new_media_tasks.append((r_media, dest))
                        fresh_r["media_local_path"] = f"comment_media/{rid}_image.{ext}"
                        
                    r_gif = fresh_r.get("gif_url")
                    if r_gif:
                        ext = get_file_extension(r_gif)
                        dest = os.path.join(comment_media_dir, f"{rid}_gif.{ext}")
                        new_media_tasks.append((r_gif, dest))
                        fresh_r["gif_local_path"] = f"comment_media/{rid}_gif.{ext}"
                        
            existing_c["replies"] = existing_replies
            
    # Download any new media files
    if new_media_tasks:
        os.makedirs(comment_media_dir, exist_ok=True)
        for url, dest in new_media_tasks:
            try:
                download_file_sync(url, dest, proxy)
            except Exception as dl_err:
                logger.warning(f"Failed to download new comment media {url}: {dl_err}")
                
    # Save updated comments.json atomically
    if new_comments_count > 0:
        _atomic_write_text(comments_file, json.dumps(existing_comments, indent=2, ensure_ascii=False))
        
        # Update post_details.json engagement metrics and comment count
        if os.path.exists(details_file):
            try:
                with open(details_file, "r", encoding="utf-8") as f:
                    post_details = json.load(f)
                    
                engagement = post_details.get("engagement") or {}
                total_comments_all = len(existing_comments) + sum(len(c.get("replies", [])) for c in existing_comments if isinstance(c, dict))
                engagement["comment_count"] = total_comments_all
                if fresh_engagement:
                    if fresh_engagement.get("like_count") is not None:
                        engagement["like_count"] = fresh_engagement.get("like_count")
                    if fresh_engagement.get("share_count") is not None:
                        engagement["share_count"] = fresh_engagement.get("share_count")
                post_details["engagement"] = engagement
                post_details["last_comment_sync_at"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
                
                _atomic_write_text(details_file, json.dumps(post_details, indent=2, ensure_ascii=False))
            except Exception as detail_err:
                logger.warning(f"Failed to update post_details.json engagement: {detail_err}")
                
        logger.info(f"Post {post_id}: Synchronized {new_comments_count} new comments/replies (total: {len(existing_comments)} comments, {sum(len(c.get('replies', [])) for c in existing_comments if isinstance(c, dict))} replies)")
        
    return new_comments_count


def sync_active_comments_for_target(
    platform: str,
    target_name: str,
    scraper,
    page,
    is_hashtag: bool = False,
    active_window_days: int = 7,
    base_output_dir: str = "data",
    proxy: Optional[str] = None
) -> int:
    """Find recent active posts and sync any newly added comments."""
    active_posts = get_active_posts_for_target(
        platform=platform,
        target_name=target_name,
        is_hashtag=is_hashtag,
        base_output_dir=base_output_dir,
        active_window_days=active_window_days
    )
    
    if not active_posts:
        logger.debug(f"[{target_name}] No active posts within the {active_window_days}-day window for comment syncing.")
        return 0
        
    logger.info(f"[{target_name}] Checking comments on {len(active_posts)} active posts (< {active_window_days} days old)...")
    total_new_comments = 0
    
    for item in active_posts:
        pid = item["post_id"] if isinstance(item, dict) else item
        scode = item.get("shortcode", pid) if isinstance(item, dict) else pid
        try:
            fresh_post = scraper.scrape_post(target_name, scode, page)
            if fresh_post and hasattr(fresh_post, "comments"):
                fresh_eng = fresh_post.engagement.to_dict() if hasattr(fresh_post, "engagement") and hasattr(fresh_post.engagement, "to_dict") else None
                new_added = merge_and_save_new_comments(
                    platform=platform,
                    target_name=f"tags/{target_name}" if is_hashtag else target_name,
                    post_id=pid,
                    fresh_comments=fresh_post.comments,
                    fresh_engagement=fresh_eng,
                    base_output_dir=base_output_dir,
                    proxy=proxy
                )
                total_new_comments += new_added
        except Exception as e:
            logger.warning(f"Notice syncing comments on post {pid}: {e}")
            
    return total_new_comments
