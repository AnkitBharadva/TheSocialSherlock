import os
import re
import random
import logging
from datetime import datetime, timezone
from typing import List, Dict, Any, Tuple, Optional
from urllib.parse import urlparse

from models.profile import UserProfile, Identity, BioStats
from models.post import Post, Engagement, MediaItem, Liker, LocationData
from models.comment import Comment, Reply
from scrapers.base import BaseScraper, ProfileNotFoundError, PrivateProfileError, DetectionError
from utils.media import get_file_extension


def parse_count_str(val_str: Any) -> int:
    """Parse count string like '24.5k', '1.2m', '760', '250,000 members' into an integer."""
    if not val_str:
        return 0
    raw = str(val_str).replace(',', '').strip()
    m = re.search(r'([\d.]+)', raw)
    if not m:
        return 0
    try:
        num = float(m.group(1))
        unit_match = re.search(r'[\d.]+\s*([KMBkmb])(?:\b|\s|$)', raw)
        unit = unit_match.group(1).upper() if unit_match else ''
        if unit == 'M':
            return int(num * 1_000_000)
        elif unit == 'K':
            return int(num * 1_000)
        elif unit == 'B':
            return int(num * 1_000_000_000)
        return int(num)
    except Exception:
        return 0


def format_iso_timestamp(ts: Any) -> str:
    """Format Unix timestamp or date string into standard ISO 8601 UTC string."""
    if not ts:
        return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    try:
        t_val = float(ts)
        return datetime.fromtimestamp(t_val, tz=timezone.utc).isoformat().replace("+00:00", "Z")
    except Exception:
        pass

    if isinstance(ts, str):
        for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(ts.strip(), fmt)
                if not dt.tzinfo:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
            except Exception:
                continue
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def safe_evaluate(page, script: str, arg: Any = None, max_retries: int = 3, delay: float = 1.0) -> Any:
    """Safely execute page.evaluate with retries against execution context destruction during SPA navigation."""
    for attempt in range(1, max_retries + 1):
        try:
            if arg is not None:
                return page.evaluate(script, arg)
            return page.evaluate(script)
        except Exception as e:
            err_str = str(e).lower()
            if any(term in err_str for term in ("execution context was destroyed", "navigating", "frame was detached", "target closed")):
                if attempt < max_retries:
                    try:
                        page.wait_for_load_state("domcontentloaded", timeout=4000)
                    except Exception:
                        pass
                    page.wait_for_timeout(int(delay * 1000 * attempt))
                    continue
            raise


