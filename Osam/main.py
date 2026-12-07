import os
import re
import sys
import asyncio
import click
import logging
import time
import queue
import threading
from typing import List

# Add current directory to path to allow absolute imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Ensure UTF-8 output on Windows terminal/subprocesses
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from config import (
    PROXY_URL,
    OUTPUT_DIR,
    MAX_POSTS,
    MAX_COMMENTS,
    DOWNLOAD_MEDIA,
    OUTPUT_FORMAT,
    MAX_CONCURRENT_WORKERS,
    COOKIE_COOLDOWN_SEC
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
from utils.storage import (
    save_profile_json,
    save_posts_json,
    save_posts_csv,
    save_comments_csv,
    save_post_isolated,
    is_post_scraped
)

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
    return downloaded

def worker_agent_run(worker_id: int, cookie_file: str, task_queue: queue.Queue, username: str, scraper_cls, max_posts: int, max_comments: int, download_media: bool, output_dir: str, hashtag: bool, proxy_url: str, logger, thread_stats, stats_lock, platform: str):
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
    
    kwargs = scraper.get_fetcher_kwargs()
    save_name = f"tags/{username}" if hashtag else username
    
    try:
        with DynamicSession(**kwargs) as session:
            logger.info(f"Worker-{worker_id} browser session opened successfully.")
            page = session.context.pages[0] if session.context.pages else session.context.new_page()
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
                
            page.goto(base_url, wait_until="domcontentloaded")
            page.wait_for_timeout(2000)
            
            while True:
                try:
                    # Non-blocking pull with timeout (15s to avoid premature exit while other workers process slow posts)
                    task_item = task_queue.get(block=True, timeout=15.0)
                    if isinstance(task_item, tuple):
                        shortcode, retry_count = task_item
                    else:
                        shortcode, retry_count = task_item, 0
                except queue.Empty:
                    break
                    
                logger.info(f"Worker-{worker_id} pulling post {shortcode} from task queue.")
                
                try:
                    # Run post details and comment extraction
                    post_obj = scraper.scrape_post(username, shortcode, page)
                    
                    if post_obj:
                        # Save isolated Level 3 output structure
                        post_dir = save_post_isolated(platform, save_name, post_obj, output_dir)
                        
                        # Download media files inside the post dir
                        media_count = 0
                        if download_media:
                            media_count = download_post_media_isolated_sync(post_obj, post_dir, proxy_url)
                            # Re-save post details and comments to persist updated local_path
                            save_post_isolated(platform, save_name, post_obj, output_dir)
                            
                        # Update counts (thread-safe)
                        with stats_lock:
                            thread_stats["posts_scraped"] += 1
                            thread_stats["comments_scraped"] += len(post_obj.comments)
                            thread_stats["media_downloaded"] += media_count
                    else:
                        logger.warning(f"Worker-{worker_id} skipped post {shortcode} because scrape_post returned None.")
                        
                    task_queue.task_done()
                    
                    # Human-like delay
                    time.sleep(random.uniform(2.0, 5.0))
                    
                except DetectionError as de:
                    logger.error(f"Worker-{worker_id} hit block/CAPTCHA for post {shortcode}: {de}. Shutting down worker.")
                    with stats_lock:
                        thread_stats["detection_error"] = str(de)
                    # Re-queue task with incremented retry count
                    if retry_count < 3:
                        logger.warning(f"Re-queuing post {shortcode} (Detection retry {retry_count + 1}/3)")
                        task_queue.put((shortcode, retry_count + 1))
                    else:
                        logger.error(f"Dropping post {shortcode} after {retry_count} failed attempts due to detection.")
                    task_queue.task_done()
                    break
                except Exception as ex:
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

def clean_target_input(target: str, is_ht: bool) -> str:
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
    pacing: str = "balanced"
):
    """Processes a single target profile/channel/subreddit with an exclusive CookieLease if needed."""
    plat_lower = platform.lower()
    is_explicit_ht = raw_username.strip().startswith("#")
    clean_name = clean_target_input(raw_username, hashtag)
    import re
    safe_folder = re.sub(r'[\\/*?:"<>|]', '_', clean_name)
    save_name = f"tags/{safe_folder}" if hashtag else safe_folder
    
    with stats_lock:
        global_stats["attempted"] += 1
        
    lease = None
    
    # 1. Acquire exclusive cookie lease for authenticated platforms
    if plat_lower in ("instagram", "facebook", "x", "twitter") and not cookies_override:
        logger.info(f"[{worker_tag}] Requesting exclusive cookie lease for {plat_lower} target '{clean_name}'...")
        lease = global_cookie_pool.acquire(plat_lower, timeout=180.0)
        if not lease:
            err_msg = f"Timed out waiting for an available/cooled-down cookie lease for {plat_lower}"
            logger.error(f"[{worker_tag}] {err_msg}")
            with stats_lock:
                global_stats["errors"].append((clean_name, "CookiePoolTimeout", err_msg))
            return
        logger.info(f"[{worker_tag}] Granted exclusive lease '{lease.cookie_name}' (Target: {clean_name})")
        
    active_cookie = cookies_override if cookies_override else (lease.cookie_path if lease else None)
    
    try:
        target_label = f"hashtag #{clean_name}" if is_explicit_ht else (f"search query '{clean_name}'" if hashtag else f"profile/channel @{clean_name}")
        logger.info(f"[{worker_tag}] Starting scraping for {target_label}...")
        
        # Producer runs discovery
        producer_scraper = scraper_cls(
            cookies_file=active_cookie,
            max_posts=max_posts,
            max_comments=max_comments,
            download_media=download_media,
            output_dir=output_dir
        )
        
        logger.info(f"[{worker_tag}] Discovering posts (Producer)...")
        target_arg = f"#{clean_name}" if is_explicit_ht else clean_name
        try:
            profile_obj, shortcodes = producer_scraper.discover_posts(
                target_arg, 
                hashtag=hashtag,
                is_explicit_hashtag=is_explicit_ht
            )
        except TypeError:
            profile_obj, shortcodes = producer_scraper.discover_posts(target_arg, hashtag=hashtag)
        logger.info(f"[{worker_tag}] Discovery complete. Found {len(shortcodes)} posts for {clean_name}.")
        
        # Save Level 1 profile.json metadata
        try:
            save_profile_json(platform, save_name, profile_obj, output_dir)
        except Exception as pe:
            logger.warning(f"[{worker_tag}] Could not write profile.json: {pe}")
            
        # Immediately persist all fully parsed discovered posts to posts.json
        if profile_obj and hasattr(profile_obj, "posts") and profile_obj.posts:
            try:
                save_posts_json(platform, save_name, profile_obj.posts, output_dir)
                logger.info(f"[{worker_tag}] Pre-persisted {len(profile_obj.posts)} discovered posts with metrics to posts.json.")
            except Exception as pe:
                logger.warning(f"[{worker_tag}] Could not write posts.json: {pe}")
            
        # Download profile photo if enabled
        if download_media and profile_obj and hasattr(profile_obj, "identity"):
            profile_photo_url = profile_obj.identity.profile_pic_url
            if profile_photo_url:
                from utils.media import download_file_sync, get_file_extension
                ext = get_file_extension(profile_photo_url)
                profile_dest = os.path.join(output_dir, platform, save_name, f"profile_photo.{ext}")
                if download_file_sync(profile_photo_url, profile_dest, PROXY_URL):
                    logger.info(f"[{worker_tag}] Downloaded profile photo -> {profile_dest}")
            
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
                    
            if not force and is_post_scraped(platform, save_name, post_id, output_dir):
                logger.info(f"[{worker_tag}] Skipping post {post_id} — already scraped.")
                skipped_count += 1
            else:
                new_shortcodes.append(sc)
                
        logger.info(f"[{worker_tag}] Incremental filtering complete: {len(new_shortcodes)} new posts to scrape ({skipped_count} skipped).")
        
        if not new_shortcodes:
            logger.info(f"[{worker_tag}] All discovered posts for {clean_name} are already up to date!")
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
        
        worker_agent_run(
            worker_id=1,
            cookie_file=active_cookie,
            task_queue=task_queue,
            username=safe_folder,
            scraper_cls=scraper_cls,
            max_posts=max_posts,
            max_comments=max_comments,
            download_media=download_media,
            output_dir=output_dir,
            hashtag=hashtag,
            proxy_url=proxy_url,
            logger=logger,
            thread_stats=thread_stats,
            stats_lock=inner_stats_lock,
            platform=plat_lower
        )
        
        worker_detected = thread_stats.get("detection_error")
        if worker_detected:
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
        with stats_lock:
            global_stats["errors"].append((clean_name, "UnexpectedError", str(e)))
    finally:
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
def main(platform: str, usernames: List[str], cookies: str, max_posts: int, max_comments: int, download_media: bool, output_dir: str, hashtag: bool, force: bool, all_posts: bool, all_comments: bool, concurrency: int, proxy: str, pacing: str):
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
                    pacing=pacing
                )
            finally:
                target_queue.task_done()
                
    agent_threads = []
    for wid in range(1, num_workers + 1):
        t = threading.Thread(target=target_worker_loop, args=(wid,), daemon=True)
        agent_threads.append(t)
        t.start()
        
    target_queue.join()
    for t in agent_threads:
        t.join(timeout=10.0)
            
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

if __name__ == "__main__":
    main()
