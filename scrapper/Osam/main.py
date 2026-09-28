import os
import re
import sys
import random
import asyncio
import click
import logging
import time
import queue
import threading
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Dict, Any

# Add current directory to path to allow absolute imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from config import (
    PROXY_URL,
    OUTPUT_DIR,
    MAX_POSTS,
    MAX_COMMENTS,
    DOWNLOAD_MEDIA,
    OUTPUT_FORMAT,
    MAX_CONCURRENT_WORKERS,
    COOKIE_COOLDOWN_SEC,
    PLATFORM_TIERS,
    get_platform_tier,
    is_hard_platform
)
from utils.cookie_pool import global_cookie_pool, CookieLease
from scrapers.instagram import InstagramScraper
from scrapers.facebook import FacebookScraper
from scrapers.x import XScraper
from scrapers.telegram import TelegramScraper
from scrapers.reddit import RedditScraper
from scrapers.base import ProfileNotFoundError, PrivateProfileError, DetectionError
from utils.logger import setup_logger
from utils.media import get_file_extension
from utils.telemetry import ScrapeAttempt, get_telemetry_db
from utils.storage import (
    save_profile_json,
    save_posts_json,
    save_posts_csv,
    save_comments_csv,
    save_post_isolated,
    save_stories_json,
    save_highlights_json,
    save_network_json,
    is_post_scraped
)
from utils.network_interceptor import setup_route_interception
from utils.checkpoint import get_checkpoint_ledger
import signal

global_stop_event = threading.Event()

def _signal_handler(signum, frame):
    global_stop_event.set()

try:
    signal.signal(signal.SIGINT, _signal_handler)
    signal.signal(signal.SIGTERM, _signal_handler)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, _signal_handler)
except Exception:
    pass

def is_stop_requested(job_id: Optional[str] = None) -> bool:
    """Check if cancellation has been requested via OS signal or GUI control flag file."""
    if global_stop_event.is_set():
        return True
    if job_id:
        stop_flag = os.path.join(OUTPUT_DIR, ".control", f"{job_id}.stop")
        if os.path.exists(stop_flag):
            return True
    return False

async def download_all_media_async(platform: str, username: str, profile: object, posts: list, proxy: str, output_path: str) -> int:
    """Download all profile and post media asynchronously, including comment images and GIFs."""
    from utils.media import download_file
    
    download_tasks = []
    base_dir = os.path.join(output_path, platform, username)
    
    # 1. Profile photo & banner tasks
    if profile and hasattr(profile, "identity"):
        profile_photo_url = profile.identity.profile_pic_url
        if profile_photo_url:
            ext = get_file_extension(profile_photo_url)
            dest = os.path.join(base_dir, f"profile_photo.{ext}")
            download_tasks.append((profile_photo_url, dest))
            
        profile_banner_url = getattr(profile.identity, "profile_banner_url", None)
        if profile_banner_url:
            ext = get_file_extension(profile_banner_url)
            dest = os.path.join(base_dir, f"profile_banner.{ext}")
            download_tasks.append((profile_banner_url, dest))
        
    # 2. Post media tasks — use MediaItem objects from the new schema
    import glob
    for post in posts:
        media_dir = os.path.join(base_dir, "media")
        comment_media_dir = os.path.join(base_dir, "comment_media")
        os.makedirs(media_dir, exist_ok=True)
        os.makedirs(comment_media_dir, exist_ok=True)
        
        for media_item in post.media:
            url = media_item.media_url
            if not url:
                continue
            ext = get_file_extension(url)
            dest = os.path.join(media_dir, f"{post.post_id}_{media_item.media_index}.{ext}")
            media_item.local_path = f"media/{post.post_id}_{media_item.media_index}.{ext}"
            
            # Clean up stale/conflicting variants for this exact media index
            for old_file in glob.glob(os.path.join(media_dir, f"{post.post_id}_{media_item.media_index}.*")):
                if os.path.normcase(os.path.normpath(old_file)) != os.path.normcase(os.path.normpath(dest)):
                    try:
                        os.remove(old_file)
                    except Exception:
                        pass
            download_tasks.append((url, dest))

        # 2b. Quoted tweet media tasks
        quote_tweets = getattr(post, "quote_tweets", []) or []
        for qt in quote_tweets:
            qt_dict = qt if isinstance(qt, dict) else (qt.to_dict() if hasattr(qt, "to_dict") else {})
            qt_id = qt_dict.get("post_id", "quote")
            qt_media = qt_dict.get("media", []) or []
            for qm in qt_media:
                qm_url = qm.get("media_url") if isinstance(qm, dict) else getattr(qm, "media_url", None)
                if qm_url:
                    ext = get_file_extension(qm_url)
                    idx = qm.get("media_index", 1) if isinstance(qm, dict) else getattr(qm, "media_index", 1)
                    dest = os.path.join(media_dir, f"quote_{qt_id}_{idx}.{ext}")
                    for old_file in glob.glob(os.path.join(media_dir, f"quote_{qt_id}_{idx}.*")):
                        if os.path.normcase(os.path.normpath(old_file)) != os.path.normcase(os.path.normpath(dest)):
                            try:
                                os.remove(old_file)
                            except Exception:
                                pass
                    download_tasks.append((qm_url, dest))
        
        # 3. Comment images and GIFs — download to comment_media/ folder
        for comment in post.comments:
            if comment.media_url:
                ext = get_file_extension(comment.media_url)
                dest = os.path.join(comment_media_dir, f"{comment.comment_id}_image.{ext}")
                comment.media_local_path = f"comment_media/{comment.comment_id}_image.{ext}"
                for old_file in glob.glob(os.path.join(comment_media_dir, f"{comment.comment_id}_image.*")):
                    if os.path.normcase(os.path.normpath(old_file)) != os.path.normcase(os.path.normpath(dest)):
                        try:
                            os.remove(old_file)
                        except Exception:
                            pass
                download_tasks.append((comment.media_url, dest))
                
            if comment.gif_url:
                ext = get_file_extension(comment.gif_url)
                dest = os.path.join(comment_media_dir, f"{comment.comment_id}_gif.{ext}")
                comment.gif_local_path = f"comment_media/{comment.comment_id}_gif.{ext}"
                for old_file in glob.glob(os.path.join(comment_media_dir, f"{comment.comment_id}_gif.*")):
                    if os.path.normcase(os.path.normpath(old_file)) != os.path.normcase(os.path.normpath(dest)):
                        try:
                            os.remove(old_file)
                        except Exception:
                            pass
                download_tasks.append((comment.gif_url, dest))
            
            # Reply images and GIFs
            for reply in comment.replies:
                if reply.media_url:
                    ext = get_file_extension(reply.media_url)
                    dest = os.path.join(comment_media_dir, f"{reply.reply_id}_image.{ext}")
                    reply.media_local_path = f"comment_media/{reply.reply_id}_image.{ext}"
                    for old_file in glob.glob(os.path.join(comment_media_dir, f"{reply.reply_id}_image.*")):
                        if os.path.normcase(os.path.normpath(old_file)) != os.path.normcase(os.path.normpath(dest)):
                            try:
                                os.remove(old_file)
                            except Exception:
                                pass
                    download_tasks.append((reply.media_url, dest))
                    
                if reply.gif_url:
                    ext = get_file_extension(reply.gif_url)
                    dest = os.path.join(comment_media_dir, f"{reply.reply_id}_gif.{ext}")
                    reply.gif_local_path = f"comment_media/{reply.reply_id}_gif.{ext}"
                    for old_file in glob.glob(os.path.join(comment_media_dir, f"{reply.reply_id}_gif.*")):
                        if os.path.normcase(os.path.normpath(old_file)) != os.path.normcase(os.path.normpath(dest)):
                            try:
                                os.remove(old_file)
                            except Exception:
                                pass
                    download_tasks.append((reply.gif_url, dest))
            
    if not download_tasks:
        return 0

    # Deduplicate download tasks by destination path to prevent concurrent write race conditions
    unique_tasks = []
    seen_dests = set()
    for url, dest in download_tasks:
        if dest not in seen_dests:
            seen_dests.add(dest)
            unique_tasks.append((url, dest))
        
    # Limit concurrency to 5 requests at a time
    sem = asyncio.Semaphore(5)
    
    async def worker(url, dest):
        async with sem:
            return await download_file(url, dest, proxy)
            
    results = await asyncio.gather(*(worker(url, dest) for url, dest in unique_tasks))
    return sum(1 for r in results if r)

