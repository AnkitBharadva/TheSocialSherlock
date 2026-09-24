import os
import time
import random
import logging
import threading
from typing import Dict, Any, List, Callable
from config import (
    USER_AGENTS,
    PROXY_URL,
    SESSION_DIR,
    HEADLESS,
    get_platform_tier,
    is_hard_platform,
    normalize_platform_name
)
from scrapling.fetchers import DynamicFetcher
from scrapling.engines.toolbelt.custom import Response
import utils.scrapling_patch  # Defend against Playwright Response GC / unbounded heap growth exceptions
from utils.cookies import parse_netscape_cookies, parse_session_file, cleanup_session_dir
from utils.logger import setup_logger
from utils.telemetry import ScrapeAttempt, get_telemetry_db
from utils.network_interceptor import setup_route_interception
from utils.proxies import global_proxy_pool

class ScraperError(Exception):
    """Base exception for all scraper errors."""
    pass

class ProfileNotFoundError(ScraperError):
    """Raised when the target profile is not found."""
    pass

class PrivateProfileError(ScraperError):
    """Raised when the target profile is private."""
    pass

class DetectionError(ScraperError):
    """Raised when the scraper is detected or blocked by anti-bot measures."""
    pass

class BaseScraper:
    def __init__(self, platform: str, cookies_file: str = None, max_posts: int = 12, max_comments: int = 10, download_media: bool = True, output_dir: str = "./output"):
        self.platform = platform
        self.canonical_platform = normalize_platform_name(platform)
        self.tier = get_platform_tier(platform)
        self.is_hard_tier = is_hard_platform(platform)
        self.cookies_file = cookies_file
        self.max_posts = max_posts
        self.max_comments = max_comments
        self.download_media = download_media
        self.output_dir = output_dir
        
        # Setup structured logger & telemetry database
        setup_logger(self.output_dir)
        self.logger = logging.getLogger(f"social_scraper.{platform}")
        self.logger.debug(f"BaseScraper initialized for '{self.platform}' (tier: {self.tier})")
        self.telemetry_db = get_telemetry_db(self.output_dir)
        
        # Resolve cookie files
        self.cookie_files = []
        self._cookie_index = 0
        self._cookie_lock = threading.Lock()
        
        if cookies_file:
            if os.path.isdir(cookies_file):
                self.cookie_files = sorted([
                    os.path.join(cookies_file, f)
                    for f in os.listdir(cookies_file)
                    if f.endswith((".txt", ".json")) and not f.startswith(".")
                ])
                self.logger.info(f"Detected {len(self.cookie_files)} cookie files in directory: {cookies_file}")
            elif os.path.isfile(cookies_file):
                self.cookie_files = [cookies_file]
                self.logger.info(f"Using specified cookie file: {cookies_file}")
        else:
            # Auto-detect cookies in standard paths
            # 1. Check cookies/<platform>/
            plat_dir = os.path.join("cookies", platform)
            if os.path.isdir(plat_dir):
                self.cookie_files = sorted([
                    os.path.join(plat_dir, f)
                    for f in os.listdir(plat_dir)
                    if f.endswith((".txt", ".json")) and not f.startswith(".")
                ])
                if self.cookie_files:
                    self.logger.info(f"Auto-detected {len(self.cookie_files)} cookie files in '{plat_dir}'")
            
            # 2. Check cookies/ directory if still none
            if not self.cookie_files and os.path.isdir("cookies"):
                self.cookie_files = sorted([
                    os.path.join("cookies", f)
                    for f in os.listdir("cookies")
                    if f.endswith((".txt", ".json")) and not f.startswith(".")
                ])
                if self.cookie_files:
                    self.logger.info(f"Auto-detected {len(self.cookie_files)} cookie files in 'cookies/'")
            
        # Create session path for default/fallback persistence
        self.session_path = os.path.join(SESSION_DIR, platform)
        os.makedirs(self.session_path, exist_ok=True)
        
        # Stats tracking
        self.stats = {
            "attempted": 0,
            "succeeded": 0,
            "posts_scraped": 0,
            "comments_scraped": 0,
            "media_downloaded": 0,
            "errors": []
        }

    def get_fetcher_kwargs(self) -> Dict[str, Any]:
        """Generate keywords arguments for the Scrapling fetcher context with thread-isolated session storage."""
        thread_id = threading.get_ident()
        isolated_fallback = os.path.join(SESSION_DIR, self.platform, f"worker_{thread_id}")
        os.makedirs(isolated_fallback, exist_ok=True)
        
        cleanup_session_dir(isolated_fallback)

        kwargs = {
            "headless": HEADLESS,
            "user_data_dir": isolated_fallback,  # Thread-isolated fallback storage state
            "useragent": random.choice(USER_AGENTS),  # Rotate UA
            "google_search": True,
            "block_ads": True,
        }
        
        if PROXY_URL:
            kwargs["proxy"] = PROXY_URL
            kwargs["block_webrtc"] = True
            
        if self.cookie_files:
            # Round-robin selection of cookie file
            with self._cookie_lock:
                selected_file = self.cookie_files[self._cookie_index % len(self.cookie_files)]
                self._cookie_index += 1
            
            # Parse cookies (Netscape .txt or Playwright storage_state .json)
            cookies = parse_session_file(selected_file)
            if cookies:
                kwargs["cookies"] = cookies
                
            # Create a unique session folder name based on the cookie filename (e.g. jaamaan003)
            cookie_name = os.path.splitext(os.path.basename(selected_file))[0]
            session_path = os.path.join(SESSION_DIR, self.platform, cookie_name)
            os.makedirs(session_path, exist_ok=True)
            cleanup_session_dir(session_path)
            
            kwargs["user_data_dir"] = session_path
            self.logger.info(f"Selected cookie file '{selected_file}' for session: '{cookie_name}' (loaded {len(cookies)} cookies)")
            
        return kwargs

    def discover_posts(self, target: str, hashtag: bool) -> tuple[Any, list[str]]:
        """Run discovery to extract profile metadata and a list of post IDs/shortcodes."""
        raise NotImplementedError("discover_posts not implemented for this scraper")

    def scrape_post(self, target: str, post_id: str, page) -> Any:
        """Fetch and parse details for a single post using an open page context."""
        raise NotImplementedError("scrape_post not implemented for this scraper")

    def fetch_with_retry(self, url: str, is_block_func: Callable[[Response], bool], page_action: Callable = None, page_setup: Callable = None) -> Response:
        """Fetch a URL with exponential backoff and anti-detection CAPTCHA retries."""
        max_attempts = 3
        backoffs = [1, 2, 4]
        
        for attempt in range(1, max_attempts + 1):
            kwargs = self.get_fetcher_kwargs()
            if page_action:
                kwargs["page_action"] = page_action
            original_setup = page_setup
            def _enhanced_page_setup(page):
                setup_route_interception(page)
                if original_setup:
                    original_setup(page)
            kwargs["page_setup"] = _enhanced_page_setup
                
            cookie_stem = None
            if kwargs.get("user_data_dir"):
                cookie_stem = os.path.basename(kwargs["user_data_dir"])

            telemetry_attempt = ScrapeAttempt(
                platform=self.platform,
                target=url,
                content_type="page",
                tier_attempted="browser",
                cookie_name=cookie_stem,
                retry_count=attempt - 1,
            )
            telemetry_attempt.start_timer()
            
            self.logger.info(f"Fetching URL: {url} (Attempt {attempt}/{max_attempts})")
            
            try:
                # Exponential backoff for network/browser connection timeouts
                res = None
                for b_time in backoffs:
                    try:
                        res = DynamicFetcher.fetch(url, **kwargs)
                        break
                    except Exception as ex:
                        self.logger.warning(f"Connection issue: {ex}. Retrying in {b_time}s...")
                        if kwargs.get("user_data_dir"):
                            cleanup_session_dir(kwargs["user_data_dir"])
                        time.sleep(b_time)
                        
                if res is None:
                    raise RuntimeError("Failed to obtain a response after backoff retries")
                    
                telemetry_attempt.stop_timer()
                elapsed = telemetry_attempt.latency_ms / 1000.0
                telemetry_attempt.http_status = getattr(res, "status", None)
                resp_text = getattr(res, "text", "") or ""
                telemetry_attempt.response_bytes = len(resp_text) if resp_text else (len(getattr(res, "body", b"")) if hasattr(res, "body") and res.body else 0)

                self.logger.info(f"Response status: {res.status} for {url} in {elapsed:.2f}s")
                
                # Check if we were detected or blocked
                if is_block_func(res):
                    telemetry_attempt.verdict = "blocked"
                    self.telemetry_db.log(telemetry_attempt)
                    if kwargs.get("proxy"):
                        global_proxy_pool.record_outcome(kwargs["proxy"], success=False, status_code=getattr(res, "status", None), error_type="blocked")
                    if attempt < max_attempts:
                        pause_time = random.randint(30, 60)
                        self.logger.warning(
                            f"Block/CAPTCHA detected at {url}. "
                            f"Pausing for {pause_time} seconds before retry..."
                        )
                        time.sleep(pause_time)
                        continue
                    else:
                        raise DetectionError(f"Persistent block or CAPTCHA encountered at {url}")
                        
                telemetry_attempt.verdict = "ok"
                telemetry_attempt.completeness = 1.0
                self.telemetry_db.log(telemetry_attempt)
                if kwargs.get("proxy"):
                    global_proxy_pool.record_outcome(kwargs["proxy"], success=True, status_code=getattr(res, "status", None))

                # Randomized delay between page loads (uniform random 3-8 seconds)
                delay = random.uniform(3.0, 8.0)
                self.logger.debug(f"Sleeping for {delay:.2f}s after page load")
                time.sleep(delay)
                
                return res
                
            except Exception as e:
                telemetry_attempt.stop_timer()
                telemetry_attempt.verdict = "error"
                telemetry_attempt.error_class = type(e).__name__
                telemetry_attempt.error_message = str(e)
                self.telemetry_db.log(telemetry_attempt)
                if kwargs.get("proxy"):
                    global_proxy_pool.record_outcome(kwargs["proxy"], success=False, error_type=type(e).__name__)

                self.logger.error(f"Error fetching {url} on attempt {attempt}: {e}")
                if attempt == max_attempts:
                    raise e
                time.sleep(2)
                
        raise RuntimeError(f"Request to {url} failed")

    def simulate_human_scroll(self, page, scroll_selector: str = None) -> int:
        """Simulate human-like scrolling patterns within the page context."""
        self.logger.debug("Simulating human-like scrolling")
        scroll_count = 0
        try:
            # Scroll multiple times with randomized delay
            for _ in range(random.randint(3, 6)):
                if scroll_selector:
                    page.evaluate("""(selector) => {
                        const el = document.querySelector(selector);
                        if (el) {
                            el.scrollTop = el.scrollTop + Math.floor(Math.random() * 400) + 200;
                        }
                    }""", scroll_selector)
                else:
                    # Randomize scroll distance
                    scroll_distance = random.randint(300, 700)
                    page.evaluate(f"window.scrollBy(0, {scroll_distance})")
                    
                scroll_count += 1
                scroll_delay = random.uniform(1.0, 3.0)
                self.logger.debug(f"Scroll {scroll_count} done. Sleeping for {scroll_delay:.2f}s")
                page.wait_for_timeout(int(scroll_delay * 1000))
        except Exception as e:
            self.logger.error(f"Error scrolling: {e}")
            
        return scroll_count
