import re
import os
import random
import logging
from datetime import datetime, timezone
from typing import List, Dict, Any
from models.profile import UserProfile, Identity, BioStats
from models.post import Post, Engagement, MediaItem, Liker, LocationData
from models.comment import Comment, Reply
from models.story import StoryItem, HighlightAlbum
from models.network import UserNetworkItem
from scrapers.base import BaseScraper, ProfileNotFoundError, PrivateProfileError, DetectionError
from scrapling.fetchers import DynamicFetcher
from scrapling.engines.toolbelt.custom import Response
from utils.media import get_file_extension

def check_instagram_block(response: Response) -> bool:
    """Check if the response indicates an Instagram login wall or block page."""
    if response.status in (401, 403, 429):
        return True
    if "/accounts/login" in response.url:
        return True
    try:
        data = response.json()
        if data and data.get("status") == "fail":
            return True
        if data and "checkpoint" in data.get("message", "").lower():
            return True
    except Exception:
        pass
    if response.text and ("Please wait a few minutes" in response.text or "challenge" in response.url):
        return True
    return False

def shortcode_to_media_id(shortcode: str) -> str:
    """Convert Instagram shortcode to numeric media ID."""
    alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_'
    media_id = 0
    for char in shortcode:
        try:
            media_id = (media_id * 64) + alphabet.index(char)
        except ValueError:
            pass
    return str(media_id)

def parse_count_str(val_str: str) -> int:
    """Parse count string like '23M', '1.5K', '760' into an integer."""
    if not val_str:
        return 0
    val_clean = str(val_str).replace(',', '').strip().upper()
    try:
        if 'M' in val_clean:
            return int(float(val_clean.replace('M', '')) * 1_000_000)
        elif 'K' in val_clean:
            return int(float(val_clean.replace('K', '')) * 1_000)
        elif 'B' in val_clean:
            return int(float(val_clean.replace('B', '')) * 1_000_000_000)
        return int(float(val_clean))
    except Exception:
        return 0

def format_iso_timestamp(ts: Any) -> str:
    """Format Unix timestamp or date string as ISO 8601 string (e.g. 2025-05-12T00:00:00Z)."""
    if not ts:
        return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    try:
        t_val = float(ts)
        return datetime.fromtimestamp(t_val, tz=timezone.utc).isoformat().replace("+00:00", "Z")
    except Exception:
        pass

    if isinstance(ts, str):
        for fmt in ("%b %d, %Y", "%B %d, %Y", "%d %b %Y", "%d %B %Y", "%Y-%m-%d", "%Y-%m-%dT%H:%M:%SZ"):
            try:
                dt = datetime.strptime(ts.strip(), fmt)
                dt = dt.replace(tzinfo=timezone.utc)
                return dt.isoformat().replace("+00:00", "Z")
            except Exception:
                continue

    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

def extract_comment_media(comment_data: dict, item_id: str) -> Dict[str, Any]:
    """Extract image comment and GIF/sticker URLs from an Instagram comment or reply API object."""
    result = {
        "media_url": None,
        "media_local_path": None,
        "gif_url": None,
        "gif_local_path": None,
    }
    
    # Recursive function to find nested keys
    def _find_key(data, target_key):
        if isinstance(data, dict):
            if target_key in data and data[target_key]:
                return data[target_key]
            for k, v in data.items():
                if k in ("user", "owner"):
                    continue # Skip profile pics and user objects
                found = _find_key(v, target_key)
                if found:
                    return found
        elif isinstance(data, list):
            for item in data:
                found = _find_key(item, target_key)
                if found:
                    return found
        return None

    # 1. Image comment
    comment_media = _find_key(comment_data, "media") or _find_key(comment_data, "image_versions2")
    if not comment_media:
        attachment = _find_key(comment_data, "attachment")
        if attachment and isinstance(attachment, dict):
            comment_media = attachment.get("media") or attachment

    if isinstance(comment_media, dict):
        img_versions = comment_media.get("image_versions2", {}).get("candidates", [])
        if not img_versions and "candidates" in comment_media:
            img_versions = comment_media["candidates"]
        
        if img_versions and isinstance(img_versions, list):
            result["media_url"] = img_versions[0].get("url")
        elif comment_media.get("media_url"):
            result["media_url"] = comment_media["media_url"]
        elif comment_media.get("url"):
            result["media_url"] = comment_media["url"]

    if result["media_url"]:
        ext = "jpg"
        url_lower = result["media_url"].lower().split("?")[0]
        if ".png" in url_lower: ext = "png"
        elif ".webp" in url_lower: ext = "webp"
        result["media_local_path"] = f"comment_media/{item_id}_image.{ext}"
    
    # 2. GIF / animated sticker
    animated = _find_key(comment_data, "animated_media")
    if isinstance(animated, dict):
        gif_images = animated.get("images", {})
        gif_data = gif_images.get("fixed_height") or gif_images.get("original") or {}
        gif_url = gif_data.get("url")
        if not gif_url:
            gif_url = animated.get("url")
        if gif_url:
            result["gif_url"] = gif_url
            ext = "gif"
            if ".mp4" in gif_url.lower(): ext = "mp4"
            elif ".webp" in gif_url.lower(): ext = "webp"
            result["gif_local_path"] = f"comment_media/{item_id}_gif.{ext}"

    # 3. Fallback: Search all string values for .gif or .jpg if still not found
    if not result["media_url"] and not result["gif_url"]:
        def _find_any_url(data):
            urls = []
            if isinstance(data, dict):
                for k, v in data.items():
                    if k in ("user", "owner", "profile_pic_url", "profile_pic_url_hd"):
                        continue
                    urls.extend(_find_any_url(v))
            elif isinstance(data, list):
                for item in data:
                    urls.extend(_find_any_url(item))
            elif isinstance(data, str) and data.startswith("http"):
                urls.append(data)
            return urls
        
        all_urls = _find_any_url(comment_data)
        for u in all_urls:
            ul = u.lower()
            # If it's explicitly a GIF or from giphy
            if ".gif" in ul or "giphy" in ul or "animated" in ul:
                if not result["gif_url"]:
                    result["gif_url"] = u
                    ext = "mp4" if ".mp4" in ul else "gif"
                    result["gif_local_path"] = f"comment_media/{item_id}_gif.{ext}"
            elif "scontent" in ul and (".jpg" in ul or ".png" in ul):
                # Standard Instagram media CDN
                if not result["media_url"]:
                    result["media_url"] = u
                    result["media_local_path"] = f"comment_media/{item_id}_image.jpg"

    return result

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