def download_post_media_isolated_sync(post, post_dir: str, proxy: str = None) -> int:
    """Download post-specific media files synchronously inside a post's directory."""
    import glob
    from utils.media import download_file_sync, get_file_extension
    
    download_tasks = []
    media_dir = os.path.join(post_dir, "media")
    comment_media_dir = os.path.join(post_dir, "comment_media")
    os.makedirs(media_dir, exist_ok=True)
    os.makedirs(comment_media_dir, exist_ok=True)
    
    # 1. Post media files
    for media_item in post.media:
        url = media_item.media_url
        if not url:
            continue
        ext = get_file_extension(url)
        dest = os.path.join(media_dir, f"{post.post_id}_{media_item.media_index}.{ext}")
        media_item.local_path = f"media/{post.post_id}_{media_item.media_index}.{ext}"
        
        # Clean up any stale/conflicting duplicate files with other extensions for this exact media index
        for old_file in glob.glob(os.path.join(media_dir, f"{post.post_id}_{media_item.media_index}.*")):
            if os.path.normcase(os.path.normpath(old_file)) != os.path.normcase(os.path.normpath(dest)):
                try:
                    os.remove(old_file)
                except Exception:
                    pass
                    
        download_tasks.append((url, dest))

    # 1b. Quoted tweet media files
    quote_tweets = getattr(post, "quote_tweets", []) or []
    for qt in quote_tweets:
        qt_dict = qt if isinstance(qt, dict) else (qt.to_dict() if hasattr(qt, "to_dict") else {})
        qt_id = qt_dict.get("post_id", "quote")
        qt_media = qt_dict.get("media", []) or []
        for qm in qt_media:
            qm_url = qm.get("media_url") if isinstance(qm, dict) else getattr(qm, "media_url", None)
            if qm_url:
                ext = get_file_extension(qm_url)
                idx = qm.get("media_index", 1) if isinstance(qm, dict) else getattr(qm, "media_index", 1)
                dest = os.path.join(media_dir, f"quote_{qt_id}_{idx}.{ext}")
                for old_file in glob.glob(os.path.join(media_dir, f"quote_{qt_id}_{idx}.*")):
                    if os.path.normcase(os.path.normpath(old_file)) != os.path.normcase(os.path.normpath(dest)):
                        try:
                            os.remove(old_file)
                        except Exception:
                            pass
                download_tasks.append((qm_url, dest))
        
    # 2. Comment images and GIFs
    for comment in post.comments:
        if comment.media_url:
            ext = get_file_extension(comment.media_url)
            dest = os.path.join(comment_media_dir, f"{comment.comment_id}_image.{ext}")
            comment.media_local_path = f"comment_media/{comment.comment_id}_image.{ext}"
            for old_file in glob.glob(os.path.join(comment_media_dir, f"{comment.comment_id}_image.*")):
                if os.path.normcase(os.path.normpath(old_file)) != os.path.normcase(os.path.normpath(dest)):
                    try:
                        os.remove(old_file)
                    except Exception:
                        pass
            download_tasks.append((comment.media_url, dest))
            
        if comment.gif_url:
            ext = get_file_extension(comment.gif_url)
            dest = os.path.join(comment_media_dir, f"{comment.comment_id}_gif.{ext}")
            comment.gif_local_path = f"comment_media/{comment.comment_id}_gif.{ext}"
            for old_file in glob.glob(os.path.join(comment_media_dir, f"{comment.comment_id}_gif.*")):
                if os.path.normcase(os.path.normpath(old_file)) != os.path.normcase(os.path.normpath(dest)):
                    try:
                        os.remove(old_file)
                    except Exception:
                        pass
            download_tasks.append((comment.gif_url, dest))
            
        # Reply images and GIFs
        for reply in comment.replies:
            if reply.media_url:
                ext = get_file_extension(reply.media_url)
                dest = os.path.join(comment_media_dir, f"{reply.reply_id}_image.{ext}")
                reply.media_local_path = f"comment_media/{reply.reply_id}_image.{ext}"
                for old_file in glob.glob(os.path.join(comment_media_dir, f"{reply.reply_id}_image.*")):
                    if os.path.normcase(os.path.normpath(old_file)) != os.path.normcase(os.path.normpath(dest)):
                        try:
                            os.remove(old_file)
                        except Exception:
                            pass
                download_tasks.append((reply.media_url, dest))
                
            if reply.gif_url:
                ext = get_file_extension(reply.gif_url)
                dest = os.path.join(comment_media_dir, f"{reply.reply_id}_gif.{ext}")
                reply.gif_local_path = f"comment_media/{reply.reply_id}_gif.{ext}"
                for old_file in glob.glob(os.path.join(comment_media_dir, f"{reply.reply_id}_gif.*")):
                    if os.path.normcase(os.path.normpath(old_file)) != os.path.normcase(os.path.normpath(dest)):
                        try:
                            os.remove(old_file)
                        except Exception:
                            pass
                download_tasks.append((reply.gif_url, dest))
                
    if not download_tasks:
        return 0

    # Deduplicate download tasks by destination path
    unique_tasks = []
    seen_dests = set()
    for url, dest in download_tasks:
        if dest not in seen_dests:
            seen_dests.add(dest)
            unique_tasks.append((url, dest))
        
    downloaded = 0
    for url, dest in unique_tasks:
        if download_file_sync(url, dest, proxy):
            downloaded += 1

    # Fallback for video items if primary video download failed (e.g. 403 AccessDenied on raw stream)
    for media_item in getattr(post, "media", []):
        if getattr(media_item, "media_type", "") == "video":
            video_file_path = os.path.join(post_dir, media_item.local_path)
            if not os.path.exists(video_file_path) and getattr(media_item, "video_info", None):
                # 1. Try preview MP4 if available
                preview_mp4 = media_item.video_info.get("preview_mp4_url")
                if preview_mp4 and preview_mp4 != media_item.media_url:
                    if download_file_sync(preview_mp4, video_file_path, proxy):
                        downloaded += 1
                        continue
                
                # 2. Try poster / thumbnail image as visual fallback
                thumb_url = media_item.video_info.get("thumbnail_url")
                if thumb_url:
                    thumb_ext = get_file_extension(thumb_url)
                    poster_dest = os.path.join(media_dir, f"{post.post_id}_{media_item.media_index}_poster.{thumb_ext}")
                    if download_file_sync(thumb_url, poster_dest, proxy):
                        media_item.video_info["poster_local_path"] = f"media/{post.post_id}_{media_item.media_index}_poster.{thumb_ext}"
                        downloaded += 1

    return downloaded