class RedditScraper(BaseScraper):
    """Production-ready Reddit Community & Post Scraper using Playwright stealth browser automation.
    
    Supports dual-mode ingestion:
      1. Anonymous Guest Mode - scrapes public subreddits with human-like scrolling.
      2. Authenticated Cookie Mode (cookies/reddit/*.txt) - bypasses 18+/NSFW gates & quarantined walls.
    """

    def __init__(
        self,
        cookies_file: str = None,
        max_posts: int = 12,
        max_comments: int = 10,
        download_media: bool = True,
        output_dir: str = "./output"
    ):
        super().__init__("reddit", cookies_file, max_posts, max_comments, download_media, output_dir)

    def _clean_subreddit_name(self, target: str) -> str:
        """Extract clean subreddit name from target string or URL."""
        t = target.strip()
        sub = t
        if t.startswith("http://") or t.startswith("https://"):
            parsed = urlparse(t)
            parts = [p for p in parsed.path.strip("/").split("/") if p]
            if len(parts) >= 2 and parts[0] == "r":
                sub = parts[1]
            elif parts:
                sub = parts[0]
        elif t.lower().startswith("r/"):
            sub = t[2:].strip("/")
        elif t.lower().startswith("u/") or t.lower().startswith("user/"):
            sub = t.split("/")[-1].strip("/")
            
        clean = re.sub(r'[^a-zA-Z0-9_]', '', sub).strip()
        return clean or "all"

    def discover_posts(self, target: str, hashtag: bool = False) -> Tuple[UserProfile, List[str]]:
        """Discover subreddit community metadata and a list of post IDs/shortcodes."""
        self.stats["attempted"] += 1
        sub_name = self._clean_subreddit_name(target)
        sub_url = f"https://www.reddit.com/r/{sub_name}/"
        self.logger.info(f"Discovering Reddit subreddit posts: r/{sub_name} via {sub_url}")

        from scrapling.engines._browsers._controllers import DynamicSession
        kwargs = self.get_fetcher_kwargs()

        result_container = {
            "profile": None,
            "post_ids": [],
            "error": None,
            "error_type": None
        }

        def page_action_callback(page):
            try:
                page.goto(sub_url, wait_until="domcontentloaded", timeout=25000)
                page.wait_for_timeout(random.randint(1500, 2500))

                # Check for 18+ / NSFW Interstitial Button and click if present
                try:
                    nsfw_btn = page.locator('button:has-text("Yes"), button:has-text("Continue"), button:has-text("I am 18+"), button[data-testid="age-gate-continue"]')
                    if nsfw_btn.count() > 0 and nsfw_btn.first.is_visible():
                        nsfw_btn.first.click()
                        page.wait_for_timeout(1500)
                except Exception:
                    pass

                # Check if subreddit exists or is banned/private
                sub_status = safe_evaluate(page, """
                    () => {
                        const text = document.body ? document.body.innerText : '';
                        if (text.includes("blocked by network security") || text.includes("Whoa there, pardner!") || window.location.href.includes("js_challenge=1")) {
                            return { status: "blocked" };
                        }
                        if (text.includes("Community not found") || text.includes("nobody on Reddit goes by that name") || text.includes("404 Not Found")) {
                            return { status: "not_found" };
                        }
                        if (text.includes("This community is private") || text.includes("Must be invited")) {
                            return { status: "private" };
                        }
                        if (text.includes("This community has been banned")) {
                            return { status: "banned" };
                        }
                        return { status: "ok" };
                    }
                """)

                if sub_status.get("status") == "blocked":
                    self.logger.warning(f"Reddit web session encountered security check for r/{sub_name}. Falling back to RSS feed.")
                elif sub_status.get("status") == "not_found":
                    result_container["error"] = f"Subreddit 'r/{sub_name}' not found."
                    result_container["error_type"] = "ProfileNotFoundError"
                    return
                elif sub_status.get("status") in ("private", "banned"):
                    result_container["error"] = f"Subreddit 'r/{sub_name}' is {sub_status.get('status')}."
                    result_container["error_type"] = "PrivateProfileError"
                    return

                # Extract Subreddit Community Metadata
                community_meta = safe_evaluate(page, """
                    () => {
                        // Title / Display Name
                        const titleEl = document.querySelector('h1, shreddit-subreddit-header h1, h1._2yYgiMmHQ7h8nh0umo0dbo');
                        const title = titleEl ? titleEl.innerText.trim() : '';
                        
                        // Sidebar Description / Bio
                        const descEl = document.querySelector('div[data-testid="subreddit-sidebar"] p, shreddit-subreddit-header p, div._1zPvgOKFiNmYcm0YjpSGWn');
                        const description = descEl ? descEl.innerText.trim() : '';
                        
                        // Subscriber / Member Count
                        const subEl = document.querySelector('span[data-testid="subreddit-subscribers-count"], faceplate-number[number], div[data-testid="subreddit-sidebar"]');
                        const subscribersText = subEl ? subEl.innerText.trim() : '';
                        
                        // Icon & Banner
                        const iconEl = document.querySelector('shreddit-subreddit-header img, img[alt*="icon"], img[alt*="community icon"]');
                        const iconUrl = iconEl ? iconEl.src : '';
                        
                        return {
                            title,
                            description,
                            subscribersText,
                            iconUrl
                        };
                    }
                """)

                # Fetch post list via in-page JSON API with cursor pagination (?after=...)
                js_fetch_posts = """
                async (args) => {
                    const sub = args.sub;
                    const maxPosts = args.maxPosts || 100;
                    let allIds = [];
                    let after = null;
                    let pages = 0;
                    const maxPages = Math.min(30, Math.ceil(maxPosts / 25) + 3);

                    while (allIds.length < maxPosts && pages < maxPages) {
                        pages++;
                        let url = `/r/${sub}/new.json?limit=100`;
                        if (after) {
                            url += `&after=${encodeURIComponent(after)}`;
                        }
                        try {
                            const res = await fetch(url, {
                                headers: { 'Accept': 'application/json' }
                            });
                            if (res.status !== 200) break;
                            const json = await res.json();
                            const children = json?.data?.children || [];
                            if (!children.length) break;

                            for (const child of children) {
                                const pData = child?.data;
                                const pid = pData?.id;
                                if (pid && !allIds.includes(pid)) {
                                    allIds.push(pid);
                                    if (allIds.length >= maxPosts) break;
                                }
                            }

                            after = json?.data?.after;
                            if (!after) break;

                            // Gentle pacing between pagination pages
                            await new Promise(r => setTimeout(r, 600));
                        } catch (e) {
                            break;
                        }
                    }
                    return { status: 200, ids: allIds };
                }
                """
                api_res = safe_evaluate(page, js_fetch_posts, {"sub": sub_name, "maxPosts": self.max_posts})
                post_ids = []

                if isinstance(api_res, dict) and api_res.get("status") == 200 and api_res.get("ids"):
                    post_ids = api_res["ids"]

                # DOM fallback for post ID discovery if API returned empty
                if not post_ids:
                    dom_ids = safe_evaluate(page, """
                        async (maxPosts) => {
                            const ids = [];
                            let scrolls = 0;
                            const maxScrolls = Math.min(50, Math.ceil(maxPosts / 5) + 5);
                            let lastCount = 0;
                            let sameCountRepeats = 0;

                            while (ids.length < maxPosts && scrolls < maxScrolls) {
                                scrolls++;
                                const posts = document.querySelectorAll('shreddit-post, article, div[data-testid="post-container"]');
                                for (const p of posts) {
                                    const idAttr = p.getAttribute('id') || p.getAttribute('data-fullname') || '';
                                    const cleanId = idAttr.replace(/^t3_/, '');
                                    if (cleanId && !ids.includes(cleanId)) {
                                        ids.push(cleanId);
                                        if (ids.length >= maxPosts) break;
                                    }
                                }

                                if (ids.length >= maxPosts) break;

                                if (ids.length === lastCount) {
                                    sameCountRepeats++;
                                    if (sameCountRepeats >= 3) break;
                                } else {
                                    sameCountRepeats = 0;
                                    lastCount = ids.length;
                                }

                                window.scrollBy(0, window.innerHeight * 2);
                                await new Promise(r => setTimeout(r, 1000));
                            }
                            return ids;
                        }
                    """, self.max_posts)
                    if dom_ids:
                        post_ids = dom_ids

                sub_count = parse_count_str(community_meta.get("subscribersText", "0"))
                identity = Identity(
                    username=sub_name,
                    full_name=community_meta.get("title") or f"r/{sub_name}",
                    user_id=sub_name,
                    profile_pic_url=community_meta.get("iconUrl"),
                    account_type="community",
                    external_url=f"https://www.reddit.com/r/{sub_name}/"
                )
                bio_stats = BioStats(
                    bio=community_meta.get("description", ""),
                    follower_count=sub_count,
                    following_count=0,
                    post_count=len(post_ids),
                    scraped_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
                )
                result_container["profile"] = UserProfile(identity=identity, bio_stats=bio_stats, posts=[])
                result_container["post_ids"] = post_ids[:self.max_posts]
                self.logger.info(f"Discovered {len(result_container['post_ids'])} post IDs for r/{sub_name}")

            except Exception as e:
                self.logger.error(f"Error during Reddit subreddit discovery for r/{sub_name}: {e}")
                result_container["error"] = str(e)

        try:
            with DynamicSession(**kwargs) as session:
                page = session.context.pages[0] if session.context.pages else session.context.new_page()
                page_action_callback(page)
        except Exception as ex_session:
            self.logger.warning(f"Session notice in Reddit discovery: {ex_session}")

        # If DOM discovery or in-page JSON API returned 0 posts (e.g. Cloudflare Turnstile "Prove your humanity"),
        # fetch via Reddit RSS feed
        if not result_container.get("post_ids"):
            try:
                self.logger.info(f"Checking Reddit RSS feed for r/{sub_name}...")
                rss_url = f"https://www.reddit.com/r/{sub_name}/new/.rss?limit=100"
                import httpx
                import xml.etree.ElementTree as ET
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
                    'Accept': 'application/atom+xml,application/xml,text/xml;q=0.9,*/*;q=0.8'
                }
                r = httpx.get(rss_url, headers=headers, follow_redirects=True, timeout=15)
                if r.status_code == 200:
                    clean_xml = re.sub(r'<!DOCTYPE[^>]*>', '', r.text, flags=re.IGNORECASE)
                    clean_xml = re.sub(r'<!ENTITY[^>]*>', '', clean_xml, flags=re.IGNORECASE)
                    root = ET.fromstring(clean_xml)
                    ns = {'atom': 'http://www.w3.org/2005/Atom'}
                    entries = root.findall('atom:entry', ns)
                    rss_ids = []
                    for e in entries:
                        id_el = e.find('atom:id', ns)
                        if id_el is not None and id_el.text:
                            raw_id = id_el.text.strip()
                            if raw_id.startswith('http'):
                                m = re.search(r'/comments/([a-zA-Z0-9_-]+)', raw_id)
                                clean_id = m.group(1) if m else raw_id.rstrip('/').split('/')[-1]
                            else:
                                clean_id = raw_id.replace('t3_', '').strip()
                            if clean_id and clean_id not in rss_ids:
                                rss_ids.append(clean_id)
                    if rss_ids:
                        result_container["post_ids"] = rss_ids[:self.max_posts]
                        if not result_container["profile"]:
                            identity = Identity(
                                username=f"r/{sub_name}",
                                full_name=f"r/{sub_name}",
                                user_id=sub_name,
                                profile_pic_url=None,
                                account_type="community",
                                external_url=f"https://www.reddit.com/r/{sub_name}/"
                            )
                            bio_stats = BioStats(
                                bio=f"Community r/{sub_name}",
                                follower_count=0,
                                following_count=0,
                                post_count=len(rss_ids),
                                scraped_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
                            )
                            result_container["profile"] = UserProfile(identity=identity, bio_stats=bio_stats, posts=[])
                        result_container["error"] = None
                        result_container["error_type"] = None
                        self.logger.info(f"Discovered {len(result_container['post_ids'])} post IDs from Reddit RSS for r/{sub_name}")
            except Exception as e_rss:
                self.logger.warning(f"Reddit RSS discovery note: {e_rss}")

        if result_container["error_type"] == "ProfileNotFoundError":
            raise ProfileNotFoundError(result_container["error"])
        elif result_container["error_type"] == "PrivateProfileError":
            raise PrivateProfileError(result_container["error"])
        elif result_container["error"] and not result_container["profile"]:
            raise RuntimeError(result_container["error"])

        return result_container["profile"], result_container["post_ids"]

    def scrape_post(self, target: str, post_id: str, page) -> Post:
        """Fetch details and nested comments for a single Reddit submission."""
        sub_name = self._clean_subreddit_name(target)
        post_id_clean = post_id.replace("t3_", "")
        post_url = f"https://www.reddit.com/r/{sub_name}/comments/{post_id_clean}/"
        self.logger.info(f"Scraping Reddit post: r/{sub_name}/{post_id_clean}")

        try:
            if f"/comments/{post_id_clean}" not in page.url:
                page.goto(post_url, wait_until="domcontentloaded", timeout=20000)
                try:
                    page.wait_for_load_state("domcontentloaded", timeout=4000)
                except Exception:
                    pass
                page.wait_for_timeout(random.randint(1000, 2000))
        except Exception as nav_err:
            self.logger.debug(f"Navigation to {post_url} note: {nav_err}")

        # Check if page is blocked by network security, Turnstile, or CAPTCHA
        is_blocked = safe_evaluate(page, """
            () => {
                const text = document.body ? document.body.innerText : '';
                return text.includes("blocked by network security") || 
                       text.includes("Whoa there, pardner!") ||
                       text.includes("Our CDN was unable to reach our servers") ||
                       text.includes("Prove your humanity") ||
                       window.location.href.includes("js_challenge=1") ||
                       window.location.href.includes("/login/?reason=lor2");
            }
        """)
        if is_blocked:
            self.logger.warning(f"Browser encountered security challenge/rate limit for post {post_id_clean}. Falling back to RSS feed stream...")
            rss_post = self._fetch_post_from_rss(sub_name, post_id_clean)
            if rss_post:
                self.logger.info(f"Successfully extracted post {post_id_clean} via RSS stream fallback.")
                return rss_post
            raise DetectionError(f"Reddit rate limit / security challenge detected for post {post_id_clean} ('blocked by network security').")

        # Fetch post details and comment tree via in-page JSON endpoint
        js_fetch_comments = """
        async (args) => {
            try {
                const [sub, pid, maxC] = args;
                const res = await fetch(`/r/${sub}/comments/${pid}.json?limit=${maxC}&depth=4`, {
                    headers: { 'Accept': 'application/json' }
                });
                if (res.status === 200) {
                    const data = await res.json();
                    return { status: 200, data };
                }
                return { status: res.status };
            } catch (e) {
                return { status: 500, error: e.toString() };
            }
        }
        """
        api_res = safe_evaluate(page, js_fetch_comments, [sub_name, post_id_clean, self.max_comments])
        
        post_data = {}
        comments_forest = []
        if api_res.get("status") == 200 and isinstance(api_res.get("data"), list):
            data_arr = api_res["data"]
            if len(data_arr) >= 1:
                posts_listing = data_arr[0].get("data", {}).get("children", [])
                if posts_listing:
                    post_data = posts_listing[0].get("data", {})
            if len(data_arr) >= 2:
                comments_forest = data_arr[1].get("data", {}).get("children", [])

        # Fallback to DOM extraction if in-page API was blocked
        if not post_data:
            self.logger.info(f"API fallback for post {post_id_clean}. Extracting from DOM...")
            dom_post = safe_evaluate(page, """
                () => {
                    const title = document.querySelector('h1, shreddit-post h1')?.innerText.trim() || '';
                    const body = document.querySelector('div[data-testid="post-content"] p, shreddit-post div[slot="text-body"]')?.innerText.trim() || '';
                    const author = document.querySelector('a[data-testid="post_author_link"], shreddit-post[author]')?.innerText.trim() || 'anonymous';
                    return { title, selftext: body, author };
                }
            """)
            post_data = dom_post or {}

        if not post_data or not post_data.get("title"):
            rss_post = self._fetch_post_from_rss(sub_name, post_id_clean)
            if rss_post:
                self.logger.info(f"Extracted post {post_id_clean} via RSS stream fallback.")
                return rss_post

        # 1. Parse Post Metadata
        title = post_data.get("title", "")
        selftext = post_data.get("selftext", "")
        full_caption = f"{title}\n\n{selftext}".strip() if selftext else title
        author = post_data.get("author", "anonymous")
        created_utc = post_data.get("created_utc")
        permalink = post_data.get("permalink", f"/r/{sub_name}/comments/{post_id_clean}/")

        # 2. Extract Media Items & URLs
        media_list = []
        urls = []
        original_post_url = None
        post_type = "text"

        # Check crosspost source
        crosspost_list = post_data.get("crosspost_parent_list", [])
        source_post_data = crosspost_list[0] if (crosspost_list and isinstance(crosspost_list, list)) else post_data
        if crosspost_list:
            original_post_url = f"https://www.reddit.com{source_post_data.get('permalink', '')}"

        # Native Reddit Video (v.redd.it)
        v_data = None
        if source_post_data.get("is_video"):
            v_data = (source_post_data.get("media") or source_post_data.get("secure_media") or {}).get("reddit_video", {})
        elif (source_post_data.get("preview") or {}).get("reddit_video_preview"):
            v_data = source_post_data["preview"]["reddit_video_preview"]

        if v_data:
            v_url = v_data.get("fallback_url") or v_data.get("hls_url") or v_data.get("dash_url") or ""
            if v_url:
                # Build rich video metadata including stream manifests and fallback URLs
                video_meta = {
                    "duration_sec": v_data.get("duration"),
                    "width": v_data.get("width"),
                    "height": v_data.get("height"),
                    "fallback_url": v_data.get("fallback_url"),
                    "hls_url": v_data.get("hls_url"),
                    "dash_url": v_data.get("dash_url"),
                    "scrubber_media_url": v_data.get("scrubber_media_url"),
                    "has_audio": v_data.get("has_audio", False)
                }

                # Check for preview images / video thumbnails
                preview_images = (source_post_data.get("preview") or {}).get("images", [])
                if preview_images:
                    p_img = preview_images[0].get("source", {}).get("url")
                    if p_img:
                        video_meta["thumbnail_url"] = p_img.replace("&amp;", "&")
                    # Check for mp4 variant preview
                    p_mp4 = preview_images[0].get("variants", {}).get("mp4", {}).get("source", {}).get("url")
                    if p_mp4:
                        video_meta["preview_mp4_url"] = p_mp4.replace("&amp;", "&")

                if "thumbnail_url" not in video_meta:
                    raw_thumb = source_post_data.get("thumbnail")
                    if raw_thumb and raw_thumb.startswith("http"):
                        video_meta["thumbnail_url"] = raw_thumb

                media_list.append(MediaItem(
                    media_index=0,
                    media_type="video",
                    media_url=v_url,
                    local_path=f"media/{post_id_clean}_0.mp4",
                    width=v_data.get("width"),
                    height=v_data.get("height"),
                    duration_sec=v_data.get("duration"),
                    video_info=video_meta
                ))
                post_type = "video"
        # Reddit Gallery (Carousel)
        elif source_post_data.get("is_gallery") and source_post_data.get("media_metadata"):
            m_meta = source_post_data.get("media_metadata", {})
            gallery_items = source_post_data.get("gallery_data", {}).get("items", [])
            ordered_ids = [item.get("media_id") for item in gallery_items if item.get("media_id")] if gallery_items else list(m_meta.keys())
            
            for idx, m_id in enumerate(ordered_ids):
                m_info = m_meta.get(m_id, {})
                if m_info.get("status") == "valid":
                    s_data = m_info.get("s", {})
                    img_url = s_data.get("u") or s_data.get("gif") or s_data.get("mp4")
                    if img_url:
                        clean_url = img_url.replace("&amp;", "&")
                        ext = get_file_extension(clean_url)
                        media_list.append(MediaItem(
                            media_index=idx,
                            media_type="photo" if not clean_url.endswith(".mp4") else "video",
                            media_url=clean_url,
                            local_path=f"media/{post_id_clean}_{idx}.{ext}",
                            width=s_data.get("x"),
                            height=s_data.get("y")
                        ))
            if media_list:
                post_type = "carousel"
        # Single Image (i.redd.it)
        elif source_post_data.get("url", "").endswith((".jpg", ".png", ".webp", ".gif")) or source_post_data.get("post_hint") == "image":
            img_url = source_post_data.get("url")
            if img_url:
                ext = get_file_extension(img_url)
                media_list.append(MediaItem(
                    media_index=0,
                    media_type="photo",
                    media_url=img_url,
                    local_path=f"media/{post_id_clean}_0.{ext}"
                ))
                post_type = "photo"

        # 3. Parse Nested Comment Tree (Supports Arbitrary Depth: Children, Grandchildren, etc.)
        def extract_nested_replies_recursive(reply_nodes: list, parent_username: str, acc: list, depth: int = 0):
            if depth > 10:
                return
            for child_node in reply_nodes:
                if not isinstance(child_node, dict) or child_node.get("kind") != "t1":
                    continue
                r_data = child_node.get("data", {})
                r_id = r_data.get("id")
                if not r_id:
                    continue
                author = r_data.get("author") or "[deleted]"
                body_text = r_data.get("body") or ""
                ups = int(r_data.get("ups") or 0)
                acc.append(Reply(
                    reply_id=str(r_id),
                    username=str(author),
                    text=str(body_text),
                    like_count=ups,
                    posted_at=format_iso_timestamp(r_data.get("created_utc")),
                    replied_to_user=parent_username
                ))
                nested_replies = r_data.get("replies")
                if isinstance(nested_replies, dict):
                    deep_children = nested_replies.get("data", {}).get("children", [])
                    if deep_children and isinstance(deep_children, list):
                        extract_nested_replies_recursive(deep_children, author, acc, depth + 1)

        parsed_comments = []
        for node in comments_forest[:self.max_comments]:
            if not isinstance(node, dict) or node.get("kind") != "t1":  # Skip "more" items
                continue
            c_data = node.get("data", {})
            c_id = c_data.get("id")
            if not c_id:
                continue

            # Nested replies (recursive for grandchildren, great-grandchildren, etc.)
            replies_list = []
            replies_obj = c_data.get("replies")
            if isinstance(replies_obj, dict):
                child_nodes = replies_obj.get("data", {}).get("children", [])
                if child_nodes and isinstance(child_nodes, list):
                    extract_nested_replies_recursive(child_nodes, c_data.get("author") or "[deleted]", replies_list, 0)

            parsed_comments.append(Comment(
                comment_id=str(c_id),
                username=str(c_data.get("author") or "[deleted]"),
                text=str(c_data.get("body") or ""),
                like_count=int(c_data.get("ups") or 0),
                reply_count=len(replies_list),
                posted_at=format_iso_timestamp(c_data.get("created_utc")),
                replies=replies_list
            ))

        # Fallback to RSS extraction only if in-page API returned completely empty post metadata
        if not title and not post_data.get("title"):
            try:
                import httpx
                import html
                import xml.etree.ElementTree as ET
                rss_post_url = f"https://www.reddit.com/r/{sub_name}/comments/{post_id_clean}/.rss?limit=500"
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
                    'Accept': 'application/atom+xml,application/xml,text/xml;q=0.9,*/*;q=0.8'
                }
                r_post = httpx.get(rss_post_url, headers=headers, follow_redirects=True, timeout=15)
                if r_post.status_code == 200:
                    clean_xml = re.sub(r'<!DOCTYPE[^>]*>', '', r_post.text, flags=re.IGNORECASE)
                    clean_xml = re.sub(r'<!ENTITY[^>]*>', '', clean_xml, flags=re.IGNORECASE)
                    root = ET.fromstring(clean_xml)
                    ns = {'atom': 'http://www.w3.org/2005/Atom'}
                    entries = root.findall('atom:entry', ns)
                    for idx, e in enumerate(entries):
                        author_node = e.find('atom:author/atom:name', ns)
                        content_node = e.find('atom:content', ns)
                        published_node = e.find('atom:published', ns)
                        title_node = e.find('atom:title', ns)
                        id_node = e.find('atom:id', ns)
                        
                        raw_author = author_node.text if author_node is not None else 'anonymous'
                        clean_author = raw_author.replace('/u/', '').strip()
                        pub_date = published_node.text if published_node is not None else None
                        raw_content = content_node.text if (content_node is not None and content_node.text) else ''
                        if id_node is not None and id_node.text:
                            raw_cid = id_node.text.strip()
                            if raw_cid.startswith('http'):
                                parts = [p for p in raw_cid.rstrip('/').split('/') if p]
                                cid = parts[-1] if parts else str(idx)
                            else:
                                cid = raw_cid.replace('t1_', '').replace('t3_', '').strip()
                        else:
                            cid = str(idx)
                        
                        clean_text = re.sub(r'<[^>]+>', ' ', html.unescape(raw_content)).strip()
                        clean_text = re.sub(r'\s+', ' ', clean_text)
                        
                        if idx == 0:
                            if not title:
                                title = title_node.text if title_node is not None else ''
                            if not selftext:
                                selftext = clean_text
                            if author in ('anonymous', '[deleted]', ''):
                                author = clean_author
                            if not created_utc and pub_date:
                                created_utc = pub_date
                            # Extract external link URL [link]
                            link_match = re.search(r'<a\s+href=["\']([^"\']+)["\']>\s*\[link\]\s*</a>', raw_content, re.I)
                            if link_match:
                                l_url = link_match.group(1)
                                if l_url not in urls and not l_url.startswith("https://www.reddit.com/r/"):
                                    urls.append(l_url)
                                    if not original_post_url:
                                        original_post_url = l_url
                            # Extract thumbnail / image links
                            thumb_match = re.search(r'<img\s+src=["\']([^"\']+)["\']', raw_content, re.I)
                            if thumb_match and not media_list:
                                t_url = html.unescape(thumb_match.group(1))
                                ext = get_file_extension(t_url)
                                media_list.append(MediaItem(
                                    media_index=0,
                                    media_type="photo",
                                    media_url=t_url,
                                    local_path=f"media/{post_id_clean}_0.{ext}"
                                ))
                            img_matches = re.findall(r'href=["\'](https?://[^\s"\']+\.(?:jpg|jpeg|png|gif|webp|mp4))["\']', raw_content, re.I)
                            for m_idx, m_url in enumerate(img_matches):
                                if not any(m.media_url == m_url for m in media_list):
                                    ext = get_file_extension(m_url)
                                    media_list.append(MediaItem(
                                        media_index=len(media_list),
                                        media_type="photo" if not m_url.endswith(".mp4") else "video",
                                        media_url=m_url,
                                        local_path=f"media/{post_id_clean}_{len(media_list)}.{ext}"
                                    ))
                        else:
                            if len(parsed_comments) >= self.max_comments:
                                break
                            if not clean_text or clean_text in ('[deleted]', '[removed]'):
                                continue
                            parsed_comments.append(Comment(
                                comment_id=cid,
                                user_id=clean_author,
                                username=clean_author,
                                text=clean_text,
                                like_count=0,
                                posted_at=format_iso_timestamp(pub_date),
                                replies=[]
                            ))
                    full_caption = f"{title}\n\n{selftext}".strip() if selftext else title
            except Exception as e_rss_post:
                self.logger.warning(f"Reddit RSS post fallback note for {post_id_clean}: {e_rss_post}")

        # Extract URLs from caption and post data
        ext_url = post_data.get("url_overridden_by_dest") or post_data.get("url")
        if ext_url and not ext_url.startswith("https://www.reddit.com/r/") and not ext_url.startswith("https://reddit.com/r/"):
            if not ext_url.endswith((".jpg", ".jpeg", ".png", ".gif", ".webp", ".mp4")):
                if ext_url not in urls:
                    urls.append(ext_url)
                if not original_post_url:
                    original_post_url = ext_url

        caption_urls = re.findall(r'https?://[^\s<>"\']+', full_caption)
        for u in caption_urls:
            if u not in urls and not u.startswith("https://www.reddit.com/r/"):
                urls.append(u)

        if urls and post_type == "text":
            post_type = "link"

        formatted_urls = [{"url": u, "expanded_url": u, "display_url": u} for u in urls]

        hashtags = re.findall(r"#(\w+)", full_caption)
        mentions = re.findall(r"u/(\w+)", full_caption)

        # Extract flair-based or subreddit location if present
        loc_data = None
        flair_str = post_data.get("author_flair_text") or post_data.get("link_flair_text")
        if flair_str and isinstance(flair_str, str):
            clean_flair = flair_str.strip("[]() ")
            if 1 < len(clean_flair) < 40:
                loc_data = LocationData(name=clean_flair, city=clean_flair)

        post_obj = Post(
            post_id=post_id_clean,
            post_url=f"https://www.reddit.com{permalink}",
            post_type=post_type,
            caption=full_caption,
            hashtags=hashtags,
            mentions=mentions,
            urls=formatted_urls,
            original_post_url=original_post_url,
            posted_at=format_iso_timestamp(created_utc),
            engagement=Engagement(
                like_count=post_data.get("ups", 0),
                comment_count=post_data.get("num_comments", len(parsed_comments)),
                share_count=post_data.get("num_crossposts", 0),
                view_count=post_data.get("view_count")
            ),
            media=media_list,
            location=loc_data,
            comments=parsed_comments
        )

        return post_obj

    def _fetch_post_from_rss(self, sub_name: str, post_id_clean: str) -> Optional[Post]:
        """Extract post metadata and media from Reddit RSS feed as stealth fallback when browser is challenged."""
        import httpx
        import xml.etree.ElementTree as ET
        import html
        rss_url = f"https://www.reddit.com/r/{sub_name}/comments/{post_id_clean}/.rss"
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
            'Accept': 'application/atom+xml,application/xml,text/xml;q=0.9,*/*;q=0.8',
        }
        try:
            r = httpx.get(rss_url, headers=headers, follow_redirects=True, timeout=12)
            if r.status_code == 200 and r.text:
                clean_xml = re.sub(r'<!DOCTYPE[^>]*>', '', r.text, flags=re.IGNORECASE)
                clean_xml = re.sub(r'<!ENTITY[^>]*>', '', clean_xml, flags=re.IGNORECASE)
                root = ET.fromstring(clean_xml)
                ns = {'atom': 'http://www.w3.org/2005/Atom'}
                entry = root.find('atom:entry', ns)
                if entry is not None:
                    t_el = entry.find('atom:title', ns)
                    title = (t_el.text or '').strip() if t_el is not None else ''

                    a_el = entry.find('atom:author/atom:name', ns)
                    author_raw = (a_el.text or '').strip() if a_el is not None else ''
                    author = author_raw.replace('/u/', '').strip() or 'anonymous'

                    pub_el = entry.find('atom:published', ns)
                    pub_text = pub_el.text if pub_el is not None else None
                    posted_at = format_iso_timestamp(pub_text)

                    content_el = entry.find('atom:content', ns)
                    raw_content = content_el.text or '' if content_el is not None else ''
                    clean_content = html.unescape(raw_content)

                    # Extract media links
                    media_list = []
                    # 1. Image links (i.redd.it or common extensions)
                    img_matches = re.findall(r'href=["\'](https?://i\.redd\.it/[^\s"\']+)["\']', clean_content)
                    if not img_matches:
                        img_matches = re.findall(r'href=["\'](https?://[^\s"\']+\.(?:jpg|jpeg|png|webp|gif))["\']', clean_content)
                    # 2. Video links (v.redd.it)
                    video_matches = re.findall(r'href=["\'](https?://v\.redd\.it/[^\s"\']+)["\']', clean_content)

                    post_type = "text"
                    if video_matches:
                        v_base = video_matches[0].rstrip('/')
                        media_list.append(MediaItem(
                            media_index=0,
                            media_type="video",
                            media_url=f"{v_base}/DASH_720.mp4?source=fallback",
                            local_path=f"media/{post_id_clean}_0.mp4",
                            video_info={
                                "hls_url": f"{v_base}/HLSPlaylist.m3u8",
                                "dash_url": f"{v_base}/DASHPlaylist.mpd",
                                "fallback_url": f"{v_base}/DASH_720.mp4?source=fallback"
                            }
                        ))
                        post_type = "video"
                    elif img_matches:
                        for idx, img_u in enumerate(img_matches):
                            ext = get_file_extension(img_u)
                            media_list.append(MediaItem(
                                media_index=idx,
                                media_type="photo",
                                media_url=img_u,
                                local_path=f"media/{post_id_clean}_{idx}.{ext}"
                            ))
                        post_type = "carousel" if len(media_list) > 1 else "photo"

                    # Extract clean caption text
                    text_content = re.sub(r'<[^>]+>', ' ', clean_content).strip()
                    text_content = re.sub(r'submitted by.*', '', text_content, flags=re.IGNORECASE).strip()
                    full_caption = f"{title}\n\n{text_content}".strip() if text_content else title

                    hashtags = re.findall(r'#(\w+)', full_caption)
                    mentions = re.findall(r'u/(\w+)', full_caption)

                    return Post(
                        post_id=post_id_clean,
                        post_url=f"https://www.reddit.com/r/{sub_name}/comments/{post_id_clean}/",
                        post_type=post_type,
                        caption=full_caption,
                        posted_at=posted_at,
                        engagement=Engagement(like_count=0, comment_count=0, share_count=0),
                        media=media_list,
                        hashtags=hashtags,
                        mentions=mentions,
                        comments=[]
                    )
        except Exception as e_rss:
            self.logger.debug(f"RSS fallback for post {post_id_clean} note: {e_rss}")
        return None