class InstagramScraper(BaseScraper):
    def __init__(self, cookies_file: str = None, max_posts: int = 12, max_comments: int = 10, download_media: bool = True, output_dir: str = "./output"):
        super().__init__("instagram", cookies_file, max_posts, max_comments, download_media, output_dir)

    def scrape_profile(self, username: str) -> Dict[str, Any]:
        """Scrape Instagram profile data and posts using a persistent browser session."""
        self.stats["attempted"] += 1
        
        from scrapling.engines._browsers._controllers import DynamicSession
        kwargs = self.get_fetcher_kwargs()
        
        username_clean = username.strip()
        if username_clean.startswith("http://") or username_clean.startswith("https://"):
            from urllib.parse import urlparse
            parts = [p for p in urlparse(username_clean).path.strip("/").split("/") if p]
            if parts:
                username_clean = parts[0]
        username_clean = username_clean.lstrip("@").strip()
        
        profile_url = f"https://www.instagram.com/{username_clean}/"
        self.logger.info(f"Scraping Instagram profile: {username_clean}")
        
        # Result containers
        result_container = {
            "profile": None,
            "posts": [],
            "error": None,
            "error_type": None
        }
        
        def page_action_callback(page):
            # Wait for content to stabilize
            time_delay = random.uniform(2.0, 4.0)
            page.wait_for_timeout(int(time_delay * 1000))
            
            # Fetch profile metadata via web_profile_info from the page context
            self.logger.info("Executing API fetch for profile info in the page context...")
            
            js_profile_script = """
            async (uname) => {
                try {
                    const csrfToken = document.cookie.match(/csrftoken=([^;]+)/)?.[1] || "";
                    const headers = {
                        'x-ig-app-id': '936619743392459',
                        'x-csrftoken': csrfToken,
                        'x-requested-with': 'XMLHttpRequest'
                    };
                    const res = await fetch(`/api/v1/users/web_profile_info/?username=${uname}`, { headers });
                    const text = await res.text();
                    if (res.status === 200 && text && text.trim().startsWith('{')) {
                        const json_data = JSON.parse(text);
                        if (json_data && json_data.data && json_data.data.user) {
                            return { "status": 200, "data": json_data };
                        }
                    }
                    const gqlUrl = `/graphql/query/?query_hash=b373ea23883b85ee0061318f6f277b39&variables=${encodeURIComponent(JSON.stringify({username: uname}))}`;
                    const gqlRes = await fetch(gqlUrl, { headers });
                    const gqlText = await gqlRes.text();
                    if (gqlRes.status === 200 && gqlText && gqlText.trim().startsWith('{')) {
                        const gqlJson = JSON.parse(gqlText);
                        if (gqlJson && gqlJson.data && gqlJson.data.user) {
                            return { "status": 200, "data": gqlJson };
                        }
                    }
                    return { "status": res.status, "error": text.slice(0, 300) };
                } catch (e) {
                    return { "status": 500, "error": e.toString() };
                }
            }
            """
            
            api_res = safe_evaluate(page, js_profile_script, username)
            data = api_res.get("data") if (isinstance(api_res, dict) and api_res.get("status") == 200) else None
            user_data = data.get("data", {}).get("user") if data else None
            
            if not user_data:
                self.logger.info("Executing DOM page metadata fallback for profile info...")
                meta_desc = ""
                meta_img = ""
                try:
                    desc_loc = page.locator('meta[property="og:description"], meta[name="description"]')
                    if desc_loc.count() > 0:
                        meta_desc = desc_loc.first.get_attribute("content") or ""
                    img_loc = page.locator('meta[property="og:image"]')
                    if img_loc.count() > 0:
                        meta_img = img_loc.first.get_attribute("content") or ""
                except Exception as ex:
                    self.logger.debug(f"Error reading meta tags: {ex}")

                followers_count = 0
                following_count = 0
                post_count = 0
                full_name = username

                if meta_desc:
                    f_match = re.search(r'([\d\.\,KMkmbB]+)\s+Followers', meta_desc)
                    if f_match: followers_count = parse_count_str(f_match.group(1))
                    
                    fw_match = re.search(r'([\d\.\,KMkmbB]+)\s+Following', meta_desc)
                    if fw_match: following_count = parse_count_str(fw_match.group(1))

                    p_match = re.search(r'([\d\.\,KMkmbB]+)\s+Posts', meta_desc)
                    if p_match: post_count = parse_count_str(p_match.group(1))

                    n_match = re.search(r'from\s+(.*?)\s+\(@', meta_desc)
                    if n_match: full_name = n_match.group(1)

                resolved_uid = "0"
                try:
                    js_resolve = """
                    (uname) => {
                        const metaOwner = document.querySelector('meta[property="instapp:owner_user_id"]')?.getAttribute('content');
                        if (metaOwner && /^\\d+$/.test(metaOwner)) return metaOwner;
                        const html = document.documentElement.innerHTML;
                        const m = html.match(/"instapp:owner_user_id"\\s+content="(\\d+)"/i) ||
                                  html.match(/"owner":{"id":"(\\d+)"/i) ||
                                  html.match(/"user_id":"(\\d+)"/i) ||
                                  html.match(/"profilePage_(\\d+)"/i) ||
                                  html.match(new RegExp(`"id":"(\\\\d+)","username":"${uname}"`, "i"));
                        if (m && m[1]) return m[1];
                        return "0";
                    }
                    """
                    resolved_uid = str(safe_evaluate(page, js_resolve, username) or "0")
                except Exception:
                    pass

                user_data = {
                    "username": username,
                    "full_name": full_name,
                    "id": resolved_uid,
                    "profile_pic_url_hd": meta_img,
                    "is_verified": False,
                    "is_private": False,
                    "edge_followed_by": {"count": followers_count},
                    "edge_follow": {"count": following_count},
                    "edge_owner_to_timeline_media": {"count": post_count, "edges": []}
                }
            
            # Profile parsing
            is_private = user_data.get("is_private", False)
            followers_count = user_data.get("edge_followed_by", {}).get("count", 0)
            following_count = user_data.get("edge_follow", {}).get("count", 0)
            post_count = user_data.get("edge_owner_to_timeline_media", {}).get("count", 0)
            
            # Account type determination
            account_type = "personal"
            if user_data.get("is_business_account"):
                account_type = "business"
            elif user_data.get("is_professional_account"):
                account_type = "creator"
                
            profile_pic_url = user_data.get("profile_pic_url_hd")
            profile_photo_ext = "jpg"
            if profile_pic_url:
                from utils.media import get_file_extension
                profile_photo_ext = get_file_extension(profile_pic_url)
                
            # Extract business location/address if available
            prof_location = None
            biz_addr = user_data.get("business_address_json")
            if biz_addr:
                try:
                    if isinstance(biz_addr, str):
                        import json as j_mod
                        biz_dict = j_mod.loads(biz_addr)
                    else:
                        biz_dict = biz_addr
                    city_n = biz_dict.get("city_name")
                    st_n = biz_dict.get("street_address")
                    prof_location = f"{st_n}, {city_n}" if (st_n and city_n) else (city_n or st_n)
                except Exception:
                    pass

            identity = Identity(
                username=user_data.get("username", username),
                full_name=user_data.get("full_name"),
                user_id=str(user_data.get("id", "0")),
                profile_pic_url=profile_pic_url,
                profile_pic_local=f"profile_photo.{profile_photo_ext}",
                is_verified=user_data.get("is_verified", False),
                account_type=account_type,
                external_url=user_data.get("external_url"),
                location=prof_location
            )
            
            bio_stats = BioStats(
                bio=user_data.get("biography"),
                follower_count=followers_count,
                following_count=following_count,
                post_count=post_count,
                is_private=is_private,
                is_business=user_data.get("is_business_account", False),
                category=user_data.get("category_name"),
                scraped_at=format_iso_timestamp(None)
            )
            
            profile = UserProfile(
                identity=identity,
                bio_stats=bio_stats,
                posts=[]
            )
            
            # Check if profile is private and cannot be scraped
            if is_private and not user_data.get("followed_by_viewer", False):
                timeline_posts = user_data.get("edge_owner_to_timeline_media", {}).get("edges", [])
                if not timeline_posts and post_count > 0:
                    result_container["error"] = f"Instagram account '{username}' is private."
                    result_container["error_type"] = "PrivateProfileError"
                    return
            
            result_container["profile"] = profile
            
            # Step 3: Parse timeline posts
            timeline_edges = user_data.get("edge_owner_to_timeline_media", {}).get("edges", [])
            self.logger.info(f"Found {len(timeline_edges)} posts in initial timeline response.")
            
            # If timeline edges is empty but post_count > 0, try to scrape post links from DOM
            posts_to_process = []
            if not timeline_edges:
                self.logger.info("Timeline edges empty in API response. Scanning page DOM for posts...")
                
                # Keep scrolling until we have enough shortcodes or no new ones appear
                unique_shortcodes = []
                no_new_rounds = 0  # track consecutive rounds with no new shortcodes
                max_no_new_rounds = 3  # stop after 3 rounds with no new posts
                max_scroll_rounds = 40  # safety cap to prevent infinite scrolling
                
                for scroll_round in range(max_scroll_rounds):
                    # Scroll down with randomized behavior
                    scroll_distance = random.randint(800, 1500)
                    page.evaluate(f"window.scrollBy(0, {scroll_distance})")
                    page.wait_for_timeout(random.randint(1500, 3000))
                    
                    # Collect shortcodes from current DOM state
                    links_loc = page.locator('a[href*="/p/"], a[href*="/reel/"]')
                    prev_count = len(unique_shortcodes)
                    for l_idx in range(links_loc.count()):
                        href = links_loc.nth(l_idx).get_attribute("href")
                        if href:
                            parts = [p for p in href.split('/') if p]
                            if parts:
                                sc = parts[-1]
                                if sc not in unique_shortcodes:
                                    unique_shortcodes.append(sc)
                    
                    new_found = len(unique_shortcodes) - prev_count
                    self.logger.info(
                        f"Scroll round {scroll_round + 1}: found {new_found} new shortcodes "
                        f"(total: {len(unique_shortcodes)}, target: {self.max_posts})"
                    )
                    
                    # Check if we have enough
                    if len(unique_shortcodes) >= self.max_posts:
                        self.logger.info(f"Reached target of {self.max_posts} shortcodes.")
                        break
                    
                    # Track stalled scrolls
                    if new_found == 0:
                        no_new_rounds += 1
                        if no_new_rounds >= max_no_new_rounds:
                            self.logger.info(
                                f"No new posts found for {max_no_new_rounds} consecutive rounds. "
                                f"Stopping scroll at {len(unique_shortcodes)} shortcodes."
                            )
                            break
                    else:
                        no_new_rounds = 0
                
                self.logger.info(f"DOM scan found {len(unique_shortcodes)} total post shortcodes.")
                
                # Fetch details for found shortcodes using the media info API
                js_post_info_script = """
                async (mediaId) => {
                    try {
                        const res = await fetch(`/api/v1/media/${mediaId}/info/`, {
                            headers: {
                                'x-ig-app-id': '936619743392459'
                            }
                        });
                        const text = await res.text();
                        if (res.status === 200 && text && text.trim().startsWith('{')) {
                            return { "status": 200, "data": JSON.parse(text) };
                        }
                        return { "status": res.status, "error": text.slice(0, 300) };
                    } catch (e) {
                        return { "status": 500, "error": e.toString() };
                    }
                }
                """
                
                for sc in unique_shortcodes[:self.max_posts]:
                    media_id = shortcode_to_media_id(sc)
                    self.logger.info(f"Fetching info for post {sc} (ID: {media_id}) via media info API...")
                    
                    info_res = page.evaluate(js_post_info_script, media_id)
                    if info_res.get("status") == 200:
                        items = info_res.get("data", {}).get("items", [])
                        if items:
                            posts_to_process.append({"node": items[0]})
                    else:
                        self.logger.warning(f"Failed to fetch info for post {sc}: {info_res}")
                        posts_to_process.append({"node": {"id": media_id, "shortcode": sc}})
                        
                    page.wait_for_timeout(random.randint(1000, 2000))
            else:
                posts_to_process = timeline_edges[:self.max_posts]
                
            # Step 4: Extract post details and comments
            for index, edge in enumerate(posts_to_process):
                node = edge.get("node", {})
                post_id = node.get("id")
                shortcode = node.get("shortcode")
                if not shortcode and node.get("code"):
                    shortcode = node.get("code")
                if not shortcode:
                    continue
                    
                post_url = f"https://www.instagram.com/p/{shortcode}/"
                
                caption = ""
                caption_edges = node.get("edge_media_to_caption", {}).get("edges", [])
                if caption_edges:
                    caption = caption_edges[0].get("node", {}).get("text", "")
                elif node.get("caption"):
                    caption = node.get("caption", {}).get("text", "")
                    
                # Extract hashtags & mentions
                hashtags = re.findall(r"#(\w+)", caption)
                mentions = re.findall(r"@(\w+)", caption)
                
                # Determine post type
                typename = node.get("__typename", "GraphImage")
                post_type = "photo"
                media_type = node.get("media_type")
                if media_type == 2 or typename == "GraphVideo":
                    post_type = "video"
                elif media_type == 8 or typename == "GraphSidecar":
                    post_type = "carousel"
                    
                if "reel" in post_url or node.get("is_reel_media"):
                    post_type = "reel"
                    
                # Media URLs
                media_urls = []
                if post_type == "carousel":
                    sidecar_edges = node.get("edge_sidecar_to_children", {}).get("edges", [])
                    carousel_media = node.get("carousel_media", [])
                    
                    if sidecar_edges:
                        for sidecar_edge in sidecar_edges:
                            child = sidecar_edge.get("node", {})
                            if child.get("video_url"):
                                media_urls.append(child["video_url"])
                            else:
                                media_urls.append(child.get("display_url"))
                    elif carousel_media:
                        for item in carousel_media:
                            v_versions = item.get("video_versions", [])
                            if v_versions:
                                media_urls.append(v_versions[0].get("url"))
                            else:
                                i_versions = item.get("image_versions2", {}).get("candidates", [])
                                if i_versions:
                                    media_urls.append(i_versions[0].get("url"))
                else:
                    v_versions = node.get("video_versions", [])
                    i_versions = node.get("image_versions2", {}).get("candidates", [])
                    
                    if node.get("video_url"):
                        media_urls.append(node["video_url"])
                    elif v_versions:
                        media_urls.append(v_versions[0].get("url"))
                    elif i_versions:
                        media_urls.append(i_versions[0].get("url"))
                    else:
                        media_urls.append(node.get("display_url"))
                        
                media_urls = [m for m in media_urls if m]
                
                # Construct MediaItem list
                media_list = []
                for m_idx, m_url in enumerate(media_urls):
                    m_item_type = "video" if (".mp4" in m_url.lower() or post_type in ("video", "reel")) else "image"
                    ext = get_file_extension(m_url)
                    media_list.append(MediaItem(
                        media_index=m_idx,
                        media_type=m_item_type,
                        media_url=m_url,
                        local_path=f"media/{post_id}_{m_idx}.{ext}",
                        width=node.get("original_width"),
                        height=node.get("original_height"),
                        duration_sec=node.get("video_duration") if m_item_type == "video" else None
                    ))
                
                # Fetch post likers via API
                self.logger.info(f"Fetching likers for post {shortcode} (ID: {post_id})...")
                js_likers_script = """
                async (mediaId) => {
                    try {
                        const csrfToken = document.cookie.match(/csrftoken=([^;]+)/)?.[1] || "";
                        const res = await fetch(`/api/v1/media/${mediaId}/likers/`, {
                            headers: {
                                'x-ig-app-id': '936619743392459',
                                'x-csrftoken': csrfToken
                            }
                        });
                        const text = await res.text();
                        if (res.status === 200 && text && (text.trim().startsWith('{') || text.trim().startsWith('['))) {
                            return { "status": 200, "data": JSON.parse(text) };
                        }
                        return { "status": res.status, "error": text.slice(0, 300) };
                    } catch (e) {
                        return { "status": 500, "error": e.toString() };
                    }
                }
                """
                
                likers_list = []
                likers_res = page.evaluate(js_likers_script, post_id)
                if likers_res.get("status") == 200:
                    likers_data = likers_res.get("data", {}).get("users", [])
                    self.logger.info(f"  Retrieved {len(likers_data)} likers for post {shortcode}")
                    for liker in likers_data:
                        likers_list.append(Liker(
                            username=liker.get("username"),
                            full_name=liker.get("full_name"),
                            user_id=str(liker.get("pk", "0")),
                            profile_pic_url=liker.get("profile_pic_url")
                        ))
                else:
                    self.logger.warning(f"  Failed to fetch likers for post {shortcode}: {likers_res}")
                
                # Small randomized delay between requests to avoid rate limiting
                page.wait_for_timeout(random.randint(500, 1500))

                # Fetch comments from the page context for this post (with pagination)
                self.logger.info(f"Fetching comments for post {shortcode} (ID: {post_id})...")
                comments_list = []
                
                # JS script to fetch comments with optional pagination cursor
                js_comments_script = """
                async (args) => {
                    try {
                        const [postId, cursor] = args;
                        let url = `/api/v1/media/${postId}/comments/`;
                        if (cursor) {
                            url += `?min_id=${cursor}`;
                        }
                        const res = await fetch(url, {
                            headers: {
                                'x-ig-app-id': '936619743392459'
                            }
                        });
                        const text = await res.text();
                        if (res.status === 200 && text && (text.trim().startsWith('{') || text.trim().startsWith('['))) {
                            return { "status": 200, "data": JSON.parse(text) };
                        }
                        return { "status": res.status, "error": text.slice(0, 300) };
                    } catch (e) {
                        return { "status": 500, "error": e.toString() };
                    }
                }
                """
                
                # Paginate through comments until we have enough
                all_comments_data = []
                next_cursor = None
                max_comment_pages = 10  # safety cap to prevent infinite pagination
                
                for comment_page in range(max_comment_pages):
                    comments_res = page.evaluate(js_comments_script, [post_id, next_cursor])
                    
                    if comments_res.get("status") != 200:
                        self.logger.warning(f"Failed to fetch comments page {comment_page + 1} for {shortcode}: {comments_res}")
                        break
                    
                    page_data = comments_res.get("data", {})
                    page_comments = page_data.get("comments", [])
                    all_comments_data.extend(page_comments)
                    
                    self.logger.info(
                        f"Comments page {comment_page + 1}: got {len(page_comments)} comments "
                        f"(total: {len(all_comments_data)}, target: {self.max_comments})"
                    )
                    
                    # Check if we have enough
                    if len(all_comments_data) >= self.max_comments:
                        break
                    
                    # Check for next page cursor
                    next_cursor = page_data.get("next_min_id")
                    if not next_cursor:
                        self.logger.info(f"No more comment pages for post {shortcode}")
                        break
                    
                    # Small delay between pagination requests
                    page.wait_for_timeout(random.randint(800, 1500))
                
                self.logger.info(f"Total {len(all_comments_data)} comments fetched for post {shortcode}")
                
                # JS script to fetch replies (child comments) for a specific comment
                js_replies_script = """
                async (args) => {
                    try {
                        const [postId, commentId] = args;
                        const res = await fetch(`/api/v1/media/${postId}/comments/${commentId}/child_comments/`, {
                            headers: {
                                'x-ig-app-id': '936619743392459'
                            }
                        });
                        const text = await res.text();
                        if (res.status === 200 && text && (text.trim().startsWith('{') || text.trim().startsWith('['))) {
                            return { "status": 200, "data": JSON.parse(text) };
                        }
                        return { "status": res.status, "error": text.slice(0, 300) };
                    } catch (e) {
                        return { "status": 500, "error": e.toString() };
                    }
                }
                """
                
                if all_comments_data:
                    # Sort comments by like count descending
                    all_comments_data = sorted(all_comments_data, key=lambda x: x.get("comment_like_count", 0), reverse=True)
                    
                    for c in all_comments_data[:self.max_comments]:
                        user_info = c.get("user", {})
                        is_reply = c.get("parent_comment_id") is not None
                        c_text = c.get("text", "")
                        c_mentions = re.findall(r"@(\w+)", c_text)
                        child_comment_count = c.get("child_comment_count", 0)
                        comment_pk = str(c.get("pk"))
                        
                        replies_list = []
                        if not is_reply and child_comment_count > 0:
                            self.logger.info(
                                f"  Fetching replies for comment {comment_pk}..."
                            )
                            replies_res = page.evaluate(js_replies_script, [post_id, comment_pk])
                            
                            if replies_res.get("status") == 200:
                                child_comments = replies_res.get("data", {}).get("child_comments", [])
                                if child_comments:
                                    self.logger.info(
                                        f"  Retrieved {len(child_comments)} replies for comment {comment_pk}"
                                    )
                                    
                                    # Update the actual reply count from fetched data
                                    child_comment_count = len(child_comments)
                                    
                                    # Sort replies by like count descending
                                    child_comments = sorted(
                                        child_comments,
                                        key=lambda x: x.get("comment_like_count", 0),
                                        reverse=True
                                    )
                                    
                                    for r in child_comments:
                                        r_user = r.get("user", {})
                                        r_text = r.get("text", "")
                                        r_pk = str(r.get("pk"))
                                        
                                        # Determine who this reply is directed at
                                        replied_to = user_info.get("username", "unknown")  # default: parent commenter
                                        r_mentions = re.findall(r"@(\w+)", r_text)
                                        if r_mentions:
                                            replied_to = r_mentions[0]  # first mentioned user
                                        
                                        # Extract image comment / GIF media for this reply
                                        r_media = extract_comment_media(r, r_pk)
                                        
                                        reply_obj = Reply(
                                            reply_id=r_pk,
                                            username=r_user.get("username", "unknown"),
                                            user_id=str(r_user.get("pk", "0")),
                                            profile_pic_url=r_user.get("profile_pic_url"),
                                            text=r_text,
                                            posted_at=format_iso_timestamp(r.get("created_at")),
                                            like_count=r.get("comment_like_count", 0),
                                            replied_to_user=replied_to,
                                            media_url=r_media["media_url"],
                                            media_local_path=r_media["media_local_path"],
                                            gif_url=r_media["gif_url"],
                                            gif_local_path=r_media["gif_local_path"]
                                        )
                                        replies_list.append(reply_obj)
                                else:
                                    self.logger.debug(
                                        f"  No replies found for comment {comment_pk}"
                                    )
                            else:
                                self.logger.warning(
                                    f"  Failed to fetch replies for comment {comment_pk}: {replies_res}"
                                )
                            
                            # Small delay between reply fetches
                            page.wait_for_timeout(random.randint(500, 1500))
                        
                        # Extract image comment / GIF media for this comment
                        c_media = extract_comment_media(c, comment_pk)
                        
                        comment = Comment(
                            comment_id=comment_pk,
                            username=user_info.get("username", "unknown"),
                            user_id=str(user_info.get("pk", "0")),
                            profile_pic_url=user_info.get("profile_pic_url"),
                            is_verified=user_info.get("is_verified", False),
                            is_author=user_info.get("username") == username,
                            text=c_text,
                            posted_at=format_iso_timestamp(c.get("created_at")),
                            like_count=c.get("comment_like_count", 0),
                            reply_count=child_comment_count,
                            is_reply=is_reply,
                            parent_comment_id=str(c.get("parent_comment_id")) if is_reply else None,
                            mentions=c_mentions,
                            replies=replies_list,
                            media_url=c_media["media_url"],
                            media_local_path=c_media["media_local_path"],
                            gif_url=c_media["gif_url"],
                            gif_local_path=c_media["gif_local_path"]
                        )
                        comments_list.append(comment)
                        self.stats["comments_scraped"] += 1
                    
                # Like & Comment count
                like_count = node.get("like_count", 0)
                if not like_count:
                    like_count = node.get("edge_media_preview_like", {}).get("count", 0) or node.get("edge_liked_by", {}).get("count", 0)
                    
                comment_count = node.get("comment_count", 0)
                if not comment_count:
                    comment_count = node.get("edge_media_to_comment", {}).get("count", 0)
                    
                engagement = Engagement(
                    like_count=like_count,
                    comment_count=comment_count,
                    share_count=None,
                    save_count=None,
                    play_count=node.get("play_count") or node.get("video_play_count"),
                    view_count=node.get("view_count") or node.get("video_view_count")
                )
                
                posted_time = node.get("taken_at_timestamp") or node.get("taken_at")
                
                # Extract Location Geotag
                loc_data = None
                raw_loc = node.get("location")
                if raw_loc and isinstance(raw_loc, dict):
                    l_pk = str(raw_loc.get("pk") or raw_loc.get("id") or "")
                    l_name = raw_loc.get("name")
                    l_lat = raw_loc.get("lat") or raw_loc.get("latitude")
                    l_lng = raw_loc.get("lng") or raw_loc.get("longitude")
                    l_city = raw_loc.get("city")
                    l_address = raw_loc.get("address")
                    try:
                        l_lat = float(l_lat) if l_lat is not None else None
                    except (ValueError, TypeError):
                        l_lat = None
                    try:
                        l_lng = float(l_lng) if l_lng is not None else None
                    except (ValueError, TypeError):
                        l_lng = None
                    loc_data = LocationData(
                        name=l_name,
                        place_id=l_pk if l_pk else None,
                        latitude=l_lat,
                        longitude=l_lng,
                        city=l_city,
                        street_address=l_address
                    )

                # Create Post object
                post_obj = Post(
                    post_id=post_id,
                    post_url=post_url,
                    post_type=post_type,
                    caption=caption,
                    hashtags=hashtags,
                    mentions=mentions,
                    posted_at=format_iso_timestamp(posted_time),
                    engagement=engagement,
                    media=media_list,
                    location=loc_data,
                    comments=comments_list,
                    likers=likers_list
                )
                result_container["posts"].append(post_obj)
                self.stats["posts_scraped"] += 1
                
                # Small randomized delay between comment queries (1-3s)
                delay_between = random.uniform(1.0, 3.0)
                page.wait_for_timeout(int(delay_between * 1000))
                
        with DynamicSession(**kwargs) as session:
            self.logger.info(f"Navigating to {profile_url}")
            res = session.fetch(profile_url, page_action=page_action_callback)
            
            if check_instagram_block(res):
                raise DetectionError(f"Blocked or redirected to login wall while visiting {profile_url}")
                
            if res.status == 404:
                raise ProfileNotFoundError(f"Instagram profile '{username}' not found.")
                
        # Handle errors raised inside page_action_callback
        if result_container["error"]:
            err_msg = result_container["error"]
            err_type = result_container["error_type"]
            if err_type == "ProfileNotFoundError":
                raise ProfileNotFoundError(err_msg)
            elif err_type == "PrivateProfileError":
                raise PrivateProfileError(err_msg)
            elif err_type == "DetectionError":
                raise DetectionError(err_msg)
            else:
                raise RuntimeError(err_msg)
                
        self.stats["succeeded"] += 1
        return {
            "profile": result_container["profile"],
            "posts": result_container["posts"]
        }

    def scrape_hashtag(self, tag_name: str) -> Dict[str, Any]:
        """Scrape Instagram hashtag posts and reels using a persistent browser session."""
        self.stats["attempted"] += 1
        
        # Clean tag_name
        tag_name = tag_name.lstrip("#").strip()
        
        from scrapling.engines._browsers._controllers import DynamicSession
        kwargs = self.get_fetcher_kwargs()
        
        hashtag_url = f"https://www.instagram.com/explore/tags/{tag_name}/"
        self.logger.info(f"Scraping Instagram hashtag: #{tag_name}")
        
        # Result containers
        result_container = {
            "profile": None,
            "posts": [],
            "error": None,
            "error_type": None
        }
        
        def page_action_callback(page):
            # Wait for content to stabilize
            time_delay = random.uniform(2.0, 4.0)
            page.wait_for_timeout(int(time_delay * 1000))
            
            # Fetch hashtag metadata via web_info from the page context
            self.logger.info("Executing API fetch for hashtag info in the page context...")
            
            js_tag_script = """
            async (tag) => {
                try {
                    const res = await fetch(`/api/v1/tags/web_info/?tag_name=${tag}`, {
                        headers: {
                            'x-ig-app-id': '936619743392459'
                        }
                    });
                    if (res.status === 200) {
                        const json_data = await res.json();
                        return { "status": 200, "data": json_data };
                    }
                    return { "status": res.status, "error": await res.text() };
                } catch (e) {
                    return { "status": 500, "error": e.toString() };
                }
            }
            """
            
            api_res = page.evaluate(js_tag_script, tag_name)
            
            media_count = 0
            if api_res.get("status") == 200:
                data = api_res.get("data", {})
                tag_obj = data.get("data", {}).get("hashtag") or data.get("hashtag") or data
                if isinstance(tag_obj, dict):
                    media_count = tag_obj.get("media_count") or tag_obj.get("edge_hashtag_to_media", {}).get("count", 0)
                    self.logger.info(f"Hashtag #{tag_name} has {media_count} posts according to API.")
            else:
                self.logger.warning(f"web_info hashtag API call failed: {api_res}. Using fallback details.")
                
            # Construct dummy UserProfile representing the hashtag
            identity = Identity(
                username=f"tag_{tag_name}",
                full_name=f"Hashtag: #{tag_name}",
                user_id="0",
                profile_pic_url=None,
                profile_pic_local=None,
                is_verified=False,
                account_type="hashtag",
                external_url=None
            )
            
            bio_stats = BioStats(
                bio=f"Instagram hashtag explore page for #{tag_name}",
                follower_count=0,
                following_count=0,
                post_count=media_count,
                is_private=False,
                is_business=False,
                category=None,
                scraped_at=format_iso_timestamp(None)
            )
            
            profile = UserProfile(
                identity=identity,
                bio_stats=bio_stats,
                posts=[]
            )
            result_container["profile"] = profile
            
            # Now collect post shortcodes from the page DOM by scrolling
            self.logger.info("Scanning page DOM for hashtag posts...")
            
            unique_shortcodes = []
            no_new_rounds = 0
            max_no_new_rounds = 3
            max_scroll_rounds = 40
            
            for scroll_round in range(max_scroll_rounds):
                # Scroll down with randomized behavior
                scroll_distance = random.randint(800, 1500)
                page.evaluate(f"window.scrollBy(0, {scroll_distance})")
                page.wait_for_timeout(random.randint(1500, 3000))
                
                # Collect shortcodes from current DOM state
                links_loc = page.locator('a[href*="/p/"], a[href*="/reel/"]')
                prev_count = len(unique_shortcodes)
                for l_idx in range(links_loc.count()):
                    href = links_loc.nth(l_idx).get_attribute("href")
                    if href:
                        parts = [p for p in href.split('/') if p]
                        if parts:
                            sc = parts[-1]
                            if sc not in unique_shortcodes:
                                unique_shortcodes.append(sc)
                
                new_found = len(unique_shortcodes) - prev_count
                self.logger.info(
                    f"Scroll round {scroll_round + 1}: found {new_found} new shortcodes "
                    f"(total: {len(unique_shortcodes)}, target: {self.max_posts})"
                )
                
                if len(unique_shortcodes) >= self.max_posts:
                    self.logger.info(f"Reached target of {self.max_posts} shortcodes.")
                    break
                
                if new_found == 0:
                    no_new_rounds += 1
                    if no_new_rounds >= max_no_new_rounds:
                        self.logger.info(
                            f"No new posts found for {max_no_new_rounds} consecutive rounds. "
                            f"Stopping scroll at {len(unique_shortcodes)} shortcodes."
                        )
                        break
                else:
                    no_new_rounds = 0
                    
            self.logger.info(f"DOM scan found {len(unique_shortcodes)} total post shortcodes.")
            
            # Fetch details for found shortcodes using the media info API
            js_post_info_script = """
            async (mediaId) => {
                try {
                    const res = await fetch(`/api/v1/media/${mediaId}/info/`, {
                        headers: {
                            'x-ig-app-id': '936619743392459'
                        }
                    });
                    const text = await res.text();
                    if (res.status === 200 && text && text.trim().startsWith('{')) {
                        return { "status": 200, "data": JSON.parse(text) };
                    }
                    return { "status": res.status, "error": text.slice(0, 300) };
                } catch (e) {
                    return { "status": 500, "error": e.toString() };
                }
            }
            """
            
            posts_to_process = []
            for sc in unique_shortcodes[:self.max_posts]:
                media_id = shortcode_to_media_id(sc)
                self.logger.info(f"Fetching info for post {sc} (ID: {media_id}) via media info API...")
                
                info_res = page.evaluate(js_post_info_script, media_id)
                if info_res.get("status") == 200:
                    items = info_res.get("data", {}).get("items", [])
                    if items:
                        posts_to_process.append({"node": items[0]})
                else:
                    self.logger.warning(f"Failed to fetch info for post {sc}: {info_res}")
                    posts_to_process.append({"node": {"id": media_id, "shortcode": sc}})
                    
                page.wait_for_timeout(random.randint(1000, 2000))
                
            # Parse post details and comments (exact same block as in scrape_profile)
            # JS script to fetch comments with optional pagination cursor
            js_comments_script = """
            async (args) => {
                try {
                    const [postId, cursor] = args;
                    let url = `/api/v1/media/${postId}/comments/`;
                    if (cursor) {
                        url += `?min_id=${cursor}`;
                    }
                    const res = await fetch(url, {
                        headers: {
                            'x-ig-app-id': '936619743392459'
                        }
                    });
                    if (res.status === 200) {
                        return { "status": 200, "data": await res.json() };
                    }
                    return { "status": res.status, "error": await res.text() };
                } catch (e) {
                    return { "status": 500, "error": e.toString() };
                }
            }
            """
            
            js_replies_script = """
            async (args) => {
                try {
                    const [postId, commentId] = args;
                    const res = await fetch(`/api/v1/media/${postId}/comments/${commentId}/child_comments/`, {
                        headers: {
                            'x-ig-app-id': '936619743392459'
                        }
                    });
                    if (res.status === 200) {
                        return { "status": 200, "data": await res.json() };
                    }
                    return { "status": res.status, "error": await res.text() };
                } catch (e) {
                    return { "status": 500, "error": e.toString() };
                }
            }
            """
            
            for index, edge in enumerate(posts_to_process):
                node = edge.get("node", {})
                post_id = node.get("id")
                shortcode = node.get("shortcode")
                if not shortcode and node.get("code"):
                    shortcode = node.get("code")
                if not shortcode:
                    continue
                    
                post_url = f"https://www.instagram.com/p/{shortcode}/"
                
                caption = ""
                caption_edges = node.get("edge_media_to_caption", {}).get("edges", [])
                if caption_edges:
                    caption = caption_edges[0].get("node", {}).get("text", "")
                elif node.get("caption"):
                    caption = node.get("caption", {}).get("text", "")
                    
                hashtags = re.findall(r"#(\w+)", caption)
                mentions = re.findall(r"@(\w+)", caption)
                
                typename = node.get("__typename", "GraphImage")
                post_type = "photo"
                media_type = node.get("media_type")
                if media_type == 2 or typename == "GraphVideo":
                    post_type = "video"
                elif media_type == 8 or typename == "GraphSidecar":
                    post_type = "carousel"
                    
                if "reel" in post_url or node.get("is_reel_media"):
                    post_type = "reel"
                    
                media_urls = []
                if post_type == "carousel":
                    sidecar_edges = node.get("edge_sidecar_to_children", {}).get("edges", [])
                    carousel_media = node.get("carousel_media", [])
                    
                    if sidecar_edges:
                        for sidecar_edge in sidecar_edges:
                            child = sidecar_edge.get("node", {})
                            if child.get("video_url"):
                                media_urls.append(child["video_url"])
                            else:
                                media_urls.append(child.get("display_url"))
                    elif carousel_media:
                        for item in carousel_media:
                            v_versions = item.get("video_versions", [])
                            if v_versions:
                                media_urls.append(v_versions[0].get("url"))
                            else:
                                i_versions = item.get("image_versions2", {}).get("candidates", [])
                                if i_versions:
                                    media_urls.append(i_versions[0].get("url"))
                else:
                    v_versions = node.get("video_versions", [])
                    i_versions = node.get("image_versions2", {}).get("candidates", [])
                    
                    if node.get("video_url"):
                        media_urls.append(node["video_url"])
                    elif v_versions:
                        media_urls.append(v_versions[0].get("url"))
                    elif i_versions:
                        media_urls.append(i_versions[0].get("url"))
                    else:
                        media_urls.append(node.get("display_url"))
                        
                media_urls = [m for m in media_urls if m]
                
                media_list = []
                for m_idx, m_url in enumerate(media_urls):
                    m_item_type = "video" if (".mp4" in m_url.lower() or post_type in ("video", "reel")) else "image"
                    ext = "mp4" if m_item_type == "video" else "jpg"
                    media_list.append(MediaItem(
                        media_index=m_idx,
                        media_type=m_item_type,
                        media_url=m_url,
                        local_path=f"media/{post_id}_{m_idx}.{ext}",
                        width=node.get("original_width"),
                        height=node.get("original_height"),
                        duration_sec=node.get("video_duration") if m_item_type == "video" else None
                    ))
                
                # Fetch post likers via API
                self.logger.info(f"Fetching likers for post {shortcode} (ID: {post_id})...")
                js_likers_script = """
                async (mediaId) => {
                    try {
                        const csrfToken = document.cookie.match(/csrftoken=([^;]+)/)?.[1] || "";
                        const res = await fetch(`/api/v1/media/${mediaId}/likers/`, {
                            headers: {
                                'x-ig-app-id': '936619743392459',
                                'x-csrftoken': csrfToken
                            }
                        });
                        if (res.status === 200) {
                            return { "status": 200, "data": await res.json() };
                        }
                        return { "status": res.status, "error": await res.text() };
                    } catch (e) {
                        return { "status": 500, "error": e.toString() };
                    }
                }
                """
                
                likers_list = []
                likers_res = page.evaluate(js_likers_script, post_id)
                if likers_res.get("status") == 200:
                    likers_data = likers_res.get("data", {}).get("users", [])
                    self.logger.info(f"  Retrieved {len(likers_data)} likers for post {shortcode}")
                    for liker in likers_data:
                        likers_list.append(Liker(
                            username=liker.get("username"),
                            full_name=liker.get("full_name"),
                            user_id=str(liker.get("pk", "0")),
                            profile_pic_url=liker.get("profile_pic_url")
                        ))
                else:
                    self.logger.warning(f"  Failed to fetch likers for post {shortcode}: {likers_res}")
                
                # Small randomized delay between requests to avoid rate limiting
                page.wait_for_timeout(random.randint(500, 1500))

                self.logger.info(f"Fetching comments for post {shortcode} (ID: {post_id})...")
                comments_list = []
                
                all_comments_data = []
                next_cursor = None
                max_comment_pages = 10
                
                for comment_page in range(max_comment_pages):
                    comments_res = page.evaluate(js_comments_script, [post_id, next_cursor])
                    if comments_res.get("status") != 200:
                        self.logger.warning(f"Failed to fetch comments page {comment_page + 1} for {shortcode}: {comments_res}")
                        break
                    
                    page_data = comments_res.get("data", {})
                    page_comments = page_data.get("comments", [])
                    all_comments_data.extend(page_comments)
                    
                    self.logger.info(
                        f"Comments page {comment_page + 1}: got {len(page_comments)} comments "
                        f"(total: {len(all_comments_data)}, target: {self.max_comments})"
                    )
                    
                    if len(all_comments_data) >= self.max_comments:
                        break
                    
                    next_cursor = page_data.get("next_min_id")
                    if not next_cursor:
                        self.logger.info(f"No more comment pages for post {shortcode}")
                        break
                    
                    page.wait_for_timeout(random.randint(800, 1500))
                
                self.logger.info(f"Total {len(all_comments_data)} comments fetched for post {shortcode}")
                
                if all_comments_data:
                    all_comments_data = sorted(all_comments_data, key=lambda x: x.get("comment_like_count", 0), reverse=True)
                    
                    for c in all_comments_data[:self.max_comments]:
                        user_info = c.get("user", {})
                        is_reply = c.get("parent_comment_id") is not None
                        c_text = c.get("text", "")
                        c_mentions = re.findall(r"@(\w+)", c_text)
                        child_comment_count = c.get("child_comment_count", 0)
                        comment_pk = str(c.get("pk"))
                        
                        replies_list = []
                        if not is_reply:
                            self.logger.info(f"  Fetching replies for comment {comment_pk}...")
                            replies_res = page.evaluate(js_replies_script, [post_id, comment_pk])
                            
                            if replies_res.get("status") == 200:
                                child_comments = replies_res.get("data", {}).get("child_comments", [])
                                if child_comments:
                                    self.logger.info(f"  Retrieved {len(child_comments)} replies for comment {comment_pk}")
                                    child_comment_count = len(child_comments)
                                    child_comments = sorted(child_comments, key=lambda x: x.get("comment_like_count", 0), reverse=True)
                                    
                                    for r in child_comments:
                                        r_user = r.get("user", {})
                                        r_text = r.get("text", "")
                                        r_pk = str(r.get("pk"))
                                        
                                        replied_to = user_info.get("username", "unknown")
                                        r_mentions = re.findall(r"@(\w+)", r_text)
                                        if r_mentions:
                                            replied_to = r_mentions[0]
                                            
                                        r_media = extract_comment_media(r, r_pk)
                                        
                                        reply_obj = Reply(
                                            reply_id=r_pk,
                                            username=r_user.get("username", "unknown"),
                                            user_id=str(r_user.get("pk", "0")),
                                            profile_pic_url=r_user.get("profile_pic_url"),
                                            text=r_text,
                                            posted_at=format_iso_timestamp(r.get("created_at")),
                                            like_count=r.get("comment_like_count", 0),
                                            replied_to_user=replied_to,
                                            media_url=r_media["media_url"],
                                            media_local_path=r_media["media_local_path"],
                                            gif_url=r_media["gif_url"],
                                            gif_local_path=r_media["gif_local_path"]
                                        )
                                        replies_list.append(reply_obj)
                                else:
                                    self.logger.debug(f"  No replies found for comment {comment_pk}")
                            else:
                                self.logger.warning(f"  Failed to fetch replies for comment {comment_pk}: {replies_res}")
                            
                            page.wait_for_timeout(random.randint(500, 1500))
                            
                        c_media = extract_comment_media(c, comment_pk)
                        
                        comment = Comment(
                            comment_id=comment_pk,
                            username=user_info.get("username", "unknown"),
                            user_id=str(user_info.get("pk", "0")),
                            profile_pic_url=user_info.get("profile_pic_url"),
                            is_verified=user_info.get("is_verified", False),
                            is_author=False,
                            text=c_text,
                            posted_at=format_iso_timestamp(c.get("created_at")),
                            like_count=c.get("comment_like_count", 0),
                            reply_count=child_comment_count,
                            is_reply=is_reply,
                            parent_comment_id=str(c.get("parent_comment_id")) if is_reply else None,
                            mentions=c_mentions,
                            replies=replies_list,
                            media_url=c_media["media_url"],
                            media_local_path=c_media["media_local_path"],
                            gif_url=c_media["gif_url"],
                            gif_local_path=c_media["gif_local_path"]
                        )
                        comments_list.append(comment)
                        self.stats["comments_scraped"] += 1
                        
                like_count = node.get("like_count", 0)
                if not like_count:
                    like_count = node.get("edge_media_preview_like", {}).get("count", 0) or node.get("edge_liked_by", {}).get("count", 0)
                    
                comment_count = node.get("comment_count", 0)
                if not comment_count:
                    comment_count = node.get("edge_media_to_comment", {}).get("count", 0)
                    
                engagement = Engagement(
                    like_count=like_count,
                    comment_count=comment_count,
                    share_count=None,
                    save_count=None,
                    play_count=node.get("play_count") or node.get("video_play_count"),
                    view_count=node.get("view_count") or node.get("video_view_count")
                )
                
                posted_time = node.get("taken_at_timestamp") or node.get("taken_at")
                
                # Extract Location Geotag
                loc_data = None
                raw_loc = node.get("location")
                if raw_loc and isinstance(raw_loc, dict):
                    l_pk = str(raw_loc.get("pk") or raw_loc.get("id") or "")
                    l_name = raw_loc.get("name")
                    l_lat = raw_loc.get("lat") or raw_loc.get("latitude")
                    l_lng = raw_loc.get("lng") or raw_loc.get("longitude")
                    l_city = raw_loc.get("city")
                    l_address = raw_loc.get("address")
                    try:
                        l_lat = float(l_lat) if l_lat is not None else None
                    except (ValueError, TypeError):
                        l_lat = None
                    try:
                        l_lng = float(l_lng) if l_lng is not None else None
                    except (ValueError, TypeError):
                        l_lng = None
                    loc_data = LocationData(
                        name=l_name,
                        place_id=l_pk if l_pk else None,
                        latitude=l_lat,
                        longitude=l_lng,
                        city=l_city,
                        street_address=l_address
                    )

                post_obj = Post(
                    post_id=post_id,
                    post_url=post_url,
                    post_type=post_type,
                    caption=caption,
                    hashtags=hashtags,
                    mentions=mentions,
                    posted_at=format_iso_timestamp(posted_time),
                    engagement=engagement,
                    media=media_list,
                    location=loc_data,
                    comments=comments_list,
                    likers=likers_list
                )
                result_container["posts"].append(post_obj)
                self.stats["posts_scraped"] += 1
                
                delay_between = random.uniform(1.0, 3.0)
                page.wait_for_timeout(int(delay_between * 1000))
                
        with DynamicSession(**kwargs) as session:
            self.logger.info(f"Navigating to {hashtag_url}")
            res = session.fetch(hashtag_url, page_action=page_action_callback)
            
            if check_instagram_block(res):
                raise DetectionError(f"Blocked or redirected to login wall while visiting {hashtag_url}")
                
            if res.status == 404:
                raise ProfileNotFoundError(f"Instagram hashtag '#{tag_name}' not found.")
                
        if result_container["error"]:
            err_msg = result_container["error"]
            err_type = result_container["error_type"]
            if err_type == "ProfileNotFoundError":
                raise ProfileNotFoundError(err_msg)
            elif err_type == "DetectionError":
                raise DetectionError(err_msg)
            else:
                raise RuntimeError(err_msg)
                
        self.stats["succeeded"] += 1
        return {
            "profile": result_container["profile"],
            "posts": result_container["posts"]
        }

    def discover_posts(self, target: str, hashtag: bool = False) -> tuple[UserProfile, List[str]]:
        """Scrape profile or hashtag metadata and extract the list of post shortcodes/IDs."""
        self.stats["attempted"] += 1
        
        from scrapling.engines._browsers._controllers import DynamicSession
        kwargs = self.get_fetcher_kwargs()
        
        if hashtag:
            target_clean = target.lstrip("#").strip()
            if "tags/" in target_clean:
                target_clean = target_clean.split("tags/")[-1].strip("/")
            url = f"https://www.instagram.com/explore/tags/{target_clean}/"
            self.logger.info(f"Scraping Instagram hashtag for discovery: #{target_clean}")
        else:
            target_clean = target.strip()
            if target_clean.startswith("http://") or target_clean.startswith("https://"):
                from urllib.parse import urlparse
                parts = [p for p in urlparse(target_clean).path.strip("/").split("/") if p]
                if parts:
                    target_clean = parts[0]
            target_clean = target_clean.lstrip("@").strip()
            url = f"https://www.instagram.com/{target_clean}/"
            self.logger.info(f"Scraping Instagram profile for discovery: {target_clean}")
            
        result_container = {
            "profile": None,
            "shortcodes": [],
            "error": None,
            "error_type": None
        }
        
        def page_action_callback(page):
            # Wait for content to stabilize
            time_delay = random.uniform(2.0, 4.0)
            page.wait_for_timeout(int(time_delay * 1000))
            
            if hashtag:
                # web_info tag query
                self.logger.info("Executing API fetch for hashtag info in the page context...")
                js_tag_script = """
                async (tag) => {
                    try {
                        const res = await fetch(`/api/v1/tags/web_info/?tag_name=${tag}`, {
                            headers: {
                                'x-ig-app-id': '936619743392459'
                            }
                        });
                        if (res.status === 200) {
                            const json_data = await res.json();
                            return { "status": 200, "data": json_data };
                        }
                        return { "status": res.status, "error": await res.text() };
                    } catch (e) {
                        return { "status": 500, "error": e.toString() };
                    }
                }
                """
                api_res = page.evaluate(js_tag_script, target_clean)
                media_count = 0
                if api_res.get("status") == 200:
                    data = api_res.get("data", {})
                    tag_obj = data.get("data", {}).get("hashtag") or data.get("hashtag") or data
                    if isinstance(tag_obj, dict):
                        media_count = tag_obj.get("media_count") or tag_obj.get("edge_hashtag_to_media", {}).get("count", 0)
                        self.logger.info(f"Hashtag #{target_clean} has {media_count} posts according to API.")
                else:
                    self.logger.warning(f"web_info hashtag API call failed: {api_res}. Using fallback details.")
                    
                identity = Identity(
                    username=f"tag_{target_clean}",
                    full_name=f"Hashtag: #{target_clean}",
                    user_id="0",
                    profile_pic_url=None,
                    profile_pic_local=None,
                    is_verified=False,
                    account_type="hashtag",
                    external_url=None
                )
                
                bio_stats = BioStats(
                    bio=f"Instagram hashtag explore page for #{target_clean}",
                    follower_count=0,
                    following_count=0,
                    post_count=media_count,
                    is_private=False,
                    is_business=False,
                    category=None,
                    scraped_at=format_iso_timestamp(None)
                )
                
                profile = UserProfile(
                    identity=identity,
                    bio_stats=bio_stats,
                    posts=[]
                )
                result_container["profile"] = profile
                
                # Now scroll to find shortcodes
                self.logger.info("Scanning page DOM for hashtag posts...")
                unique_shortcodes = []
                no_new_rounds = 0
                max_no_new_rounds = 3
                max_scroll_rounds = 40
                
                for scroll_round in range(max_scroll_rounds):
                    scroll_distance = random.randint(800, 1500)
                    page.evaluate(f"window.scrollBy(0, {scroll_distance})")
                    page.wait_for_timeout(random.randint(1500, 3000))
                    
                    links_loc = page.locator('a[href*="/p/"], a[href*="/reel/"]')
                    prev_count = len(unique_shortcodes)
                    for l_idx in range(links_loc.count()):
                        href = links_loc.nth(l_idx).get_attribute("href")
                        if href:
                            parts = [p for p in href.split('/') if p]
                            if parts:
                                sc = parts[-1]
                                if sc not in unique_shortcodes:
                                    unique_shortcodes.append(sc)
                                    
                    new_found = len(unique_shortcodes) - prev_count
                    self.logger.info(f"Scroll round {scroll_round + 1}: found {new_found} new shortcodes (total: {len(unique_shortcodes)}, target: {self.max_posts})")
                    
                    if len(unique_shortcodes) >= self.max_posts:
                        break
                    if new_found == 0:
                        no_new_rounds += 1
                        if no_new_rounds >= max_no_new_rounds:
                            break
                    else:
                        no_new_rounds = 0
                result_container["shortcodes"] = unique_shortcodes[:self.max_posts]
                
            else:
                # web_profile_info query
                self.logger.info("Executing API fetch for profile info in the page context...")
                js_profile_script = """
                async (uname) => {
                    try {
                        const csrfToken = document.cookie.match(/csrftoken=([^;]+)/)?.[1] || "";
                        const headers = {
                            'x-ig-app-id': '936619743392459',
                            'x-csrftoken': csrfToken,
                            'x-requested-with': 'XMLHttpRequest'
                        };
                        const res = await fetch(`/api/v1/users/web_profile_info/?username=${uname}`, { headers });
                        const text = await res.text();
                        if (res.status === 200 && text && text.trim().startsWith('{')) {
                            const json_data = JSON.parse(text);
                            if (json_data && json_data.data && json_data.data.user) {
                                return { "status": 200, "data": json_data };
                            }
                        }
                        const gqlUrl = `/graphql/query/?query_hash=b373ea23883b85ee0061318f6f277b39&variables=${encodeURIComponent(JSON.stringify({username: uname}))}`;
                        const gqlRes = await fetch(gqlUrl, { headers });
                        const gqlText = await gqlRes.text();
                        if (gqlRes.status === 200 && gqlText && gqlText.trim().startsWith('{')) {
                            const gqlJson = JSON.parse(gqlText);
                            if (gqlJson && gqlJson.data && gqlJson.data.user) {
                                return { "status": 200, "data": gqlJson };
                            }
                        }
                        return { "status": res.status, "error": text.slice(0, 300) };
                    } catch (e) {
                        return { "status": 500, "error": e.toString() };
                    }
                }
                """
                api_res = page.evaluate(js_profile_script, target_clean)
                data = api_res.get("data") if (isinstance(api_res, dict) and api_res.get("status") == 200) else None
                user_data = data.get("data", {}).get("user") if data else None
                
                if not user_data:
                    self.logger.info("Executing DOM page metadata fallback for profile info...")
                    meta_desc = ""
                    meta_img = ""
                    try:
                        desc_loc = page.locator('meta[property="og:description"], meta[name="description"]')
                        if desc_loc.count() > 0:
                            meta_desc = desc_loc.first.get_attribute("content") or ""
                        img_loc = page.locator('meta[property="og:image"]')
                        if img_loc.count() > 0:
                            meta_img = img_loc.first.get_attribute("content") or ""
                    except Exception as ex:
                        self.logger.debug(f"Error reading meta tags: {ex}")
                        
                    followers_count = 0
                    following_count = 0
                    post_count = 0
                    full_name = target_clean
                    
                    if meta_desc:
                        f_match = re.search(r'([\d\.\,KMkmbB]+)\s+Followers', meta_desc)
                        if f_match: followers_count = parse_count_str(f_match.group(1))
                        fw_match = re.search(r'([\d\.\,KMkmbB]+)\s+Following', meta_desc)
                        if fw_match: following_count = parse_count_str(fw_match.group(1))
                        p_match = re.search(r'([\d\.\,KMkmbB]+)\s+Posts', meta_desc)
                        if p_match: post_count = parse_count_str(p_match.group(1))
                        n_match = re.search(r'from\s+(.*?)\s+\(@', meta_desc)
                        if n_match: full_name = n_match.group(1)
                        
                    user_data = {
                        "username": target_clean,
                        "full_name": full_name,
                        "id": "0",
                        "profile_pic_url_hd": meta_img,
                        "is_verified": False,
                        "is_private": False,
                        "edge_followed_by": {"count": followers_count},
                        "edge_follow": {"count": following_count},
                        "edge_owner_to_timeline_media": {"count": post_count, "edges": []}
                    }
                    
                is_private = user_data.get("is_private", False)
                followers_count = user_data.get("edge_followed_by", {}).get("count", 0)
                following_count = user_data.get("edge_follow", {}).get("count", 0)
                post_count = user_data.get("edge_owner_to_timeline_media", {}).get("count", 0)
                
                account_type = "personal"
                if user_data.get("is_business_account"):
                    account_type = "business"
                elif user_data.get("is_professional_account"):
                    account_type = "creator"
                    
                profile_pic_url = user_data.get("profile_pic_url_hd")
                profile_photo_ext = "jpg"
                if profile_pic_url:
                    from utils.media import get_file_extension
                    profile_photo_ext = get_file_extension(profile_pic_url)
                    
                identity = Identity(
                    username=user_data.get("username", target_clean),
                    full_name=user_data.get("full_name"),
                    user_id=str(user_data.get("id", "0")),
                    profile_pic_url=profile_pic_url,
                    profile_pic_local=f"profile_photo.{profile_photo_ext}",
                    is_verified=user_data.get("is_verified", False),
                    account_type=account_type,
                    external_url=user_data.get("external_url")
                )
                
                bio_stats = BioStats(
                    bio=user_data.get("biography"),
                    followers_count=followers_count,
                    follower_count=followers_count,
                    following_count=following_count,
                    post_count=post_count,
                    is_private=is_private,
                    is_business=user_data.get("is_business_account", False),
                    category=user_data.get("category_name"),
                    scraped_at=format_iso_timestamp(None)
                )
                
                profile = UserProfile(
                    identity=identity,
                    bio_stats=bio_stats,
                    posts=[]
                )
                
                if is_private and not user_data.get("followed_by_viewer", False):
                    timeline_posts = user_data.get("edge_owner_to_timeline_media", {}).get("edges", [])
                    if not timeline_posts and post_count > 0:
                        result_container["error"] = f"Instagram account '{target_clean}' is private."
                        result_container["error_type"] = "PrivateProfileError"
                        return
                        
                result_container["profile"] = profile
                
                timeline_edges = user_data.get("edge_owner_to_timeline_media", {}).get("edges", [])
                unique_shortcodes = []
                
                if not timeline_edges:
                    self.logger.info("Timeline edges empty in API. Scrolling DOM for shortcodes...")
                    no_new_rounds = 0
                    max_no_new_rounds = 3
                    max_scroll_rounds = max(40, (self.max_posts + 11) // 12) if self.max_posts < 999999 else 2000
                    
                    for scroll_round in range(max_scroll_rounds):
                        scroll_distance = random.randint(800, 1500)
                        page.evaluate(f"window.scrollBy(0, {scroll_distance})")
                        page.wait_for_timeout(random.randint(1500, 3000))
                        
                        links_loc = page.locator('a[href*="/p/"], a[href*="/reel/"]')
                        prev_count = len(unique_shortcodes)
                        for l_idx in range(links_loc.count()):
                            href = links_loc.nth(l_idx).get_attribute("href")
                            if href:
                                parts = [p for p in href.split('/') if p]
                                if parts:
                                    sc = parts[-1]
                                    if sc not in unique_shortcodes:
                                        unique_shortcodes.append(sc)
                        
                        new_found = len(unique_shortcodes) - prev_count
                        self.logger.info(f"Scroll round {scroll_round + 1}: found {new_found} new (total: {len(unique_shortcodes)}, target: {self.max_posts})")
                        
                        if len(unique_shortcodes) >= self.max_posts:
                            break
                        if new_found == 0:
                            no_new_rounds += 1
                            if no_new_rounds >= max_no_new_rounds:
                                break
                        else:
                            no_new_rounds = 0
                    result_container["shortcodes"] = unique_shortcodes[:self.max_posts]
                else:
                    for edge in timeline_edges[:self.max_posts]:
                        node = edge.get("node", {})
                        sc = node.get("shortcode") or node.get("code")
                        if sc:
                            unique_shortcodes.append(sc)
                    result_container["shortcodes"] = unique_shortcodes
                    
        with DynamicSession(**kwargs) as session:
            self.logger.info(f"Navigating to {url}")
            res = session.fetch(url, page_action=page_action_callback)
            
            if check_instagram_block(res):
                raise DetectionError(f"Blocked or redirected to login wall while visiting {url}")
            if res.status == 404:
                raise ProfileNotFoundError(f"Instagram profile/hashtag '{target_clean}' not found.")
                
        if result_container["error"]:
            err_msg = result_container["error"]
            err_type = result_container["error_type"]
            if err_type == "ProfileNotFoundError":
                raise ProfileNotFoundError(err_msg)
            elif err_type == "PrivateProfileError":
                raise PrivateProfileError(err_msg)
            elif err_type == "DetectionError":
                raise DetectionError(err_msg)
            else:
                raise RuntimeError(err_msg)
                
        return result_container["profile"], result_container["shortcodes"]

    def scrape_post(self, target_username: str, shortcode: str, page) -> Post:
        """Fetch details for a single Instagram post via shortcode/ID using an open browser page context."""
        post_id = shortcode_to_media_id(shortcode)
        post_url = f"https://www.instagram.com/p/{shortcode}/"
        self.logger.info(f"Scraping post: {shortcode} (ID: {post_id})")
        
        # Navigate to the post URL to establish exact post context and session cookies
        try:
            if f"/p/{shortcode}" not in page.url and f"/reel/{shortcode}" not in page.url:
                page.goto(post_url, wait_until="domcontentloaded", timeout=20000)
                try:
                    page.wait_for_load_state("domcontentloaded", timeout=5000)
                except Exception:
                    pass
                page.wait_for_timeout(random.randint(1500, 2500))
        except Exception as nav_err:
            self.logger.debug(f"Navigation to {post_url} note: {nav_err}")
        
        # 1. Fetch info via API in page context
        js_post_info_script = """
        async (mediaId) => {
            try {
                const csrfToken = document.cookie.match(/csrftoken=([^;]+)/)?.[1] || "";
                const res = await fetch(`/api/v1/media/${mediaId}/info/`, {
                    headers: {
                        'x-ig-app-id': '936619743392459',
                        'x-csrftoken': csrfToken,
                        'x-requested-with': 'XMLHttpRequest'
                    }
                });
                const text = await res.text();
                if (text && (text.trim().startsWith('<!') || text.includes('/accounts/login') || text.includes('checkpoint_required'))) {
                    return { "status": 401, "error": "Instagram login wall or checkpoint encountered" };
                }
                if (res.status === 200 && text && text.trim().startsWith('{')) {
                    return { "status": 200, "data": JSON.parse(text) };
                }
                return { "status": res.status, "error": text.slice(0, 300) };
            } catch (e) {
                return { "status": 500, "error": e.toString() };
            }
        }
        """
        
        info_res = safe_evaluate(page, js_post_info_script, post_id)
        if info_res.get("status") in (401, 403, 429) or ("login" in str(info_res.get("error", "")).lower()):
            raise DetectionError(f"Worker session blocked/flagged while fetching info for post {shortcode}")
            
        node = {}
        if info_res.get("status") == 200:
            items = info_res.get("data", {}).get("items", [])
            if items:
                node = items[0]
        else:
            self.logger.warning(f"Failed to fetch info for post {shortcode}: {info_res}")
            node = {"id": post_id, "shortcode": shortcode}
            
        # Parse post metadata
        caption = ""
        caption_edges = node.get("edge_media_to_caption", {}).get("edges", [])
        if caption_edges:
            caption = caption_edges[0].get("node", {}).get("text", "")
        elif node.get("caption"):
            caption = node.get("caption", {}).get("text", "")
            
        hashtags = re.findall(r"#(\w+)", caption)
        mentions = re.findall(r"@(\w+)", caption)
        
        typename = node.get("__typename", "GraphImage")
        post_type = "photo"
        media_type = node.get("media_type")
        if media_type == 2 or typename == "GraphVideo":
            post_type = "video"
        elif media_type == 8 or typename == "GraphSidecar":
            post_type = "carousel"
            
        if "reel" in post_url or node.get("is_reel_media"):
            post_type = "reel"
            
        # Extract media URLs
        media_urls = []
        if post_type == "carousel":
            sidecar_edges = node.get("edge_sidecar_to_children", {}).get("edges", [])
            carousel_media = node.get("carousel_media", [])
            
            if sidecar_edges:
                for sidecar_edge in sidecar_edges:
                    child = sidecar_edge.get("node", {})
                    if child.get("video_url"):
                        media_urls.append(child["video_url"])
                    else:
                        media_urls.append(child.get("display_url"))
            elif carousel_media:
                for item in carousel_media:
                    v_versions = item.get("video_versions", [])
                    if v_versions:
                        media_urls.append(v_versions[0].get("url"))
                    else:
                        i_versions = item.get("image_versions2", {}).get("candidates", [])
                        if i_versions:
                            media_urls.append(i_versions[0].get("url"))
        else:
            v_versions = node.get("video_versions", [])
            i_versions = node.get("image_versions2", {}).get("candidates", [])
            
            if node.get("video_url"):
                media_urls.append(node["video_url"])
            elif v_versions:
                media_urls.append(v_versions[0].get("url"))
            elif i_versions:
                media_urls.append(i_versions[0].get("url"))
            else:
                media_urls.append(node.get("display_url"))
                
        media_urls = [m for m in media_urls if m]

        # DOM Page Metadata Fallback if API returned no media
        if not media_urls and page:
            try:
                self.logger.info(f"Media URLs empty for post {shortcode}. Executing DOM page metadata fallback...")
                if "/p/" not in page.url or shortcode not in page.url:
                    page.goto(post_url, wait_until="domcontentloaded", timeout=15000)
                    page.wait_for_timeout(1500)
                dom_meta = safe_evaluate(page, """
                    () => {
                        const img = document.querySelector('meta[property="og:image"]')?.content || document.querySelector('article img')?.src || '';
                        const video = document.querySelector('meta[property="og:video"]')?.content || document.querySelector('article video')?.src || '';
                        const desc = document.querySelector('meta[property="og:description"]')?.content || document.querySelector('meta[name="description"]')?.content || '';
                        return { img, video, desc };
                    }
                """)
                if dom_meta:
                    if dom_meta.get("video"):
                        media_urls.append(dom_meta["video"])
                        post_type = "video"
                    elif dom_meta.get("img"):
                        media_urls.append(dom_meta["img"])
                        post_type = "photo"
                    if not caption and dom_meta.get("desc"):
                        caption = dom_meta["desc"]
                        hashtags = re.findall(r"#(\w+)", caption)
                        mentions = re.findall(r"@(\w+)", caption)
            except Exception as ex_dom:
                self.logger.warning(f"DOM metadata fallback failed for post {shortcode}: {ex_dom}")

        media_urls = [m for m in media_urls if m]
        
        # Build MediaItem objects (paths relative to target post directory)
        media_list = []
        for m_idx, m_url in enumerate(media_urls):
            m_item_type = "video" if (".mp4" in m_url.lower() or post_type in ("video", "reel")) else "image"
            ext = get_file_extension(m_url)
            media_list.append(MediaItem(
                media_index=m_idx,
                media_type=m_item_type,
                media_url=m_url,
                local_path=f"media/{post_id}_{m_idx}.{ext}",
                width=node.get("original_width"),
                height=node.get("original_height"),
                duration_sec=node.get("video_duration") if m_item_type == "video" else None
            ))
            
        # 2. Fetch post likers
        self.logger.info(f"Fetching likers for post {shortcode}...")
        js_likers_script = """
        async (mediaId) => {
            try {
                const csrfToken = document.cookie.match(/csrftoken=([^;]+)/)?.[1] || "";
                const res = await fetch(`/api/v1/media/${mediaId}/likers/`, {
                    headers: {
                        'x-ig-app-id': '936619743392459',
                        'x-csrftoken': csrfToken
                    }
                });
                const text = await res.text();
                if (res.status === 200 && text && (text.trim().startsWith('{') || text.trim().startsWith('['))) {
                    return { "status": 200, "data": JSON.parse(text) };
                }
                return { "status": res.status, "error": text.slice(0, 300) };
            } catch (e) {
                return { "status": 500, "error": e.toString() };
            }
        }
        """
        
        likers_list = []
        likers_res = safe_evaluate(page, js_likers_script, post_id)
        if likers_res.get("status") == 200:
            likers_data = likers_res.get("data", {}).get("users", [])
            for liker in likers_data:
                likers_list.append(Liker(
                    username=liker.get("username"),
                    full_name=liker.get("full_name"),
                    user_id=str(liker.get("pk", "0")),
                    profile_pic_url=liker.get("profile_pic_url")
                ))
                
        page.wait_for_timeout(random.randint(500, 1000))
        
        # 3. Fetch comments
        self.logger.info(f"Fetching comments for post {shortcode}...")
        comments_list = []
        
        js_comments_script = """
        async (args) => {
            try {
                const [postId, cursor] = args;
                const csrfToken = document.cookie.match(/csrftoken=([^;]+)/)?.[1] || "";
                let url = `/api/v1/media/${postId}/comments/?can_support_threading=true`;
                if (cursor) {
                    url += `&min_id=${encodeURIComponent(cursor)}`;
                }
                const res = await fetch(url, {
                    headers: {
                        'x-ig-app-id': '936619743392459',
                        'x-csrftoken': csrfToken,
                        'x-requested-with': 'XMLHttpRequest'
                    }
                });
                const text = await res.text();
                if (text && (text.trim().startsWith('<!') || text.includes('/accounts/login') || text.includes('checkpoint_required'))) {
                    return { "status": 401, "error": "Instagram login wall or checkpoint encountered" };
                }
                if (res.status === 200 && text && (text.trim().startsWith('{') || text.trim().startsWith('['))) {
                    return { "status": 200, "data": JSON.parse(text) };
                }
                if (cursor) {
                    let fallbackUrl = `/api/v1/media/${postId}/comments/?can_support_threading=true&max_id=${encodeURIComponent(cursor)}`;
                    const res2 = await fetch(fallbackUrl, {
                        headers: {
                            'x-ig-app-id': '936619743392459',
                            'x-csrftoken': csrfToken,
                            'x-requested-with': 'XMLHttpRequest'
                        }
                    });
                    const text2 = await res2.text();
                    if (text2 && (text2.trim().startsWith('<!') || text2.includes('/accounts/login') || text2.includes('checkpoint_required'))) {
                        return { "status": 401, "error": "Instagram login wall or checkpoint encountered" };
                    }
                    if (res2.status === 200 && text2 && (text2.trim().startsWith('{') || text2.trim().startsWith('['))) {
                        return { "status": 200, "data": JSON.parse(text2) };
                    }
                }
                return { "status": res.status, "error": text.slice(0, 300) };
            } catch (e) {
                return { "status": 500, "error": e.toString() };
            }
        }
        """
        
        js_replies_script = """
        async (args) => {
            try {
                const [postId, commentId] = args;
                const csrfToken = document.cookie.match(/csrftoken=([^;]+)/)?.[1] || "";
                const res = await fetch(`/api/v1/media/${postId}/comments/${commentId}/child_comments/`, {
                    headers: {
                        'x-ig-app-id': '936619743392459',
                        'x-csrftoken': csrfToken,
                        'x-requested-with': 'XMLHttpRequest'
                    }
                });
                const text = await res.text();
                if (text && (text.trim().startsWith('<!') || text.includes('/accounts/login') || text.includes('checkpoint_required'))) {
                    return { "status": 401, "error": "Instagram login wall or checkpoint encountered" };
                }
                if (res.status === 200 && text && (text.trim().startsWith('{') || text.trim().startsWith('['))) {
                    return { "status": 200, "data": JSON.parse(text) };
                }
                return { "status": res.status, "error": text.slice(0, 300) };
            } catch (e) {
                return { "status": 500, "error": e.toString() };
            }
        }
        """
        
        all_comments_data = []
        next_cursor = None
        max_comment_pages = max(10, (self.max_comments + 23) // 24) if self.max_comments < 999999 else 1000
        
        for comment_page in range(max_comment_pages):
            comments_res = safe_evaluate(page, js_comments_script, [post_id, next_cursor])
            if comments_res.get("status") in (401, 403, 429) or ("login" in str(comments_res.get("error", "")).lower()):
                raise DetectionError(f"Worker session blocked/flagged while fetching comments page {comment_page + 1} for post {shortcode}")
                
            if comments_res.get("status") != 200:
                break
                
            page_data = comments_res.get("data", {})
            page_comments = page_data.get("comments", []) or page_data.get("preview_comments", [])
            if not page_comments:
                break
            all_comments_data.extend(page_comments)
            self.logger.info(f"  Comments page {comment_page + 1}: got {len(page_comments)} comments (total: {len(all_comments_data)}, target: {self.max_comments})")
            
            if len(all_comments_data) >= self.max_comments:
                break
                
            next_cursor = page_data.get("next_min_id") or page_data.get("next_max_id") or page_data.get("next_cursor")
            if not next_cursor:
                break
            page.wait_for_timeout(random.randint(500, 1000))

        # DOM Comments Fallback if API returned 0 comments
        if not all_comments_data and page:
            self.logger.info(f"API returned 0 comments for post {shortcode}. Executing DOM comments fallback...")
            try:
                dom_comments = safe_evaluate(page, """
                () => {
                    const comments = [];
                    const listItems = Array.from(document.querySelectorAll('article ul li, div[role="dialog"] ul li, ul[class*="x1qjc9v5"] > div > li, ul > div > li, ul > li'));
                    for (const li of listItems) {
                        const userEl = li.querySelector('h3, h2, a[role="link"]:not([href*="/explore/"]):not([href*="/p/"])');
                        const textEl = li.querySelector('span[dir="auto"], span._ap3a, span.x193iq5w, div > span');
                        const timeEl = li.querySelector('time');
                        if (userEl && textEl && textEl.innerText.trim()) {
                            const uname = userEl.innerText.trim();
                            const ctext = textEl.innerText.trim();
                            if (uname && ctext && !comments.some(c => c.text === ctext && c.user.username === uname)) {
                                comments.push({
                                    pk: 'dom_' + Math.abs(uname.split('').reduce((a,b)=>{a=((a<<5)-a)+b.charCodeAt(0);return a&a},0)) + '_' + comments.length,
                                    text: ctext,
                                    created_at: timeEl ? timeEl.getAttribute('datetime') : null,
                                    comment_like_count: 0,
                                    user: {
                                        username: uname,
                                        pk: '0',
                                        profile_pic_url: null,
                                        is_verified: false
                                    },
                                    child_comment_count: 0
                                });
                            }
                        }
                    }
                    return comments;
                }
                """)
                if dom_comments:
                    self.logger.info(f"DOM fallback extracted {len(dom_comments)} comments for post {shortcode}")
                    all_comments_data.extend(dom_comments)
            except Exception as ex_dom_cmt:
                self.logger.debug(f"DOM comments fallback note: {ex_dom_cmt}")
            
        if all_comments_data:
            all_comments_data = sorted(all_comments_data, key=lambda x: x.get("comment_like_count", 0), reverse=True)
            
            for c in all_comments_data[:self.max_comments]:
                user_info = c.get("user", {})
                is_reply = c.get("parent_comment_id") is not None
                c_text = c.get("text", "")
                c_mentions = re.findall(r"@(\w+)", c_text)
                child_comment_count = c.get("child_comment_count", 0)
                comment_pk = str(c.get("pk"))
                
                replies_list = []
                if not is_reply and child_comment_count > 0:
                    replies_res = safe_evaluate(page, js_replies_script, [post_id, comment_pk])
                    if replies_res.get("status") == 200:
                        child_comments = replies_res.get("data", {}).get("child_comments", [])
                        if child_comments:
                            child_comment_count = len(child_comments)
                            child_comments = sorted(child_comments, key=lambda x: x.get("comment_like_count", 0), reverse=True)
                            
                            for r in child_comments:
                                r_user = r.get("user", {})
                                r_text = r.get("text", "")
                                r_pk = str(r.get("pk"))
                                
                                replied_to = user_info.get("username", "unknown")
                                r_mentions = re.findall(r"@(\w+)", r_text)
                                if r_mentions:
                                    replied_to = r_mentions[0]
                                    
                                r_media = extract_comment_media(r, r_pk)
                                replies_list.append(Reply(
                                    reply_id=r_pk,
                                    username=r_user.get("username", "unknown"),
                                    user_id=str(r_user.get("pk", "0")),
                                    profile_pic_url=r_user.get("profile_pic_url"),
                                    text=r_text,
                                    posted_at=format_iso_timestamp(r.get("created_at")),
                                    like_count=r.get("comment_like_count", 0),
                                    replied_to_user=replied_to,
                                    media_url=r_media["media_url"],
                                    media_local_path=r_media["media_local_path"],
                                    gif_url=r_media["gif_url"],
                                    gif_local_path=r_media["gif_local_path"]
                                ))
                    page.wait_for_timeout(random.randint(500, 1000))
                    
                c_media = extract_comment_media(c, comment_pk)
                comments_list.append(Comment(
                    comment_id=comment_pk,
                    username=user_info.get("username", "unknown"),
                    user_id=str(user_info.get("pk", "0")),
                    profile_pic_url=user_info.get("profile_pic_url"),
                    is_verified=user_info.get("is_verified", False),
                    is_author=user_info.get("username") == target_username,
                    text=c_text,
                    posted_at=format_iso_timestamp(c.get("created_at")),
                    like_count=c.get("comment_like_count", 0),
                    reply_count=child_comment_count,
                    is_reply=is_reply,
                    parent_comment_id=str(c.get("parent_comment_id")) if is_reply else None,
                    mentions=c_mentions,
                    replies=replies_list,
                    media_url=c_media["media_url"],
                    media_local_path=c_media["media_local_path"],
                    gif_url=c_media["gif_url"],
                    gif_local_path=c_media["gif_local_path"]
                ))
                self.stats["comments_scraped"] += 1
                
        # Engagement and Take Time
        like_count = node.get("like_count", 0)
        if not like_count:
            like_count = node.get("edge_media_preview_like", {}).get("count", 0) or node.get("edge_liked_by", {}).get("count", 0)

        comment_count = node.get("comment_count", 0)
        if not comment_count:
            comment_count = node.get("edge_media_to_comment", {}).get("count", 0)

        posted_time = node.get("taken_at_timestamp") or node.get("taken_at")

        # Parse og:description caption pattern if caption contains engagement/meta text
        if caption and ("likes" in caption.lower() or "comments" in caption.lower() or "- " in caption):
            likes_match = re.search(r'([\d,.]+[KMkm]*)\s+likes', caption, re.IGNORECASE)
            comments_match = re.search(r'([\d,.]+[KMkm]*)\s+comments', caption, re.IGNORECASE)
            date_match = re.search(r'on\s+([A-Za-z]+\s+\d{1,2},\s+\d{4})', caption, re.IGNORECASE)
            clean_cap_match = re.search(r':\s*["\u201c](.*?)["\u201d]?\s*$', caption, re.DOTALL)

            if likes_match and not like_count:
                like_count = parse_count_str(likes_match.group(1))
            if comments_match and not comment_count:
                comment_count = parse_count_str(comments_match.group(1))
            if date_match and not posted_time:
                posted_time = date_match.group(1)
            if clean_cap_match and clean_cap_match.group(1).strip():
                caption = clean_cap_match.group(1).strip()
                hashtags = re.findall(r"#(\w+)", caption)
                mentions = re.findall(r"@(\w+)", caption)

        engagement = Engagement(
            like_count=like_count,
            comment_count=comment_count,
            share_count=None,
            save_count=None,
            play_count=node.get("play_count") or node.get("video_play_count"),
            view_count=node.get("view_count") or node.get("video_view_count")
        )
        posted_time = node.get("taken_at_timestamp") or node.get("taken_at")
        
        # Extract Location Geotag
        loc_data = None
        raw_loc = node.get("location")
        if raw_loc and isinstance(raw_loc, dict):
            l_pk = str(raw_loc.get("pk") or raw_loc.get("id") or "")
            l_name = raw_loc.get("name")
            l_lat = raw_loc.get("lat") or raw_loc.get("latitude")
            l_lng = raw_loc.get("lng") or raw_loc.get("longitude")
            l_city = raw_loc.get("city")
            l_address = raw_loc.get("address")
            try:
                l_lat = float(l_lat) if l_lat is not None else None
            except (ValueError, TypeError):
                l_lat = None
            try:
                l_lng = float(l_lng) if l_lng is not None else None
            except (ValueError, TypeError):
                l_lng = None
            loc_data = LocationData(
                name=l_name,
                place_id=l_pk if l_pk else None,
                latitude=l_lat,
                longitude=l_lng,
                city=l_city,
                street_address=l_address
            )

        post_obj = Post(
            post_id=post_id,
            post_url=post_url,
            post_type=post_type,
            caption=caption,
            hashtags=hashtags,
            mentions=mentions,
            posted_at=format_iso_timestamp(posted_time),
            engagement=engagement,
            media=media_list,
            location=loc_data,
            comments=comments_list,
            likers=likers_list
        )
        self.stats["posts_scraped"] += 1
        return post_obj

    def scrape_stories(self, user_id: str, username: str, page=None) -> List[StoryItem]:
        """Scrape active 24-hour ephemeral stories for target Instagram user."""
        if page is None:
            from scrapling.engines._browsers._controllers import DynamicSession
            kwargs = self.get_fetcher_kwargs()
            res_items: List[StoryItem] = []
            def action(p):
                nonlocal res_items
                p.wait_for_timeout(2000)
                res_items = self.scrape_stories(user_id, username, page=p)
            try:
                with DynamicSession(**kwargs) as session:
                    session.fetch(f"https://www.instagram.com/{username}/", page_action=action)
            except Exception as e:
                self.logger.warning(f"Session error scraping stories for @{username}: {e}")
            return res_items

        self.logger.info(f"Scraping active 24h stories for @{username} (ID: {user_id})...")
        js_stories_script = """
        async (userId) => {
            try {
                const csrfToken = document.cookie.match(/csrftoken=([^;]+)/)?.[1] || "";
                const res = await fetch(`/api/v1/feed/reels_media/?user_ids=${userId}`, {
                    headers: {
                        'x-ig-app-id': '936619743392459',
                        'x-csrftoken': csrfToken
                    }
                });
                const text = await res.text();
                if (res.status === 200 && text && (text.trim().startsWith('{') || text.trim().startsWith('['))) {
                    return { "status": 200, "data": JSON.parse(text) };
                }
                return { "status": res.status, "error": text.slice(0, 300) };
            } catch (e) {
                return { "status": 500, "error": e.toString() };
            }
        }
        """
        stories_list: List[StoryItem] = []
        try:
            res = page.evaluate(js_stories_script, str(user_id))
            if res.get("status") == 200:
                data = res.get("data", {})
                reels = data.get("reels", {}) or {}
                user_reel = reels.get(str(user_id)) or {}
                if not user_reel and data.get("reels_media"):
                    user_reel = data["reels_media"][0] if data["reels_media"] else {}
                
                raw_items = user_reel.get("items", []) or []
                self.logger.info(f"Found {len(raw_items)} active stories for @{username}")
                
                for it in raw_items:
                    s_id = str(it.get("pk") or it.get("id"))
                    is_vid = (it.get("media_type") == 2 or bool(it.get("video_versions")))
                    m_type = "video" if is_vid else "photo"
                    
                    m_url = None
                    if is_vid and it.get("video_versions"):
                        m_url = it["video_versions"][0].get("url")
                    elif it.get("image_versions2", {}).get("candidates"):
                        m_url = it["image_versions2"]["candidates"][0].get("url")
                        
                    if not m_url:
                        continue
                        
                    exp_at = format_iso_timestamp(it.get("expiring_at")) if it.get("expiring_at") else None
                    p_at = format_iso_timestamp(it.get("taken_at")) if it.get("taken_at") else None
                    cap = it.get("caption", {}).get("text") if isinstance(it.get("caption"), dict) else None
                    
                    mentions = [m.get("user", {}).get("username") for m in it.get("reel_mentions", []) if isinstance(m, dict) and m.get("user")]
                    links = [l.get("url") for l in it.get("story_cta", []) if isinstance(l, dict) and l.get("url")]
                    
                    ext = get_file_extension(m_url)
                    stories_list.append(StoryItem(
                        story_id=s_id,
                        media_type=m_type,
                        media_url=m_url,
                        local_path=f"stories/media/{s_id}.{ext}",
                        expiring_at=exp_at,
                        posted_at=p_at,
                        caption=cap,
                        story_mentions=mentions,
                        story_links=links,
                        duration_sec=it.get("video_duration") if is_vid else None
                    ))
            else:
                self.logger.warning(f"Failed to fetch stories for @{username}: {res}")
        except Exception as e:
            self.logger.warning(f"Error extracting stories for @{username}: {e}")
            
        return stories_list

    def scrape_highlights(self, user_id: str, username: str, page=None) -> List[HighlightAlbum]:
        """Scrape permanent story highlight albums for target Instagram user."""
        if page is None:
            from scrapling.engines._browsers._controllers import DynamicSession
            kwargs = self.get_fetcher_kwargs()
            res_items: List[HighlightAlbum] = []
            def action(p):
                nonlocal res_items
                p.wait_for_timeout(2000)
                res_items = self.scrape_highlights(user_id, username, page=p)
            try:
                with DynamicSession(**kwargs) as session:
                    session.fetch(f"https://www.instagram.com/{username}/", page_action=action)
            except Exception as e:
                self.logger.warning(f"Session error scraping highlights for @{username}: {e}")
            return res_items

        self.logger.info(f"Scraping highlight albums for @{username} (ID: {user_id})...")
        js_tray_script = """
        async (userId) => {
            try {
                const csrfToken = document.cookie.match(/csrftoken=([^;]+)/)?.[1] || "";
                const res = await fetch(`/api/v1/highlights/${userId}/highlights_tray/`, {
                    headers: {
                        'x-ig-app-id': '936619743392459',
                        'x-csrftoken': csrfToken
                    }
                });
                const text = await res.text();
                if (res.status === 200 && text && (text.trim().startsWith('{') || text.trim().startsWith('['))) {
                    return { "status": 200, "data": JSON.parse(text) };
                }
                return { "status": res.status, "error": text.slice(0, 300) };
            } catch (e) {
                return { "status": 500, "error": e.toString() };
            }
        }
        """
        js_hl_media_script = """
        async (hlId) => {
            try {
                const csrfToken = document.cookie.match(/csrftoken=([^;]+)/)?.[1] || "";
                const res = await fetch(`/api/v1/feed/reels_media/?user_ids=${hlId}`, {
                    headers: {
                        'x-ig-app-id': '936619743392459',
                        'x-csrftoken': csrfToken
                    }
                });
                const text = await res.text();
                if (res.status === 200 && text && (text.trim().startsWith('{') || text.trim().startsWith('['))) {
                    return { "status": 200, "data": JSON.parse(text) };
                }
                return { "status": res.status, "error": text.slice(0, 300) };
            } catch (e) {
                return { "status": 500, "error": e.toString() };
            }
        }
        """
        highlights_list: List[HighlightAlbum] = []
        try:
            tray_res = page.evaluate(js_tray_script, str(user_id))
            if tray_res.get("status") == 200:
                tray_items = tray_res.get("data", {}).get("tray", []) or []
                self.logger.info(f"Found {len(tray_items)} highlight albums for @{username}")
                
                for tray in tray_items:
                    hl_id = str(tray.get("id"))
                    title = tray.get("title", "Highlight")
                    cover_url = tray.get("cover_media", {}).get("cropped_image_version", {}).get("url")
                    m_count = tray.get("media_count", 0)
                    
                    album_stories: List[StoryItem] = []
                    # Fetch media items inside this highlight album
                    hl_media_res = page.evaluate(js_hl_media_script, hl_id)
                    if hl_media_res.get("status") == 200:
                        hl_data = hl_media_res.get("data", {})
                        reels = hl_data.get("reels", {}) or {}
                        hl_reel = reels.get(hl_id) or (hl_data.get("reels_media", [{}])[0] if hl_data.get("reels_media") else {})
                        raw_items = hl_reel.get("items", []) or []
                        
                        clean_title = re.sub(r'[<>:"/\\|?*]', '_', title).strip() or "Album"
                        for it in raw_items:
                            s_id = str(it.get("pk") or it.get("id"))
                            is_vid = (it.get("media_type") == 2 or bool(it.get("video_versions")))
                            m_type = "video" if is_vid else "photo"
                            m_url = it["video_versions"][0].get("url") if (is_vid and it.get("video_versions")) else (it.get("image_versions2", {}).get("candidates", [{}])[0].get("url"))
                            if not m_url:
                                continue
                            ext = get_file_extension(m_url)
                            album_stories.append(StoryItem(
                                story_id=s_id,
                                media_type=m_type,
                                media_url=m_url,
                                local_path=f"highlights/{clean_title}/{s_id}.{ext}",
                                posted_at=format_iso_timestamp(it.get("taken_at")) if it.get("taken_at") else None,
                                caption=it.get("caption", {}).get("text") if isinstance(it.get("caption"), dict) else None,
                                duration_sec=it.get("video_duration") if is_vid else None
                            ))
                            
                    highlights_list.append(HighlightAlbum(
                        highlight_id=hl_id,
                        title=title,
                        cover_media_url=cover_url,
                        media_count=m_count,
                        stories=album_stories
                    ))
                    page.wait_for_timeout(random.randint(400, 1000))
            else:
                self.logger.warning(f"Failed to fetch highlights tray for @{username}: {tray_res}")
        except Exception as e:
            self.logger.warning(f"Error extracting highlights for @{username}: {e}")
            
        return highlights_list

    def scrape_followers(self, user_id: str, username: str, page=None, max_followers: int = 50) -> List[UserNetworkItem]:
        """Scrape followers list for target Instagram user up to max_followers."""
        if page is None:
            from scrapling.engines._browsers._controllers import DynamicSession
            kwargs = self.get_fetcher_kwargs()
            res_items: List[UserNetworkItem] = []
            def action(p):
                nonlocal res_items
                p.wait_for_timeout(2000)
                res_items = self.scrape_followers(user_id, username, page=p, max_followers=max_followers)
            try:
                with DynamicSession(**kwargs) as session:
                    session.fetch(f"https://www.instagram.com/{username}/", page_action=action)
            except Exception as e:
                self.logger.warning(f"Session error scraping followers for @{username}: {e}")
            return res_items

        self.logger.info(f"Scraping up to {max_followers} followers for @{username} (ID: {user_id})...")
        
        # Ensure user_id is numeric, otherwise resolve it in page context
        if not user_id or not str(user_id).isdigit() or str(user_id) == "0":
            try:
                js_resolve = """
                (uname) => {
                    const metaOwner = document.querySelector('meta[property="instapp:owner_user_id"]')?.getAttribute('content');
                    if (metaOwner && /^\\d+$/.test(metaOwner)) return metaOwner;
                    const html = document.documentElement.innerHTML;
                    const m = html.match(/"instapp:owner_user_id"\\s+content="(\\d+)"/i) ||
                              html.match(/"owner":{"id":"(\\d+)"/i) ||
                              html.match(/"user_id":"(\\d+)"/i) ||
                              html.match(/"profilePage_(\\d+)"/i) ||
                              html.match(new RegExp(`"id":"(\\\\d+)","username":"${uname}"`, "i"));
                    if (m && m[1]) return m[1];
                    return "";
                }
                """
                found_uid = page.evaluate(js_resolve, username)
                if found_uid and str(found_uid).isdigit():
                    user_id = str(found_uid)
                    self.logger.info(f"Resolved numeric user_id for @{username}: {user_id}")
            except Exception as re_err:
                self.logger.debug(f"Could not resolve numeric user_id: {re_err}")

        followers: List[UserNetworkItem] = []
        js_followers_script = """
        async (args) => {
            const { userId, maxUsers } = args;
            if (!userId || userId === "0" || !/^\\d+$/.test(userId)) return [];
            let users = [];
            let maxId = "";
            let hasMore = true;
            const csrfToken = document.cookie.match(/csrftoken=([^;]+)/)?.[1] || "";
            while (hasMore && users.length < maxUsers) {
                try {
                    const url = `/api/v1/friendships/${userId}/followers/?count=50${maxId ? `&max_id=${maxId}` : ''}`;
                    const res = await fetch(url, {
                        headers: {
                            'x-ig-app-id': '936619743392459',
                            'x-csrftoken': csrfToken
                        }
                    });
                    if (res.status !== 200) break;
                    const json = await res.json();
                    const batch = json.users || [];
                    if (!batch.length) break;
                    users = users.concat(batch);
                    maxId = json.next_max_id || "";
                    hasMore = Boolean(json.big_list || maxId);
                    if (!maxId || users.length >= maxUsers) break;
                } catch (e) {
                    break;
                }
            }
            return users.slice(0, maxUsers);
        }
        """
        try:
            raw_users = page.evaluate(js_followers_script, {"userId": str(user_id), "maxUsers": max_followers}) or []
            if raw_users:
                self.logger.info(f"Retrieved {len(raw_users)} followers via API for @{username}")
                for u in raw_users:
                    u_name = u.get("username") or ""
                    full_name = u.get("full_name") or u_name
                    if not u_name and full_name:
                        u_name = full_name
                    if u_name:
                        followers.append(UserNetworkItem(
                            user_id=str(u.get("pk") or u.get("id") or u_name),
                            username=u_name,
                            full_name=full_name,
                            profile_pic_url=u.get("profile_pic_url"),
                            is_verified=bool(u.get("is_verified")),
                            is_private=bool(u.get("is_private")),
                            relationship_type="follower",
                            scraped_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
                        ))
        except Exception as e:
            self.logger.warning(f"Error scraping followers via API for @{username}: {e}")

        # DOM modal fallback if API yielded no followers
        if not followers:
            self.logger.info(f"Friendships API returned 0 followers. Attempting DOM modal extraction for @{username}...")
            try:
                flw_link_sel = f'a[href*="/{username}/followers/"], a[href$="/followers/"], a[href*="followers"]'
                link_loc = page.locator(flw_link_sel)
                if link_loc.count() > 0:
                    link_loc.first.click()
                    page.wait_for_timeout(2500)
                    
                    js_dom_followers = """
                    async (maxCount) => {
                        const results = [];
                        const dialog = document.querySelector('div[role="dialog"]');
                        if (!dialog) return results;
                        const scrollContainer = dialog.querySelector('div[style*="overflow"], div._aano, div.x1n2onr6') || dialog;
                        
                        let rounds = 0;
                        while (results.length < maxCount && rounds < 10) {
                            rounds++;
                            const rows = dialog.querySelectorAll('a[role="link"][href^="/"]');
                            rows.forEach(a => {
                                if (results.length >= maxCount) return;
                                const href = a.getAttribute('href') || "";
                                const uname = href.replace(/^\\/+|\\/+$/g, '').split('/')[0].split('?')[0];
                                if (!uname || ['explore', 'direct', 'reels', 'stories'].includes(uname.toLowerCase())) return;
                                
                                const card = a.closest('div.x1dm5hii') || a.parentElement?.parentElement;
                                let fullName = "";
                                if (card) {
                                    const spans = Array.from(card.querySelectorAll('span'));
                                    for (const s of spans) {
                                        const t = s.textContent?.trim() || "";
                                        if (t && t.toLowerCase() !== uname.toLowerCase() && !['Follow', 'Following', 'Remove'].includes(t)) {
                                            fullName = t;
                                            break;
                                        }
                                    }
                                }
                                const img = a.querySelector('img')?.getAttribute('src') || card?.querySelector('img')?.getAttribute('src') || "";
                                const isVerified = Boolean(card?.querySelector('svg[aria-label*="Verified"]'));
                                
                                if (!results.some(r => r.username.toLowerCase() === uname.toLowerCase())) {
                                    results.push({
                                        username: uname,
                                        fullName: fullName || uname,
                                        pfp: img,
                                        isVerified: isVerified
                                    });
                                }
                            });
                            if (results.length >= maxCount) break;
                            scrollContainer.scrollBy(0, 1000);
                            await new Promise(r => setTimeout(r, 1000));
                        }
                        return results;
                    }
                    """
                    dom_items = page.evaluate(js_dom_followers, max_followers) or []
                    for di in dom_items:
                        followers.append(UserNetworkItem(
                            user_id=str(di.get("username")),
                            username=str(di.get("username")),
                            full_name=di.get("fullName") or di.get("username"),
                            profile_pic_url=di.get("pfp"),
                            is_verified=bool(di.get("isVerified")),
                            relationship_type="follower",
                            scraped_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
                        ))
                    self.logger.info(f"DOM modal extracted {len(followers)} followers for @{username}")
                    # Close dialog by clicking close button or pressing Escape
                    try:
                        page.keyboard.press("Escape")
                    except Exception:
                        pass
            except Exception as dome:
                self.logger.debug(f"Instagram DOM followers modal extraction error: {dome}")
            
        return followers

    def scrape_following(self, user_id: str, username: str, page=None, max_following: int = 50) -> List[UserNetworkItem]:
        """Scrape following list for target Instagram user up to max_following."""
        if page is None:
            from scrapling.engines._browsers._controllers import DynamicSession
            kwargs = self.get_fetcher_kwargs()
            res_items: List[UserNetworkItem] = []
            def action(p):
                nonlocal res_items
                p.wait_for_timeout(2000)
                res_items = self.scrape_following(user_id, username, page=p, max_following=max_following)
            try:
                with DynamicSession(**kwargs) as session:
                    session.fetch(f"https://www.instagram.com/{username}/", page_action=action)
            except Exception as e:
                self.logger.warning(f"Session error scraping following for @{username}: {e}")
            return res_items

        self.logger.info(f"Scraping up to {max_following} following for @{username} (ID: {user_id})...")
        
        # Ensure user_id is numeric, otherwise resolve it in page context
        if not user_id or not str(user_id).isdigit() or str(user_id) == "0":
            try:
                js_resolve = """
                (uname) => {
                    const metaOwner = document.querySelector('meta[property="instapp:owner_user_id"]')?.getAttribute('content');
                    if (metaOwner && /^\\d+$/.test(metaOwner)) return metaOwner;
                    const html = document.documentElement.innerHTML;
                    const m = html.match(/"instapp:owner_user_id"\\s+content="(\\d+)"/i) ||
                              html.match(/"owner":{"id":"(\\d+)"/i) ||
                              html.match(/"user_id":"(\\d+)"/i) ||
                              html.match(/"profilePage_(\\d+)"/i) ||
                              html.match(new RegExp(`"id":"(\\\\d+)","username":"${uname}"`, "i"));
                    if (m && m[1]) return m[1];
                    return "";
                }
                """
                found_uid = page.evaluate(js_resolve, username)
                if found_uid and str(found_uid).isdigit():
                    user_id = str(found_uid)
                    self.logger.info(f"Resolved numeric user_id for @{username}: {user_id}")
            except Exception as re_err:
                self.logger.debug(f"Could not resolve numeric user_id: {re_err}")

        following: List[UserNetworkItem] = []
        js_following_script = """
        async (args) => {
            const { userId, maxUsers } = args;
            if (!userId || userId === "0" || !/^\\d+$/.test(userId)) return [];
            let users = [];
            let maxId = "";
            let hasMore = true;
            const csrfToken = document.cookie.match(/csrftoken=([^;]+)/)?.[1] || "";
            while (hasMore && users.length < maxUsers) {
                try {
                    const url = `/api/v1/friendships/${userId}/following/?count=50${maxId ? `&max_id=${maxId}` : ''}`;
                    const res = await fetch(url, {
                        headers: {
                            'x-ig-app-id': '936619743392459',
                            'x-csrftoken': csrfToken
                        }
                    });
                    if (res.status !== 200) break;
                    const json = await res.json();
                    const batch = json.users || [];
                    if (!batch.length) break;
                    users = users.concat(batch);
                    maxId = json.next_max_id || "";
                    hasMore = Boolean(json.big_list || maxId);
                    if (!maxId || users.length >= maxUsers) break;
                } catch (e) {
                    break;
                }
            }
            return users.slice(0, maxUsers);
        }
        """
        try:
            raw_users = page.evaluate(js_following_script, {"userId": str(user_id), "maxUsers": max_following}) or []
            if raw_users:
                self.logger.info(f"Retrieved {len(raw_users)} following accounts via API for @{username}")
                for u in raw_users:
                    u_name = u.get("username") or ""
                    full_name = u.get("full_name") or u_name
                    if not u_name and full_name:
                        u_name = full_name
                    if u_name:
                        following.append(UserNetworkItem(
                            user_id=str(u.get("pk") or u.get("id") or u_name),
                            username=u_name,
                            full_name=full_name,
                            profile_pic_url=u.get("profile_pic_url"),
                            is_verified=bool(u.get("is_verified")),
                            is_private=bool(u.get("is_private")),
                            relationship_type="following",
                            scraped_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
                        ))
        except Exception as e:
            self.logger.warning(f"Error scraping following accounts via API for @{username}: {e}")

        # DOM modal fallback if API yielded no following
        if not following:
            self.logger.info(f"Friendships API returned 0 following. Attempting DOM modal extraction for @{username}...")
            try:
                flg_link_sel = f'a[href*="/{username}/following/"], a[href$="/following/"], a[href*="following"]'
                link_loc = page.locator(flg_link_sel)
                if link_loc.count() > 0:
                    link_loc.first.click()
                    page.wait_for_timeout(2500)
                    
                    js_dom_following = """
                    async (maxCount) => {
                        const results = [];
                        const dialog = document.querySelector('div[role="dialog"]');
                        if (!dialog) return results;
                        const scrollContainer = dialog.querySelector('div[style*="overflow"], div._aano, div.x1n2onr6') || dialog;
                        
                        let rounds = 0;
                        while (results.length < maxCount && rounds < 10) {
                            rounds++;
                            const rows = dialog.querySelectorAll('a[role="link"][href^="/"]');
                            rows.forEach(a => {
                                if (results.length >= maxCount) return;
                                const href = a.getAttribute('href') || "";
                                const uname = href.replace(/^\\/+|\\/+$/g, '').split('/')[0].split('?')[0];
                                if (!uname || ['explore', 'direct', 'reels', 'stories'].includes(uname.toLowerCase())) return;
                                
                                const card = a.closest('div.x1dm5hii') || a.parentElement?.parentElement;
                                let fullName = "";
                                if (card) {
                                    const spans = Array.from(card.querySelectorAll('span'));
                                    for (const s of spans) {
                                        const t = s.textContent?.trim() || "";
                                        if (t && t.toLowerCase() !== uname.toLowerCase() && !['Follow', 'Following', 'Remove'].includes(t)) {
                                            fullName = t;
                                            break;
                                        }
                                    }
                                }
                                const img = a.querySelector('img')?.getAttribute('src') || card?.querySelector('img')?.getAttribute('src') || "";
                                const isVerified = Boolean(card?.querySelector('svg[aria-label*="Verified"]'));
                                
                                if (!results.some(r => r.username.toLowerCase() === uname.toLowerCase())) {
                                    results.push({
                                        username: uname,
                                        fullName: fullName || uname,
                                        pfp: img,
                                        isVerified: isVerified
                                    });
                                }
                            });
                            if (results.length >= maxCount) break;
                            scrollContainer.scrollBy(0, 1000);
                            await new Promise(r => setTimeout(r, 1000));
                        }
                        return results;
                    }
                    """
                    dom_items = page.evaluate(js_dom_following, max_following) or []
                    for di in dom_items:
                        following.append(UserNetworkItem(
                            user_id=str(di.get("username")),
                            username=str(di.get("username")),
                            full_name=di.get("fullName") or di.get("username"),
                            profile_pic_url=di.get("pfp"),
                            is_verified=bool(di.get("isVerified")),
                            relationship_type="following",
                            scraped_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
                        ))
                    self.logger.info(f"DOM modal extracted {len(following)} following accounts for @{username}")
                    try:
                        page.keyboard.press("Escape")
                    except Exception:
                        pass
            except Exception as dome:
                self.logger.debug(f"Instagram DOM following modal extraction error: {dome}")
            
        return following