def worker_agent_run(worker_id: int, cookie_file: str, task_queue: queue.Queue, username: str, scraper_cls, max_posts: int, max_comments: int, download_media: bool, output_dir: str, hashtag: bool, proxy_url: str, logger, thread_stats, stats_lock, platform: str, job_id: str = None, discovered_cache: dict = None):
    """Worker thread target that processes posts from task_queue."""
    import random
    import time
    from scrapling.engines._browsers._controllers import DynamicSession
    from scrapers.base import DetectionError
    from utils.storage import save_post_isolated
    
    logger.info(f"Worker-{worker_id} started using cookie file: {cookie_file}")
    
    scraper = scraper_cls(
        cookies_file=cookie_file,
        max_posts=max_posts,
        max_comments=max_comments,
        download_media=download_media,
        output_dir=output_dir
    )
    if discovered_cache and hasattr(scraper, "_discovered_posts_cache"):
        scraper._discovered_posts_cache.update(discovered_cache)
    
    kwargs = scraper.get_fetcher_kwargs()
    save_name = f"tags/{username}" if hashtag else username
    
    try:
        with DynamicSession(**kwargs) as session:
            logger.info(f"Worker-{worker_id} browser session opened successfully.")
            page = session.context.pages[0] if session.context.pages else session.context.new_page()
            setup_route_interception(page)
            # Navigate once to home page to settle cookies/session
            if platform in ("x", "twitter"):
                base_url = "https://x.com/"
            elif platform == "facebook":
                base_url = "https://www.facebook.com/"
            elif platform == "reddit":
                base_url = "https://www.reddit.com/"
            elif platform == "telegram":
                base_url = "https://t.me/"
            else:
                base_url = "https://www.instagram.com/"
                
            try:
                page.goto(base_url, wait_until="domcontentloaded", timeout=10000)
                page.wait_for_timeout(2000)
            except Exception as warmup_err:
                logger.debug(f"Worker-{worker_id} warmup navigation skipped: {warmup_err}")
            
            while True:
                if is_stop_requested(job_id):
                    logger.info(f"Worker-{worker_id} detected stop signal. Gracefully exiting post queue...")
                    break
                try:
                    task_item = task_queue.get(block=True, timeout=2.0)
                    if task_item is None:
                        task_queue.task_done()
                        break
                    if isinstance(task_item, tuple):
                        shortcode, retry_count = task_item
                    else:
                        shortcode, retry_count = task_item, 0
                except queue.Empty:
                    break
                    
                logger.info(f"Worker-{worker_id} pulling post {shortcode} from task queue.")
                
                cookie_stem = os.path.splitext(os.path.basename(cookie_file))[0] if cookie_file else None
                telemetry_attempt = ScrapeAttempt(
                    platform=platform,
                    target=username,
                    content_type="post",
                    tier_attempted="browser",
                    cookie_name=cookie_stem,
                    worker_id=worker_id,
                    retry_count=retry_count,
                )
                telemetry_attempt.start_timer()
                
                try:
                    # Run post details and comment extraction
                    post_obj = scraper.scrape_post(username, shortcode, page)
                    telemetry_attempt.stop_timer()
                    
                    if post_obj:
                        post_dict = post_obj.model_dump() if hasattr(post_obj, "model_dump") else vars(post_obj)
                        telemetry_attempt.compute_completeness(post_dict)
                        telemetry_attempt.http_status = 200
                        telemetry_attempt.verdict = "ok" if telemetry_attempt.completeness >= 0.7 else "partial"
                        get_telemetry_db(output_dir).log(telemetry_attempt)
                        
                        # Save isolated Level 3 output structure
                        post_dir = save_post_isolated(platform, save_name, post_obj, output_dir)
                        
                        # Download media files inside the post dir
                        media_count = 0
                        if download_media:
                            media_count = download_post_media_isolated_sync(post_obj, post_dir, proxy_url)
                            # Re-save post details and comments to persist updated local_path
                            save_post_isolated(platform, save_name, post_obj, output_dir)
                            
                        # Record in Checkpoint Ledger
                        try:
                            get_checkpoint_ledger(output_dir).record_post_completion(
                                platform=platform,
                                target=username,
                                post_id=str(shortcode),
                                completeness=telemetry_attempt.completeness,
                                media_count=media_count,
                                comments_count=len(post_obj.comments) if hasattr(post_obj, "comments") else 0
                            )
                        except Exception as cp_err:
                            logger.debug(f"Checkpoint ledger record error: {cp_err}")

                        # Update counts (thread-safe)
                        with stats_lock:
                            thread_stats["posts_scraped"] += 1
                            thread_stats["comments_scraped"] += len(post_obj.comments)
                            thread_stats["media_downloaded"] += media_count
                    else:
                        telemetry_attempt.verdict = "empty"
                        telemetry_attempt.error_message = "scrape_post returned None"
                        get_telemetry_db(output_dir).log(telemetry_attempt)
                        logger.warning(f"Worker-{worker_id} skipped post {shortcode} because scrape_post returned None.")
                        
                    task_queue.task_done()
                    if is_stop_requested(job_id):
                        logger.info(f"Worker-{worker_id} detected stop signal. Stopping after post {shortcode}.")
                        break
                    
                    # Human-like delay
                    time.sleep(random.uniform(2.0, 5.0))
                    
                except DetectionError as de:
                    telemetry_attempt.stop_timer()
                    telemetry_attempt.http_status = 403
                    telemetry_attempt.verdict = "challenge_wall" if any(m in str(de).lower() for m in ["challenge", "checkpoint", "captcha"]) else "blocked"
                    telemetry_attempt.error_class = "DetectionError"
                    telemetry_attempt.error_message = str(de)
                    get_telemetry_db(output_dir).log(telemetry_attempt)

                    logger.warning(f"Worker-{worker_id} hit rate limit / security challenge for post {shortcode}: {de}")
                    if retry_count < 3:
                        cooldown_secs = random.uniform(30.0, 45.0)
                        logger.warning(f"Worker-{worker_id} cooling down for {cooldown_secs:.1f}s to reset rate limit before retry {retry_count + 1}/3...")
                        time.sleep(cooldown_secs)
                        task_queue.put((shortcode, retry_count + 1))
                    else:
                        logger.error(f"Dropping post {shortcode} after {retry_count} failed attempts due to detection.")
                        with stats_lock:
                            thread_stats["detection_error"] = str(de)
                    task_queue.task_done()
                except Exception as ex:
                    telemetry_attempt.stop_timer()
                    telemetry_attempt.verdict = "error"
                    telemetry_attempt.error_class = ex.__class__.__name__
                    telemetry_attempt.error_message = str(ex)
                    get_telemetry_db(output_dir).log(telemetry_attempt)

                    logger.exception(f"Unexpected error in Worker-{worker_id} processing post {shortcode}: {ex}")
                    if retry_count < 3:
                        logger.warning(f"Re-queuing post {shortcode} (Retry {retry_count + 1}/3)")
                        task_queue.put((shortcode, retry_count + 1))
                    else:
                        logger.error(f"Dropping post {shortcode} after {retry_count} failed attempts.")
                    task_queue.task_done()
                    time.sleep(3.0)
                    
    except Exception as e:
        logger.error(f"Worker-{worker_id} failed to initialize: {e}")
    finally:
        logger.info(f"Worker-{worker_id} finished/exited.")

def clean_target_input(target: str, is_ht: bool = False) -> str:
    target = target.strip()
    if target.startswith("http://") or target.startswith("https://"):
        from urllib.parse import urlparse
        path = urlparse(target).path.strip("/")
        parts = [p for p in path.split("/") if p]
        if parts:
            if parts[0] in ("explore", "hashtag") or (len(parts) >= 2 and parts[0] == "tags"):
                return parts[-1]
            elif parts[0] == "tags":
                return parts[1] if len(parts) > 1 else parts[0]
            elif len(parts) >= 2 and parts[0] in ("r", "s", "user", "u"):
                return parts[1]
            elif parts[0] in ("p", "reel", "stories"):
                return parts[-1]
            return parts[0]
    if is_ht:
        return target.lstrip("#").strip()
    if target.lower().startswith("r/"):
        return target[2:].strip("/")
    return target.lstrip("@").strip()

def process_single_target(
    platform: str,
    raw_username: str,
    scraper_cls,
    cookies_override: str,
    max_posts: int,
    max_comments: int,
    download_media: bool,
    output_dir: str,
    hashtag: bool,
    force: bool,
    logger,
    global_stats,
    stats_lock,
    worker_tag: str = "Agent-1",
    proxy_url: str = None,
    pacing: str = "balanced",
    stories: bool = False,
    highlights: bool = False,
    followers: int = 0,
    following: int = 0,
    concurrency: int = MAX_CONCURRENT_WORKERS,
    active_window_days: int = 0,
    job_id: str = None
):
    """Processes a single target profile/channel/subreddit with an exclusive CookieLease if needed."""
    plat_lower = platform.lower()
    clean_name = clean_target_input(raw_username, hashtag)
    save_name = f"tags/{clean_name}" if hashtag else clean_name
    
    with stats_lock:
        global_stats["attempted"] += 1
        
    lease = None
    worker_leases = []
    
    if is_stop_requested(job_id):
        logger.info(f"[{worker_tag}] Stop requested before target processing. Exiting {clean_name}.")
        return

    # 1. Acquire exclusive cookie lease for authenticated platforms (hard tier)
    if is_hard_platform(plat_lower) and not cookies_override:
        logger.info(f"[{worker_tag}] Requesting exclusive cookie lease for {plat_lower} target '{clean_name}' (Tier: {get_platform_tier(plat_lower)})...")
        lease = global_cookie_pool.acquire(plat_lower, timeout=180.0, job_id=job_id, worker_id=1)
        if not lease:
            err_msg = f"Timed out waiting for an available/cooled-down cookie lease for {plat_lower}"
            logger.error(f"[{worker_tag}] {err_msg}")
            with stats_lock:
                global_stats["errors"].append((clean_name, "CookiePoolTimeout", err_msg))
            return
        logger.info(f"[{worker_tag}] Granted exclusive lease '{lease.cookie_name}' (Target: {clean_name})")
        
    active_cookie = cookies_override if cookies_override else (lease.cookie_path if lease else None)
    
    try:
        logger.info(f"[{worker_tag}] Starting scraping for {'hashtag #' + clean_name if hashtag else 'profile/channel ' + clean_name}...")
        
        # Producer runs discovery
        producer_scraper = scraper_cls(
            cookies_file=active_cookie,
            max_posts=max_posts,
            max_comments=max_comments,
            download_media=download_media,
            output_dir=output_dir
        )
        
        logger.info(f"[{worker_tag}] Discovering posts (Producer)...")
        profile_obj, shortcodes = producer_scraper.discover_posts(clean_name, hashtag=hashtag)
        logger.info(f"[{worker_tag}] Discovery complete. Found {len(shortcodes)} posts for {clean_name}.")
        
        # Record profile discovery telemetry
        if profile_obj:
            cookie_stem = os.path.splitext(os.path.basename(active_cookie))[0] if active_cookie else None
            prof_attempt = ScrapeAttempt(
                platform=plat_lower,
                target=clean_name,
                content_type="profile",
                tier_attempted="producer",
                cookie_name=cookie_stem,
                http_status=200,
            )
            prof_dict = profile_obj.model_dump() if hasattr(profile_obj, "model_dump") else vars(profile_obj)
            prof_attempt.compute_completeness(prof_dict)
            prof_attempt.verdict = "ok" if prof_attempt.completeness >= 0.7 else "partial"
            get_telemetry_db(output_dir).log(prof_attempt)
        
        # Save Level 1 profile.json metadata
        try:
            save_profile_json(platform, save_name, profile_obj, output_dir)
        except Exception as pe:
            logger.warning(f"[{worker_tag}] Could not write profile.json: {pe}")

        # Save Level 1 posts.json if posts were already discovered (e.g. hashtag/search stream or timeline)
        if profile_obj and getattr(profile_obj, "posts", None):
            try:
                from utils.storage import save_posts_json
                save_posts_json(platform, save_name, profile_obj.posts, output_dir)
                logger.info(f"[{worker_tag}] Saved {len(profile_obj.posts)} initial discovered posts to posts.json")
            except Exception as spe:
                logger.warning(f"[{worker_tag}] Could not save posts.json: {spe}")
            
        # Download profile photo if enabled
        if download_media and profile_obj and hasattr(profile_obj, "identity"):
            profile_photo_url = profile_obj.identity.profile_pic_url
            if profile_photo_url:
                from utils.media import download_file_sync, get_file_extension
                ext = get_file_extension(profile_photo_url)
                profile_dest = os.path.join(output_dir, platform, save_name, f"profile_photo.{ext}")
                if download_file_sync(profile_photo_url, profile_dest, PROXY_URL):
                    logger.info(f"[{worker_tag}] Downloaded profile photo -> {profile_dest}")

        # Target UID extraction for network & story endpoints
        target_uid = getattr(profile_obj.identity, "user_id", None) if (profile_obj and hasattr(profile_obj, "identity")) else None
        if not target_uid or target_uid == "0":
            target_uid = clean_name

        # 2. Extract Active 24-Hour Stories if requested (Instagram, Facebook)
        if stories and hasattr(producer_scraper, "scrape_stories"):
            try:
                logger.info(f"[{worker_tag}] Scraping active 24h stories for {clean_name}...")
                story_items = producer_scraper.scrape_stories(target_uid, clean_name) if plat_lower == "instagram" else producer_scraper.scrape_stories(clean_name)
                if story_items:
                    save_stories_json(platform, save_name, story_items, output_dir)
                    logger.info(f"[{worker_tag}] Saved {len(story_items)} stories to data/{platform}/{save_name}/stories/stories.json")
                    if download_media:
                        from utils.media import download_file_sync
                        for s in story_items:
                            if s.media_url and s.local_path:
                                s_dest = os.path.join(output_dir, platform, save_name, s.local_path)
                                download_file_sync(s.media_url, s_dest, PROXY_URL)
            except Exception as se:
                logger.warning(f"[{worker_tag}] Could not scrape stories for {clean_name}: {se}")

        # 3. Extract Curated Highlight Albums if requested (Instagram)
        if highlights and hasattr(producer_scraper, "scrape_highlights"):
            try:
                logger.info(f"[{worker_tag}] Scraping highlight albums for {clean_name}...")
                highlight_albums = producer_scraper.scrape_highlights(target_uid, clean_name)
                if highlight_albums:
                    save_highlights_json(platform, save_name, highlight_albums, output_dir)
                    logger.info(f"[{worker_tag}] Saved {len(highlight_albums)} highlight albums to data/{platform}/{save_name}/highlights/highlights.json")
                    if download_media:
                        from utils.media import download_file_sync
                        for hl in highlight_albums:
                            for s in hl.stories:
                                if s.media_url and s.local_path:
                                    hl_dest = os.path.join(output_dir, platform, save_name, s.local_path)
                                    download_file_sync(s.media_url, hl_dest, PROXY_URL)
            except Exception as he:
                logger.warning(f"[{worker_tag}] Could not scrape highlights for {clean_name}: {he}")

        # 4. Extract Followers if count > 0
        if followers > 0:
            try:
                logger.info(f"[{worker_tag}] Scraping up to {followers} followers for {clean_name}...")
                flw_items = []
                if plat_lower == "instagram" and hasattr(producer_scraper, "scrape_followers"):
                    flw_items = producer_scraper.scrape_followers(target_uid, clean_name, max_followers=followers)
                elif plat_lower in ("x", "twitter") and hasattr(producer_scraper, "scrape_network"):
                    flw_items = producer_scraper.scrape_network(clean_name, network_type="followers", max_users=followers)
                elif plat_lower == "facebook" and hasattr(producer_scraper, "scrape_followers"):
                    flw_items = producer_scraper.scrape_followers(clean_name, max_followers=followers)
                if flw_items:
                    save_network_json(platform, save_name, "followers", flw_items, output_dir)
                    logger.info(f"[{worker_tag}] Saved {len(flw_items)} followers to data/{platform}/{save_name}/network/followers.json")
            except Exception as fe:
                logger.warning(f"[{worker_tag}] Could not scrape followers for {clean_name}: {fe}")

        # 5. Extract Following if count > 0
        if following > 0:
            try:
                logger.info(f"[{worker_tag}] Scraping up to {following} following for {clean_name}...")
                flg_items = []
                if plat_lower == "instagram" and hasattr(producer_scraper, "scrape_following"):
                    flg_items = producer_scraper.scrape_following(target_uid, clean_name, max_following=following)
                elif plat_lower in ("x", "twitter") and hasattr(producer_scraper, "scrape_network"):
                    flg_items = producer_scraper.scrape_network(clean_name, network_type="following", max_users=following)
                elif plat_lower == "facebook" and hasattr(producer_scraper, "scrape_following"):
                    flg_items = producer_scraper.scrape_following(clean_name, max_following=following)
                if flg_items:
                    save_network_json(platform, save_name, "following", flg_items, output_dir)
                    logger.info(f"[{worker_tag}] Saved {len(flg_items)} following to data/{platform}/{save_name}/network/following.json")
            except Exception as fge:
                logger.warning(f"[{worker_tag}] Could not scrape following for {clean_name}: {fge}")
            
        if not shortcodes:
            logger.warning(f"[{worker_tag}] No posts discovered for {clean_name}.")
            with stats_lock:
                global_stats["succeeded"] += 1
            return
            
        # Incremental Deduplication: Filter out already scraped posts unless --force is set
        from scrapers.instagram import shortcode_to_media_id
        new_shortcodes = []
        skipped_count = 0
        
        for sc in shortcodes:
            post_id = sc
            if plat_lower == "instagram":
                post_id = shortcode_to_media_id(sc)
            elif plat_lower == "facebook" and ("/" in sc or "fbid=" in sc):
                m1 = re.search(r'/posts/([a-zA-Z0-9_-]+)', sc)
                m2 = re.search(r'story_fbid=([a-zA-Z0-9_-]+)', sc)
                m3 = re.search(r'fbid=([a-zA-Z0-9_-]+)', sc)
                m4 = re.search(r'/reel/([a-zA-Z0-9_-]+)', sc)
                m5 = re.search(r'/permalink/([a-zA-Z0-9_-]+)', sc)
                m6 = re.search(r'/videos/[^/]+/([a-zA-Z0-9_-]+)', sc)
                m7 = re.search(r'/videos/([a-zA-Z0-9_-]+)', sc)
                m8 = re.search(r'/photos/[^/]+/([a-zA-Z0-9_-]+)', sc)
                found_id = next((m.group(1) for m in [m1, m2, m3, m4, m5, m6, m7, m8] if m), None)
                if found_id:
                    post_id = found_id
                    
            is_scraped = is_post_scraped(platform, save_name, post_id, output_dir)
            if not is_scraped:
                try:
                    is_scraped = get_checkpoint_ledger(output_dir).is_post_in_ledger(plat_lower, clean_name, post_id)
                except Exception:
                    pass

            if not force and is_scraped:
                logger.info(f"[{worker_tag}] Skipping post {post_id} — already scraped.")
                skipped_count += 1
            else:
                new_shortcodes.append(sc)
                
        logger.info(f"[{worker_tag}] Incremental filtering complete: {len(new_shortcodes)} new posts to scrape ({skipped_count} skipped).")
        
        if not new_shortcodes:
            logger.info(f"[{worker_tag}] All {len(shortcodes)} discovered posts for {clean_name} are already up to date on disk.")
            logger.info(f"[{worker_tag}] Tip: Use -f / --force to re-scrape existing posts, or increase -p / --all-posts to discover deeper historical posts.")
            if active_window_days > 0:
                from utils.comment_sync import sync_active_comments_for_target
                from scrapling.engines._browsers._controllers import DynamicSession
                kwargs = producer_scraper.get_fetcher_kwargs()
                try:
                    with DynamicSession(**kwargs) as session:
                        page = session.context.pages[0] if session.context.pages else session.context.new_page()
                        new_comments = sync_active_comments_for_target(
                            platform=plat_lower,
                            target_name=clean_name,
                            scraper=producer_scraper,
                            page=page,
                            is_hashtag=hashtag,
                            active_window_days=active_window_days,
                            base_output_dir=output_dir,
                            proxy=proxy_url
                        )
                        with stats_lock:
                            global_stats["comments_scraped"] += new_comments
                except Exception as ce:
                    logger.warning(f"[{worker_tag}] Notice syncing comments on {clean_name}: {ce}")
            with stats_lock:
                global_stats["succeeded"] += 1
            return
            
        # 2. Set up Thread-Safe Task Queue for posts
        task_queue = queue.Queue()
        for sc in new_shortcodes:
            task_queue.put((sc, 0))
            
        thread_stats = {
            "posts_scraped": 0,
            "comments_scraped": 0,
            "media_downloaded": 0
        }
        inner_stats_lock = threading.Lock()
        
        # Determine number of concurrent consumer worker agents
        if plat_lower == "reddit" and not active_cookie and not proxy_url:
            if concurrency > 1:
                logger.warning(f"[{worker_tag}] Reddit guest mode without proxies: capping concurrency from {concurrency} to 1 to stay within Reddit's IP rate limits.")
            num_post_workers = 1
        else:
            num_post_workers = min(len(new_shortcodes), max(1, concurrency))
        logger.info(f"[{worker_tag}] Spawning {num_post_workers} Worker Agents (Consumers) with isolated cookie files...")

        worker_leases = [lease] if lease else []
        worker_cookies = [active_cookie]

        # Acquire additional cookie leases for extra workers if pool is used (hard tier)
        if not cookies_override and is_hard_platform(plat_lower):
            for wid in range(2, num_post_workers + 1):
                extra_lease = global_cookie_pool.acquire(plat_lower, timeout=2.0, job_id=job_id, worker_id=wid)
                if extra_lease:
                    worker_leases.append(extra_lease)
                    worker_cookies.append(extra_lease.cookie_path)
                else:
                    logger.warning(f"[{worker_tag}] No additional cookie available for Worker-{wid}. Clamping concurrency to {len(worker_cookies)} worker(s) to avoid profile collisions.")
                    break
            num_post_workers = len(worker_cookies)
        else:
            while len(worker_cookies) < num_post_workers:
                worker_cookies.append(active_cookie)

        worker_threads = []
        for wid, c_path in enumerate(worker_cookies, start=1):
            t = threading.Thread(
                target=worker_agent_run,
                args=(
                    wid,
                    c_path,
                    task_queue,
                    clean_name,
                    scraper_cls,
                    max_posts,
                    max_comments,
                    download_media,
                    output_dir,
                    hashtag,
                    proxy_url,
                    logger,
                    thread_stats,
                    inner_stats_lock,
                    plat_lower,
                    job_id,
                    getattr(producer_scraper, "_discovered_posts_cache", None)
                ),
                daemon=True
            )
            worker_threads.append(t)
            t.start()

        # Wait for all workers to finish processing queue or exit
        while any(w.is_alive() for w in worker_threads):
            time.sleep(0.5)

        for t in worker_threads:
            t.join(timeout=5.0)
        
        worker_detected = thread_stats.get("detection_error")
        if worker_detected and thread_stats["posts_scraped"] == 0:
            err_msg = f"Worker detected bot challenge on target '{clean_name}': {worker_detected}"
            logger.error(f"[{worker_tag}] {err_msg}")
            with stats_lock:
                global_stats["errors"].append((clean_name, "DetectionError", str(worker_detected)))
            if lease:
                global_cookie_pool.mark_compromised(lease, penalty_sec=300.0)
                lease = None
        else:
            with stats_lock:
                global_stats["succeeded"] += 1

        with stats_lock:
            global_stats["posts_scraped"] += thread_stats["posts_scraped"]
            global_stats["comments_scraped"] += thread_stats["comments_scraped"]
            global_stats["media_downloaded"] += thread_stats["media_downloaded"]

        if active_window_days > 0:
            from utils.comment_sync import sync_active_comments_for_target, get_active_posts_for_target
            from scrapling.engines._browsers._controllers import DynamicSession
            active_posts = get_active_posts_for_target(
                platform=plat_lower,
                target_name=clean_name,
                is_hashtag=hashtag,
                base_output_dir=output_dir,
                active_window_days=active_window_days
            )
            prior_active = [p for p in active_posts if p.get("shortcode") not in new_shortcodes and p.get("post_id") not in new_shortcodes]
            if prior_active:
                logger.info(f"[{worker_tag}] Checking comments on {len(prior_active)} active posts (< {active_window_days}d old)...")
                kwargs = producer_scraper.get_fetcher_kwargs()
                try:
                    with DynamicSession(**kwargs) as session:
                        page = session.context.pages[0] if session.context.pages else session.context.new_page()
                        new_comments = sync_active_comments_for_target(
                            platform=plat_lower,
                            target_name=clean_name,
                            scraper=producer_scraper,
                            page=page,
                            is_hashtag=hashtag,
                            active_window_days=active_window_days,
                            base_output_dir=output_dir,
                            proxy=proxy_url
                        )
                        with stats_lock:
                            global_stats["comments_scraped"] += new_comments
                except Exception as ce:
                    logger.warning(f"[{worker_tag}] Notice syncing comments on {clean_name}: {ce}")

        # Update checkpoint ledger with target watermark
        try:
            watermark_id = new_shortcodes[0] if new_shortcodes else (shortcodes[0] if shortcodes else None)
            get_checkpoint_ledger(output_dir).update_checkpoint(
                platform=plat_lower,
                target=clean_name,
                target_type="hashtag" if hashtag else "profile",
                last_scraped_id=str(watermark_id) if watermark_id else None,
                increment_count=len(new_shortcodes)
            )
        except Exception as cp_err:
            logger.debug(f"Failed to update target checkpoint: {cp_err}")
            
    except DetectionError as de:
        err_msg = f"Blocked/Detected while scraping '{clean_name}': {de}"
        logger.error(f"[{worker_tag}] {err_msg}")
        with stats_lock:
            global_stats["errors"].append((clean_name, "DetectionError", str(de)))
        if lease:
            global_cookie_pool.mark_compromised(lease, penalty_sec=300.0)
            lease = None
    except ProfileNotFoundError as e:
        err_msg = f"Target '{clean_name}' not found: {e}"
        logger.error(f"[{worker_tag}] {err_msg}")
        with stats_lock:
            global_stats["errors"].append((clean_name, "ProfileNotFoundError", str(e)))
    except PrivateProfileError as e:
        err_msg = f"Profile '{clean_name}' is private: {e}"
        logger.error(f"[{worker_tag}] {err_msg}")
        with stats_lock:
            global_stats["errors"].append((clean_name, "PrivateProfileError", str(e)))
    except Exception as e:
        err_msg = f"Unexpected error scraping '{clean_name}': {e}"
        logger.exception(f"[{worker_tag}] {err_msg}")
    finally:
        for extra_l in worker_leases[1:]:
            try:
                global_cookie_pool.release(extra_l)
            except Exception:
                pass
        if lease:
            global_cookie_pool.release(lease)
            logger.info(f"[{worker_tag}] Released cookie lease '{lease.cookie_name}' for target {clean_name} (Cooldown: {global_cookie_pool.default_cooldown_sec}s)")


@click.command()
@click.argument("platform", type=click.Choice(["facebook", "instagram", "x", "twitter", "telegram", "reddit"], case_sensitive=False))
@click.argument("usernames", nargs=-1, required=True)
@click.option("--cookies", "-c", type=click.Path(exists=True), help="Path to Netscape cookies.txt file")
@click.option("--max-posts", "-p", type=int, default=MAX_POSTS, help="Maximum number of posts to scrape")
@click.option("--max-comments", "-cm", type=int, default=MAX_COMMENTS, help="Maximum number of comments per post")
@click.option("--download-media/--no-media", "-m/-nm", is_flag=True, default=DOWNLOAD_MEDIA, help="Download photos and media")
@click.option("--output-dir", "-o", type=click.Path(), default=OUTPUT_DIR, help="Directory to save output")
@click.option("--hashtag", "-t", is_flag=True, default=False, help="Scrape posts based on hashtags instead of profiles")
@click.option("--force", "-f", is_flag=True, default=False, help="Force re-scraping of posts even if they already exist")
@click.option("--all-posts", "--ap", is_flag=True, default=False, help="Scrape ALL available posts without limit")
@click.option("--all-comments", "--ac", is_flag=True, default=False, help="Scrape ALL available comments per post without limit")
@click.option("--concurrency", "-w", type=int, default=MAX_CONCURRENT_WORKERS, help="Maximum concurrent target scraping agents")
@click.option("--proxy", "-pr", type=str, default=None, help="Proxy URL or 'auto' for pool rotation")
@click.option("--pacing", type=click.Choice(["stealth", "balanced", "turbo"], case_sensitive=False), default="balanced", help="Anti-detection request pacing")
@click.option("--stories", "-st", is_flag=True, default=False, help="Scrape active 24-hour stories (Instagram, Facebook)")
@click.option("--highlights", "-hl", is_flag=True, default=False, help="Scrape curated story highlight albums (Instagram)")
@click.option("--followers", "-flw", type=int, default=0, help="Maximum number of followers to scrape (0 to disable)")
@click.option("--following", "-flg", type=int, default=0, help="Maximum number of following accounts to scrape (0 to disable)")
@click.option("--job-id", "-jid", type=str, default=None, help="Job tracking ID for GUI and IPC coordination")
def main(
    platform: str,
    usernames: List[str],
    cookies: str,
    max_posts: int,
    max_comments: int,
    download_media: bool,
    output_dir: str,
    hashtag: bool,
    force: bool,
    all_posts: bool,
    all_comments: bool,
    concurrency: int,
    proxy: str,
    pacing: str,
    stories: bool,
    highlights: bool,
    followers: int,
    following: int,
    job_id: str = None
):
    """Production-ready Multi-Agent Web Scraper for Facebook, Instagram, X (Twitter), Telegram, and Reddit."""
    
    # Initialize logger
    setup_logger(output_dir)
    logger = logging.getLogger("social_scraper.cli")
    
    # Handle unlimited flags/values
    if all_posts or max_posts <= 0:
        max_posts = 999999
        logger.info("Unlimited mode enabled: Scraping ALL available posts.")
        
    if all_comments or max_comments <= 0:
        max_comments = 999999
        logger.info("Unlimited mode enabled: Scraping ALL available comments per post.")
        
    logger.info("Initializing Scraper configuration...")
    
    # Choose scraper class
    plat_lower = platform.lower()
    if plat_lower == "instagram":
        scraper_cls = InstagramScraper
    elif plat_lower in ("x", "twitter"):
        scraper_cls = XScraper
    elif plat_lower == "telegram":
        scraper_cls = TelegramScraper
    elif plat_lower == "reddit":
        scraper_cls = RedditScraper
    else:
        scraper_cls = FacebookScraper
    
    # Aggregate statistics
    global_stats = {
        "attempted": 0,
        "succeeded": 0,
        "posts_scraped": 0,
        "comments_scraped": 0,
        "media_downloaded": 0,
        "errors": []
    }
    stats_lock = threading.Lock()
    
    target_queue = queue.Queue()
    for u in usernames:
        target_queue.put(u)
        
    num_workers = min(len(usernames), max(1, concurrency))
    logger.info(f"Starting Multi-Agent Orchestrator: Dispatching {len(usernames)} targets across {num_workers} concurrent Profile Agents...")
    
    def target_worker_loop(worker_id: int):
        worker_tag = f"Agent-{worker_id}"
        while True:
            if is_stop_requested(job_id):
                logger.info(f"[{worker_tag}] Cancellation requested. Stopping target processing.")
                break
            try:
                raw_u = target_queue.get_nowait()
            except queue.Empty:
                break
            
            # Resolve proxy for this agent run
            if proxy == "auto":
                try:
                    from utils.proxies import global_proxy_pool
                    active_proxy = global_proxy_pool.get_next_proxy()
                except Exception:
                    active_proxy = PROXY_URL
            elif proxy:
                active_proxy = proxy
            else:
                active_proxy = PROXY_URL

            try:
                process_single_target(
                    platform=platform,
                    raw_username=raw_u,
                    scraper_cls=scraper_cls,
                    cookies_override=cookies,
                    max_posts=max_posts,
                    max_comments=max_comments,
                    download_media=download_media,
                    output_dir=output_dir,
                    hashtag=hashtag,
                    force=force,
                    logger=logger,
                    global_stats=global_stats,
                    stats_lock=stats_lock,
                    worker_tag=worker_tag,
                    proxy_url=active_proxy,
                    pacing=pacing,
                    stories=stories,
                    highlights=highlights,
                    followers=followers,
                    following=following,
                    concurrency=concurrency,
                    job_id=job_id
                )
            finally:
                target_queue.task_done()
                
    agent_threads = []
    for wid in range(1, num_workers + 1):
        t = threading.Thread(target=target_worker_loop, args=(wid,), daemon=True)
        agent_threads.append(t)
        t.start()
        
    while any(t.is_alive() for t in agent_threads):
        if is_stop_requested(job_id):
            logger.info("Main orchestrator detected stop request. Draining agent threads...")
            while not target_queue.empty():
                try:
                    target_queue.get_nowait()
                    target_queue.task_done()
                except Exception:
                    break
            break
        time.sleep(0.5)

    for t in agent_threads:
        t.join(timeout=5.0)
            
    # Print Run Summary
    print("\n" + "=" * 50)
    print("                SCRAPING SUMMARY")
    print("=" * 50)
    print(f"Profiles Attempted: {global_stats['attempted']}")
    print(f"Profiles Succeeded: {global_stats['succeeded']}")
    print(f"Total Posts Scraped: {global_stats['posts_scraped']}")
    print(f"Total Comments Scraped: {global_stats['comments_scraped']}")
    print(f"Total Media Files Downloaded: {global_stats['media_downloaded']}")
    
    if global_stats["errors"]:
        print("\nErrors Encountered:")
        for idx, (user, err_type, err_msg) in enumerate(global_stats["errors"], 1):
            print(f"  {idx}. User: {user} | Exception: {err_type} | Message: {err_msg}")
    print("=" * 50 + "\n")


def run_auto_sync_pass(
    output_dir: str = OUTPUT_DIR,
    default_interval_sec: int = 14400,
    active_window_days: int = 7,
    proxy: Optional[str] = None,
    pacing: str = "balanced",
    concurrency: int = MAX_CONCURRENT_WORKERS,
    force_all: bool = False,
    logger = None
) -> dict:
    """Run a single pass over all due targets across all platforms."""
    from utils.target_registry import (
        load_target_manifest,
        get_due_targets,
        record_target_scrape_outcome,
        format_seconds_human
    )
    
    if not logger:
        logger = logging.getLogger("social_scraper.auto_sync")
        
    manifest = load_target_manifest(base_output_dir=output_dir, default_interval_sec=default_interval_sec)
    due_targets = get_due_targets(
        base_output_dir=output_dir,
        default_interval_sec=default_interval_sec,
        force_all=force_all
    )
    
    summary = {
        "targets_evaluated": len(manifest),
        "targets_due": len(due_targets),
        "targets_succeeded": 0,
        "targets_failed": 0,
        "new_posts_total": 0,
        "new_comments_total": 0,
        "started_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "ended_at": None
    }
    
    if not due_targets:
        logger.info("Autonomous Auto-Sync: All targets are up-to-date. No targets currently due.")
        summary["ended_at"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        return summary
        
    logger.info(f"Autonomous Auto-Sync: Found {len(due_targets)} targets due for re-scraping.")
    
    for idx, entry in enumerate(due_targets, start=1):
        target_display = f"#{entry.target_name}" if entry.is_hashtag else f"@{entry.target_name}"
        logger.info(f"[{idx}/{len(due_targets)}] Processing {entry.platform.upper()} target: {target_display}...")
        
        plat_lower = entry.platform.lower()
        if plat_lower == "instagram":
            scraper_cls = InstagramScraper
        elif plat_lower in ("x", "twitter"):
            scraper_cls = XScraper
        elif plat_lower == "telegram":
            scraper_cls = TelegramScraper
        elif plat_lower == "reddit":
            scraper_cls = RedditScraper
        else:
            scraper_cls = FacebookScraper
            
        t_stats = {
            "attempted": 0,
            "succeeded": 0,
            "posts_scraped": 0,
            "comments_scraped": 0,
            "media_downloaded": 0,
            "errors": []
        }
        t_lock = threading.Lock()
        
        # Resolve proxy
        if proxy == "auto":
            try:
                from utils.proxies import global_proxy_pool
                active_proxy = global_proxy_pool.get_next_proxy()
            except Exception:
                active_proxy = PROXY_URL
        elif proxy:
            active_proxy = proxy
        else:
            active_proxy = PROXY_URL
            
        try:
            process_single_target(
                platform=plat_lower,
                raw_username=entry.target_name,
                scraper_cls=scraper_cls,
                cookies_override=None,
                max_posts=50,
                max_comments=10,
                download_media=DOWNLOAD_MEDIA,
                output_dir=output_dir,
                hashtag=entry.is_hashtag,
                force=False,
                logger=logger,
                global_stats=t_stats,
                stats_lock=t_lock,
                worker_tag=f"AutoSync-{entry.target_name[:12]}",
                proxy_url=active_proxy,
                pacing=pacing,
                concurrency=concurrency,
                active_window_days=entry.active_window_days or active_window_days
            )
            
            is_ok = (t_stats["succeeded"] > 0) or (len(t_stats["errors"]) == 0)
            err_msg = t_stats["errors"][0][2] if t_stats["errors"] else None
            record_target_scrape_outcome(
                platform=entry.platform,
                target_name=entry.target_name,
                is_hashtag=entry.is_hashtag,
                success=is_ok,
                new_posts_scraped=t_stats["posts_scraped"],
                new_comments_scraped=t_stats["comments_scraped"],
                error_message=err_msg,
                base_output_dir=output_dir
            )
            
            if is_ok:
                summary["targets_succeeded"] += 1
            else:
                summary["targets_failed"] += 1
                
            summary["new_posts_total"] += t_stats["posts_scraped"]
            summary["new_comments_total"] += t_stats["comments_scraped"]
            logger.info(f"Target {target_display} finished: +{t_stats['posts_scraped']} posts, +{t_stats['comments_scraped']} comments, +{t_stats['media_downloaded']} media.")
            
        except Exception as te:
            logger.exception(f"Failed auto-sync on {target_display}: {te}")
            record_target_scrape_outcome(
                platform=entry.platform,
                target_name=entry.target_name,
                is_hashtag=entry.is_hashtag,
                success=False,
                error_message=str(te),
                base_output_dir=output_dir
            )
            summary["targets_failed"] += 1
            
        time.sleep(random.uniform(2.0, 5.0))
        
    summary["ended_at"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    return summary


@click.command(name="auto-sync")
@click.option("--interval", "-i", default="4h", help="Default re-scrape interval (e.g., '30m', '2h', '1d').")
@click.option("--active-window", "-aw", default="7d", help="Freshness window to sync comments on recent posts (e.g., '7d', '14d').")
@click.option("--once", is_flag=True, default=False, help="Run a single pass across all due targets and exit.")
@click.option("--daemon", is_flag=True, default=False, help="Run continuously in background daemon loop.")
@click.option("--jitter", type=float, default=10.0, help="Randomized sleep variance percentage (default: 10 for ±10%).")
@click.option("--output-dir", "-o", default=OUTPUT_DIR, help="Base directory of scraped data.")
@click.option("--proxy", "-pr", default=None, help="Proxy URL or 'auto' for pool rotation.")
@click.option("--pacing", type=click.Choice(["stealth", "balanced", "turbo"], case_sensitive=False), default="balanced", help="Anti-detection request pacing.")
@click.option("--concurrency", "-w", type=int, default=MAX_CONCURRENT_WORKERS, help="Concurrent workers per target.")
@click.option("--force-all", is_flag=True, default=False, help="Force scan all targets regardless of due schedule.")
def auto_sync_cli(
    interval: str,
    active_window: str,
    once: bool,
    daemon: bool,
    jitter: float,
    output_dir: str,
    proxy: str,
    pacing: str,
    concurrency: int,
    force_all: bool
):
    """Autonomous background scraper & comment delta sync engine.
    
    Automatically discovers all previously scraped profiles and hashtags in data/
    and periodically re-scans them on a configurable schedule to capture new posts
    and new comments without redundant downloads.
    """
    from utils.target_registry import parse_time_interval, format_seconds_human, load_target_manifest
    
    setup_logger(output_dir)
    logger = logging.getLogger("social_scraper.auto_sync")
    
    default_interval_sec = parse_time_interval(interval)
    active_window_sec = parse_time_interval(active_window)
    active_window_days = max(1, active_window_sec // 86400)
    
    logger.info("=" * 60)
    logger.info("  AUTONOMOUS AUTO-SCRAPE & COMMENT DELTA ENGINE")
    logger.info(f"  Cadence Interval:     {format_seconds_human(default_interval_sec)} ({default_interval_sec}s)")
    logger.info(f"  Active Window:        {active_window_days} days")
    logger.info(f"  Mode:                 {'Continuous Daemon (--daemon)' if daemon else 'Single Pass'}")
    logger.info(f"  Pacing:               {pacing}")
    logger.info(f"  Data Directory:       {output_dir}")
    logger.info("=" * 60)
    
    manifest = load_target_manifest(base_output_dir=output_dir, default_interval_sec=default_interval_sec)
    logger.info(f"Target Catalog initialized with {len(manifest)} monitored accounts/hashtags.")
    
    if once or not daemon:
        logger.info("Starting synchronization pass...")
        summary = run_auto_sync_pass(
            output_dir=output_dir,
            default_interval_sec=default_interval_sec,
            active_window_days=active_window_days,
            proxy=proxy,
            pacing=pacing,
            concurrency=concurrency,
            force_all=force_all,
            logger=logger
        )
        print("\n" + "=" * 50)
        print("         AUTO-SYNC PASS SUMMARY")
        print("=" * 50)
        print(f"Targets Evaluated:   {summary['targets_evaluated']}")
        print(f"Targets Due:         {summary['targets_due']}")
        print(f"Targets Succeeded:   {summary['targets_succeeded']}")
        print(f"Targets Failed:      {summary['targets_failed']}")
        print(f"New Posts Scraped:   {summary['new_posts_total']}")
        print(f"New Comments Synced: {summary['new_comments_total']}")
        print("=" * 50 + "\n")
        if not daemon:
            return
            
    # Continuous Daemon Mode
    logger.info("Entering continuous monitoring daemon loop (Ctrl+C to stop)...")
    try:
        while True:
            summary = run_auto_sync_pass(
                output_dir=output_dir,
                default_interval_sec=default_interval_sec,
                active_window_days=active_window_days,
                proxy=proxy,
                pacing=pacing,
                concurrency=concurrency,
                force_all=False,
                logger=logger
            )
            
            updated_manifest = load_target_manifest(base_output_dir=output_dir, default_interval_sec=default_interval_sec)
            now_dt = datetime.now(timezone.utc)
            
            min_wait_sec = default_interval_sec
            for entry in updated_manifest.values():
                if entry.enabled and entry.next_run_at:
                    try:
                        n_dt = datetime.fromisoformat(entry.next_run_at.replace("Z", "+00:00"))
                        wait_s = (n_dt - now_dt).total_seconds()
                        if 0 < wait_s < min_wait_sec:
                            min_wait_sec = wait_s
                    except Exception:
                        pass
                        
            min_wait_sec = max(30, int(min_wait_sec))
            jitter_ratio = (jitter / 100.0)
            applied_wait = min_wait_sec * random.uniform(1.0 - jitter_ratio, 1.0 + jitter_ratio)
            applied_wait = max(15, applied_wait)
            
            logger.info(f"Next scan cycle scheduled in ~{format_seconds_human(int(applied_wait))} (at ~{(now_dt + timedelta(seconds=applied_wait)).strftime('%H:%M:%S UTC')}). Sleeping...")
            time.sleep(applied_wait)
            
    except KeyboardInterrupt:
        logger.info("Autonomous Auto-Sync daemon stopped by user.")


def telemetry_cli():
    """CLI subcommand to view scraping telemetry and reliability health."""
    import argparse
    from utils.telemetry import get_telemetry_db
    from config import OUTPUT_DIR

    parser = argparse.ArgumentParser(description="View scraping telemetry and reliability health.")
    parser.add_argument("--platform", "-p", type=str, default=None, help="Filter by platform (e.g. instagram, x, facebook)")
    parser.add_argument("--hours", "-H", type=int, default=168, help="Lookback window in hours (default: 168 = 7 days)")
    parser.add_argument("--recent", "-r", type=int, default=15, help="Number of recent attempts to display (default: 15)")
    parser.add_argument("--missing", "-m", action="store_true", help="Show missing field frequencies")
    args = parser.parse_args()

    db = get_telemetry_db(OUTPUT_DIR)
    stats = db.query_stats(platform=args.platform, hours=args.hours)
    recent = db.get_recent_attempts(limit=args.recent, platform=args.platform)

    print("\n" + "=" * 70)
    print("           OSAM SCRAPING RELIABILITY TELEMETRY")
    print("=" * 70)
    plat_str = f"Platform: {args.platform.upper()}" if args.platform else "All Platforms"
    print(f"Scope: {plat_str} | Window: Last {args.hours} hours")
    print("-" * 70)
    print(f"Total Scrape Attempts:    {stats.get('total', 0)}")
    print(f"Success Rate:             {stats.get('success_rate', 100.0):.2f}%")
    print(f"Successful (OK):          {stats.get('ok_count', 0)}")
    print(f"Partial Responses:        {stats.get('partial_count', 0)}")
    print(f"Blocked (HTTP 4xx):       {stats.get('blocked_count', 0)}")
    print(f"Challenge / Captcha:      {stats.get('challenge_count', 0)}")
    print(f"Schema Drift Detected:    {stats.get('drift_count', 0)}")
    print(f"Avg Completeness Score:   {stats.get('avg_completeness', 0.0) * 100:.1f}%")
    print(f"Avg Request Latency:      {stats.get('avg_latency_ms', 0.0):.0f} ms")
    print(f"Avg Response Size:        {stats.get('avg_response_bytes', 0.0) / 1024:.1f} KB")
    print("=" * 70)

    if args.missing and args.platform:
        rates = db.get_field_missing_rates(args.platform, hours=args.hours)
        if rates:
            print(f"\nMissing Field Frequencies ({args.platform.upper()}):")
            for f, pct in rates.items():
                print(f"  - {f:<20} {pct:.1f}% missing")
            print("-" * 70)

    if recent:
        print(f"\nRecent {len(recent)} Scrape Attempts:")
        print(f"{'ID':<5} {'Time':<19} {'Platform':<10} {'Type':<8} {'Status':<6} {'Latency':<8} {'Complete':<9} {'Verdict':<10}")
        print("-" * 80)
        for r in recent:
            ts_short = (r.get("ts") or "")[:19].replace("T", " ")
            plat = (r.get("platform") or "")[:9]
            ctype = (r.get("content_type") or "")[:7]
            status = str(r.get("http_status") or "-")[:5]
            lat = f"{r.get('latency_ms', 0):.0f}ms"
            comp = f"{r.get('completeness', 0) * 100:.0f}%"
            verd = (r.get("verdict") or "unknown")[:10]
            print(f"{r.get('id', 0):<5} {ts_short:<19} {plat:<10} {ctype:<8} {status:<6} {lat:<8} {comp:<9} {verd:<10}")
        print("=" * 80 + "\n")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in ("auto-sync", "sync", "daemon", "--auto-sync"):
        sys.argv.pop(1)
        auto_sync_cli()
    elif len(sys.argv) > 1 and sys.argv[1] in ("telemetry", "stats", "--telemetry"):
        sys.argv.pop(1)
        telemetry_cli()
    else:
        main()
