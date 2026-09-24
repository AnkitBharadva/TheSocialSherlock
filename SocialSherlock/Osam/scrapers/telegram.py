import os
import re
import random
import logging
from datetime import datetime, timezone
from typing import List, Dict, Any, Tuple, Optional
from urllib.parse import urlparse

from models.profile import UserProfile, Identity, BioStats
from models.post import Post, Engagement, MediaItem, Liker, DocumentItem, PollData, PollOption, LocationData
from models.comment import Comment, Reply
from scrapers.base import BaseScraper, ProfileNotFoundError, PrivateProfileError, DetectionError
from scrapling.engines.toolbelt.custom import Response
from utils.media import get_file_extension


def parse_count_str(val_str: Any) -> int:
    """Parse count string like '23.4K', '1.5M', '760', '250,000 members', '62 742 subscribers' into an integer."""
    if not val_str:
        return 0
    raw = re.sub(r'(\d)[\s\xa0]+(\d)', r'\1\2', str(val_str).replace(',', '').strip())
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
    """Format Unix timestamp or ISO date string into standard ISO 8601 UTC string."""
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


class TelegramScraper(BaseScraper):
    """Production-ready Telegram Channel Scraper using Playwright stealth real-user emulation.
    
    Supports dual-mode ingestion:
      1. Anonymous Public Web Preview (t.me/s/{channel}) - zero phone number or account required.
      2. Authenticated Session Mode (cookies/telegram/*.txt) - for restricted/private joined channels.
      3. Public Mirror Fallback (TGStat) - for public channels where Telegram disables web preview (/s/).
    """

    _cached_posts: Dict[str, Post] = {}

    def __init__(
        self,
        cookies_file: str = None,
        max_posts: int = 12,
        max_comments: int = 10,
        download_media: bool = True,
        output_dir: str = "./output"
    ):
        super().__init__("telegram", cookies_file, max_posts, max_comments, download_media, output_dir)

    def _extract_tgstat_posts(self, channel_name: str, max_posts: int = 20) -> Tuple[Dict[str, Post], List[str]]:
        """Fallback extractor using public TGStat mirror when Telegram disables web preview (/s/)."""
        import requests
        from bs4 import BeautifulSoup
        import dateutil.parser

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        resp = None
        for mirror_domain in ("tgstat.com", "in.tgstat.com"):
            url = f"https://{mirror_domain}/channel/@{channel_name}"
            try:
                r = requests.get(url, headers=headers, timeout=15)
                if r.status_code == 200 and "post-container" in r.text:
                    resp = r
                    break
            except Exception as e:
                self.logger.debug(f"TGStat mirror check failed for {url}: {e}")

        if not resp:
            return {}, []

        soup = BeautifulSoup(resp.text, "html.parser")
        posts_containers = soup.select(".post-container")
        parsed_posts = {}
        discovered_ids = []

        for p in posts_containers:
            post_id = None
            for a in p.find_all("a", href=True):
                m = re.search(rf"/(?:channel/@{re.escape(channel_name)}|{re.escape(channel_name)})/([0-9]+)", a["href"], re.IGNORECASE)
                if m:
                    post_id = m.group(1)
                    break
            if not post_id or post_id in parsed_posts:
                continue

            text_el = p.select_one(".post-text")
            caption_text = text_el.get_text(separator="\n", strip=True) if text_el else ""

            date_text = None
            header = p.select_one(".post-header")
            if header:
                for sm in header.find_all("small"):
                    t = sm.get_text(strip=True)
                    if t and any(c.isdigit() for c in t):
                        date_text = t
                        break
            posted_at_iso = None
            if date_text:
                try:
                    dt = dateutil.parser.parse(date_text)
                    posted_at_iso = dt.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")
                except Exception:
                    posted_at_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            else:
                posted_at_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

            views_count = 0
            v_el = p.select_one(".post-views, small:has(.uil-eye), a:has(.uil-eye)")
            if v_el:
                v_match = re.search(r"([\d.,]+)\s*([kmKM]?)", v_el.get_text(strip=True))
                if v_match:
                    val = float(v_match.group(1).replace(",", ""))
                    mult = 1000000 if v_match.group(2).upper() == "M" else (1000 if v_match.group(2).upper() == "K" else 1)
                    views_count = int(val * mult)

            shares_count = 0
            s_el = p.select_one("span:has(.uil-corner-up-right), a:has(.uil-share-alt)")
            if s_el:
                s_match = re.search(r"([\d.,]+)\s*([kmKM]?)", s_el.get_text(strip=True))
                if s_match:
                    val = float(s_match.group(1).replace(",", ""))
                    mult = 1000000 if s_match.group(2).upper() == "M" else (1000 if s_match.group(2).upper() == "K" else 1)
                    shares_count = int(val * mult)

            likes_count = 0
            reactions_breakdown = {}
            r_el = p.select_one("span:has(.uil-thumbs-up), a:has(.uil-thumbs-up)")
            if r_el:
                r_match = re.search(r"([\d.,]+)\s*([kmKM]?)", r_el.get_text(strip=True))
                if r_match:
                    val = float(r_match.group(1).replace(",", ""))
                    mult = 1000000 if r_match.group(2).upper() == "M" else (1000 if r_match.group(2).upper() == "K" else 1)
                    likes_count = int(val * mult)
                tooltip = r_el.get("data-original-title", "")
                if tooltip:
                    breakdown_matches = re.findall(r"([^\w\s\d<>-]+)\s*-\s*(\d+)", tooltip)
                    for emoji_char, c_str in breakdown_matches:
                        reactions_breakdown[emoji_char] = int(c_str)

            media_list = []
            imgs = [img.get("src") or img.get("data-src") for img in p.select(".post-body img, .post-container img") if img.get("src") or img.get("data-src")]
            post_imgs = [img for img in imgs if "channels/_50" not in img and not img.endswith("favicon.ico")]
            post_type = "text"
            if post_imgs:
                post_type = "photo"
                for m_idx, img_url in enumerate(post_imgs):
                    full_url = img_url if img_url.startswith("http") else f"https:{img_url}"
                    media_list.append(MediaItem(
                        media_index=m_idx,
                        media_type="photo",
                        media_url=full_url,
                        local_path=f"media/{post_id}_{m_idx}.jpg"
                    ))
            is_sensitive = False
            if p.select(".isPhoto, .post-img-placeholder, .post-img"):
                post_type = "photo"
                if not media_list:
                    is_sensitive = True
                    self.logger.info(f"Post @{channel_name}/{post_id} contains photo media, but Telegram blocks anonymous web CDN downloads for sensitive/violence-flagged channels.")
            elif p.select(".isVideo, video, .carousel-item, .wrapper-thumbnail"):
                post_type = "video"
                if not media_list:
                    is_sensitive = True
                    self.logger.info(f"Post @{channel_name}/{post_id} contains video media, but Telegram blocks anonymous web CDN downloads for sensitive/violence-flagged channels.")

            hashtags = re.findall(r"#(\w+)", caption_text)
            mentions = re.findall(r"@(\w+)", caption_text)

            post_obj = Post(
                post_id=str(post_id),
                post_url=f"https://t.me/{channel_name}/{post_id}",
                post_type=post_type,
                caption=caption_text,
                hashtags=hashtags,
                mentions=mentions,
                posted_at=posted_at_iso,
                engagement=Engagement(
                    view_count=views_count,
                    like_count=likes_count,
                    reactions_breakdown=reactions_breakdown,
                    share_count=shares_count,
                    comment_count=0
                ),
                media=media_list,
                documents=[],
                possibly_sensitive=is_sensitive,
                comments=[]
            )

            TelegramScraper._cached_posts[f"{channel_name}/{post_id}"] = post_obj
            parsed_posts[post_id] = post_obj
            discovered_ids.append(post_id)

        return parsed_posts, discovered_ids[:max_posts]

    def _extract_tgstat_single_post(self, channel_name: str, post_id: str) -> Optional[Post]:
        """Fetch and parse a single post from TGStat when Telegram embed returns err_message."""
        import requests
        from bs4 import BeautifulSoup
        import dateutil.parser

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        for mirror_domain in ("tgstat.com", "in.tgstat.com"):
            url = f"https://{mirror_domain}/channel/@{channel_name}/{post_id}"
            try:
                r = requests.get(url, headers=headers, timeout=15)
                if r.status_code == 200 and "post-container" in r.text:
                    soup = BeautifulSoup(r.text, "html.parser")
                    p = soup.select_one(".post-container")
                    if not p:
                        continue
                    text_el = p.select_one(".post-text")
                    caption_text = text_el.get_text(separator="\n", strip=True) if text_el else ""

                    date_text = None
                    header = p.select_one(".post-header")
                    if header:
                        for sm in header.find_all("small"):
                            t = sm.get_text(strip=True)
                            if t and any(c.isdigit() for c in t):
                                date_text = t
                                break
                    posted_at_iso = None
                    if date_text:
                        try:
                            dt = dateutil.parser.parse(date_text)
                            posted_at_iso = dt.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")
                        except Exception:
                            posted_at_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
                    else:
                        posted_at_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

                    views_count = 0
                    v_el = p.select_one(".post-views, small:has(.uil-eye), a:has(.uil-eye)")
                    if v_el:
                        v_match = re.search(r"([\d.,]+)\s*([kmKM]?)", v_el.get_text(strip=True))
                        if v_match:
                            val = float(v_match.group(1).replace(",", ""))
                            mult = 1000000 if v_match.group(2).upper() == "M" else (1000 if v_match.group(2).upper() == "K" else 1)
                            views_count = int(val * mult)

                    shares_count = 0
                    s_el = p.select_one("span:has(.uil-corner-up-right), a:has(.uil-share-alt)")
                    if s_el:
                        s_match = re.search(r"([\d.,]+)\s*([kmKM]?)", s_el.get_text(strip=True))
                        if s_match:
                            val = float(s_match.group(1).replace(",", ""))
                            mult = 1000000 if s_match.group(2).upper() == "M" else (1000 if s_match.group(2).upper() == "K" else 1)
                            shares_count = int(val * mult)

                    likes_count = 0
                    reactions_breakdown = {}
                    r_el = p.select_one("span:has(.uil-thumbs-up), a:has(.uil-thumbs-up)")
                    if r_el:
                        r_match = re.search(r"([\d.,]+)\s*([kmKM]?)", r_el.get_text(strip=True))
                        if r_match:
                            val = float(r_match.group(1).replace(",", ""))
                            mult = 1000000 if r_match.group(2).upper() == "M" else (1000 if r_match.group(2).upper() == "K" else 1)
                            likes_count = int(val * mult)
                        tooltip = r_el.get("data-original-title", "")
                        if tooltip:
                            breakdown_matches = re.findall(r"([^\w\s\d<>-]+)\s*-\s*(\d+)", tooltip)
                            for emoji_char, c_str in breakdown_matches:
                                reactions_breakdown[emoji_char] = int(c_str)

                    media_list = []
                    imgs = [img.get("src") or img.get("data-src") for img in p.select(".post-body img, .post-container img") if img.get("src") or img.get("data-src")]
                    post_imgs = [img for img in imgs if "channels/_50" not in img and not img.endswith("favicon.ico")]
                    post_type = "text"
                    if post_imgs:
                        post_type = "photo"
                        for m_idx, img_url in enumerate(post_imgs):
                            full_url = img_url if img_url.startswith("http") else f"https:{img_url}"
                            media_list.append(MediaItem(
                                media_index=m_idx,
                                media_type="photo",
                                media_url=full_url,
                                local_path=f"media/{post_id}_{m_idx}.jpg"
                            ))
                    is_sensitive = False
                    if p.select(".isPhoto, .post-img-placeholder, .post-img"):
                        post_type = "photo"
                        if not media_list:
                            is_sensitive = True
                            self.logger.info(f"Post @{channel_name}/{post_id} contains photo media, but Telegram blocks anonymous web CDN downloads for sensitive/violence-flagged channels.")
                    elif p.select(".isVideo, video, .carousel-item, .wrapper-thumbnail"):
                        post_type = "video"
                        if not media_list:
                            is_sensitive = True
                            self.logger.info(f"Post @{channel_name}/{post_id} contains video media, but Telegram blocks anonymous web CDN downloads for sensitive/violence-flagged channels.")

                    hashtags = re.findall(r"#(\w+)", caption_text)
                    mentions = re.findall(r"@(\w+)", caption_text)

                    return Post(
                        post_id=str(post_id),
                        post_url=f"https://t.me/{channel_name}/{post_id}",
                        post_type=post_type,
                        caption=caption_text,
                        hashtags=hashtags,
                        mentions=mentions,
                        posted_at=posted_at_iso,
                        engagement=Engagement(
                            view_count=views_count,
                            like_count=likes_count,
                            reactions_breakdown=reactions_breakdown,
                            share_count=shares_count,
                            comment_count=0
                        ),
                        media=media_list,
                        documents=[],
                        possibly_sensitive=is_sensitive,
                        comments=[]
                    )
            except Exception as e:
                self.logger.debug(f"TGStat single post failed for {url}: {e}")

        return None

    def _clean_channel_username(self, target: str) -> str:
        """Extract clean Telegram channel handle from username or URL."""
        t = target.strip()
        if t.startswith("http://") or t.startswith("https://"):
            parsed = urlparse(t)
            path_parts = [p for p in parsed.path.strip("/").split("/") if p]
            if path_parts:
                if path_parts[0] == "s" and len(path_parts) > 1:
                    return path_parts[1]
                return path_parts[0]
        return t.lstrip("@").strip()

    def discover_posts(self, target: str, hashtag: bool = False) -> Tuple[UserProfile, List[str]]:
        """Discover channel metadata and a list of message IDs from a Telegram channel."""
        self.stats["attempted"] += 1
        channel_name = self._clean_channel_username(target)
        preview_url = f"https://t.me/s/{channel_name}"
        self.logger.info(f"Discovering Telegram channel posts: {channel_name} via {preview_url}")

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
                # Robust navigation with timeout increase, retry, and fallback to 'commit'
                nav_success = False
                for attempt in range(1, 3):
                    try:
                        wait_mode = "domcontentloaded" if attempt == 1 else "commit"
                        nav_timeout = 35000 if attempt == 1 else 25000
                        page.goto(preview_url, wait_until=wait_mode, timeout=nav_timeout)
                        nav_success = True
                        break
                    except Exception as nav_e:
                        self.logger.warning(f"Telegram discovery navigation attempt {attempt} failed for {preview_url}: {nav_e}. Retrying...")
                        page.wait_for_timeout(random.randint(1000, 2000))

                if not nav_success:
                    # Last-ditch check: did the DOM content parse despite timeout?
                    has_dom = safe_evaluate(page, "() => !!document.querySelector('.tgme_channel_info, .tgme_page_title, .tgme_widget_message')")
                    if not has_dom:
                        raise RuntimeError(f"Failed to load Telegram preview page for @{channel_name} after multiple attempts.")

                page.wait_for_timeout(random.randint(1000, 2000))

                # Check if channel exists or is not found
                is_not_found = safe_evaluate(page, """
                    () => {
                        const bodyText = document.body ? document.body.innerText : '';
                        const notFound = bodyText.includes("Channel with username") && bodyText.includes("not found");
                        const errorBadge = document.querySelector('.tgme_page_icon_badge');
                        return notFound || (bodyText.includes("If you have Telegram, you can contact") && !document.querySelector('.tgme_channel_info'));
                    }
                """)
                if is_not_found:
                    result_container["error"] = f"Telegram channel '@{channel_name}' not found."
                    result_container["error_type"] = "ProfileNotFoundError"
                    return

                # Check if private invite or restricted channel
                is_private_or_restricted = safe_evaluate(page, """
                    () => {
                        const bodyText = document.body ? document.body.innerText : '';
                        const isRestricted = bodyText.includes("This channel can't be displayed") || bodyText.includes("private channel");
                        const hasPreview = !!document.querySelector('.tgme_channel_info, .tgme_page_title, .tgme_widget_message');
                        return isRestricted && !hasPreview;
                    }
                """)
                if is_private_or_restricted:
                    result_container["error"] = f"Telegram channel '@{channel_name}' is private or requires authentication."
                    result_container["error_type"] = "PrivateProfileError"
                    return

                # Extract Channel Profile Metadata
                profile_meta = safe_evaluate(page, """
                    () => {
                        const titleEl = document.querySelector('.tgme_channel_info_header_title, .tgme_page_title');
                        const descEl = document.querySelector('.tgme_channel_info_description, .tgme_page_description');
                        const subEl = document.querySelector('.tgme_channel_info_counter .counter_value, .tgme_page_extra');
                        const imgEl = document.querySelector('.tgme_page_photo_image img, .tgme_channel_info_avatar img');
                        
                        return {
                            title: titleEl ? titleEl.innerText.trim() : '',
                            description: descEl ? descEl.innerText.trim() : '',
                            subscribers_text: subEl ? subEl.innerText.trim() : '',
                            avatar_url: imgEl ? imgEl.src : ''
                        };
                    }
                """)

                sub_count = parse_count_str(profile_meta.get("subscribers_text", "0"))
                identity = Identity(
                    username=channel_name,
                    full_name=profile_meta.get("title") or channel_name,
                    user_id=channel_name,
                    profile_pic_url=profile_meta.get("avatar_url"),
                    account_type="channel",
                    external_url=f"https://t.me/{channel_name}"
                )
                bio_stats = BioStats(
                    bio=profile_meta.get("description", ""),
                    follower_count=sub_count,
                    following_count=0,
                    post_count=0,
                    scraped_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
                )
                result_container["profile"] = UserProfile(identity=identity, bio_stats=bio_stats, posts=[])

                # Robust Cursor & Click-based Pagination to collect message IDs
                def extract_dom_message_ids() -> List[str]:
                    return safe_evaluate(page, """
                        () => {
                            const ids = [];
                            const msgNodes = document.querySelectorAll('.tgme_widget_message');
                            for (const node of msgNodes) {
                                const dataPost = node.getAttribute('data-post');
                                if (dataPost && dataPost.includes('/')) {
                                    const idPart = dataPost.split('/')[1];
                                    if (idPart && !ids.includes(idPart)) {
                                        ids.push(idPart);
                                    }
                                }
                            }
                            return ids;
                        }
                    """) or []

                discovered_ids_set = set()
                discovered_ids_ordered = []

                def record_ids(new_ids: List[str]):
                    for pid in new_ids:
                        if pid not in discovered_ids_set:
                            discovered_ids_set.add(pid)
                            discovered_ids_ordered.append(pid)

                record_ids(extract_dom_message_ids())

                # If 0 messages found and we were redirected to t.me/channel without /s/, try Preview link
                if len(discovered_ids_ordered) == 0 and "/s/" not in page.url:
                    preview_link = page.query_selector("a.tgme_page_context_link, a[href*='/s/']")
                    if preview_link:
                        try:
                            preview_link.click()
                            page.wait_for_timeout(random.randint(1500, 2500))
                            record_ids(extract_dom_message_ids())
                        except Exception as click_err:
                            self.logger.debug(f"Preview channel click attempt note: {click_err}")

                target_count = self.max_posts
                scroll_attempts = 0
                max_scrolls = min(200, max(2, (target_count // 15) + 5))

                while len(discovered_ids_ordered) < target_count and scroll_attempts < max_scrolls:
                    scroll_attempts += 1

                    # Check for "Load older messages" anchor
                    more_info = safe_evaluate(page, """
                        () => {
                            const moreBtn = document.querySelector('a.tme_messages_more');
                            if (!moreBtn) return null;
                            return {
                                before: moreBtn.getAttribute('data-before') || null,
                                href: moreBtn.getAttribute('href') || null
                            };
                        }
                    """)

                    if not more_info:
                        # Reached the very beginning of the channel history
                        self.logger.debug(f"No further Telegram cursor found for @{channel_name}. Reached channel origin.")
                        break

                    cursor = more_info.get("before")

                    # Try native Playwright click first (triggers Telegram AJAX loader)
                    try:
                        page.click("a.tme_messages_more", timeout=3000)
                        page.wait_for_timeout(random.randint(1000, 1800))
                    except Exception:
                        pass

                    prev_count = len(discovered_ids_ordered)
                    record_ids(extract_dom_message_ids())
                    added = len(discovered_ids_ordered) - prev_count

                    # If click didn't load new messages, fallback to direct cursor navigation
                    if added == 0 and cursor:
                        cursor_url = f"https://t.me/s/{channel_name}?before={cursor}"
                        try:
                            page.goto(cursor_url, wait_until="domcontentloaded", timeout=15000)
                            page.wait_for_timeout(random.randint(1000, 1500))
                            record_ids(extract_dom_message_ids())
                        except Exception as nav_e:
                            self.logger.debug(f"Cursor navigation error: {nav_e}")
                            break

                    if len(discovered_ids_ordered) == prev_count:
                        # No progress made in this cycle, stop pagination
                        break

                # If still 0 messages discovered, fallback to public TGStat mirror
                if len(discovered_ids_ordered) == 0:
                    self.logger.info(f"Telegram web preview (/s/) returned 0 messages for @{channel_name}. Attempting TGStat mirror fallback...")
                    tg_posts, tg_ids = self._extract_tgstat_posts(channel_name, self.max_posts)
                    if tg_ids:
                        self.logger.info(f"Successfully recovered {len(tg_ids)} posts for @{channel_name} via TGStat mirror!")
                        record_ids(tg_ids)

                if len(discovered_ids_ordered) == 0 and "/s/" not in page.url:
                    result_container["error"] = f"Telegram channel '@{channel_name}' has web preview disabled by Telegram (restricted/sensitive content) and no public mirror posts were found."
                    result_container["error_type"] = "PrivateProfileError"
                    return

                # Sort descending (newest messages first)
                try:
                    sorted_ids = sorted(discovered_ids_ordered, key=lambda x: int(x), reverse=True)
                except Exception:
                    sorted_ids = list(reversed(discovered_ids_ordered))

                result_container["post_ids"] = sorted_ids[:self.max_posts]
                self.logger.info(f"Discovered {len(result_container['post_ids'])} message IDs for channel @{channel_name}")

            except Exception as e:
                self.logger.error(f"Error during Telegram channel discovery for {channel_name}: {e}")
                result_container["error"] = str(e)

        try:
            with DynamicSession(**kwargs) as session:
                page = session.context.pages[0] if session.context.pages else session.context.new_page()
                page_action_callback(page)
        except Exception as ex_session:
            self.logger.error(f"Session error in Telegram discovery: {ex_session}")
            if "ProfileNotFoundError" in str(ex_session):
                raise ProfileNotFoundError(f"Telegram channel '{channel_name}' not found.")
            elif "PrivateProfileError" in str(ex_session):
                raise PrivateProfileError(f"Telegram channel '{channel_name}' is private.")
            raise

        if result_container["error_type"] == "ProfileNotFoundError":
            raise ProfileNotFoundError(result_container["error"])
        elif result_container["error_type"] == "PrivateProfileError":
            raise PrivateProfileError(result_container["error"])
        elif result_container["error"] and not result_container["profile"]:
            raise RuntimeError(result_container["error"])

        return result_container["profile"], result_container["post_ids"]

    def scrape_post(self, target: str, post_id: str, page) -> Post:
        """Fetch details for a single Telegram message using the embedded widget interface."""
        channel_name = self._clean_channel_username(target)
        cache_key = f"{channel_name}/{post_id}"
        if cache_key in TelegramScraper._cached_posts:
            self.logger.info(f"Returning cached post for {channel_name}/{post_id} from mirror")
            return TelegramScraper._cached_posts[cache_key]

        embed_url = f"https://t.me/{channel_name}/{post_id}?embed=1"
        post_url = f"https://t.me/{channel_name}/{post_id}"
        self.logger.info(f"Scraping Telegram post: {channel_name}/{post_id} via {embed_url}")

        try:
            page.goto(embed_url, wait_until="domcontentloaded", timeout=20000)
            try:
                page.wait_for_load_state("domcontentloaded", timeout=4000)
            except Exception:
                pass
            page.wait_for_timeout(random.randint(800, 1500))
        except Exception as nav_err:
            self.logger.debug(f"Navigation to {embed_url} note: {nav_err}")

        # Extract message metadata from embed DOM
        js_extract_script = r"""
        () => {
            const msg = document.querySelector('.tgme_widget_message');
            if (!msg) {
                return { error: "Message node not found in embed view" };
            }
            
            // Text and Caption
            const textEl = msg.querySelector('.tgme_widget_message_text');
            const text = textEl ? textEl.innerText.trim() : '';
            
            // Timestamp
            const timeEl = msg.querySelector('time[datetime]');
            const datetimeStr = timeEl ? timeEl.getAttribute('datetime') : '';
            
            // Views
            const viewsEl = msg.querySelector('.tgme_widget_message_views');
            const viewsStr = viewsEl ? viewsEl.innerText.trim() : '0';
            
            // Forwarded Origin (Link Analysis)
            const fwdEl = msg.querySelector('.tgme_widget_message_forwarded_from_name, .tgme_widget_message_forwarded_from');
            const fwdFrom = fwdEl ? fwdEl.innerText.trim() : '';
            
            // Author Signature
            const authorEl = msg.querySelector('.tgme_widget_message_from_author, .tgme_widget_message_author_name, .tgme_widget_message_from_author_name');
            const authorSignature = authorEl ? authorEl.innerText.trim() : null;

            // Edit Detection
            const editedEl = msg.querySelector('.tgme_widget_message_info_edited, .tgme_widget_message_meta .edited');
            const isEdited = !!editedEl;

            // Discussion Comments count
            const repliesEl = msg.querySelector('.tgme_widget_message_replies');
            const repliesStr = repliesEl ? repliesEl.innerText.trim() : '0';

            // Reactions & Breakdown
            let reactionsCount = 0;
            const reactionsBreakdown = {};
            const reactionNodes = msg.querySelectorAll('.tgme_widget_message_reactions .tgme_reaction, .tgme_reaction');
            for (const r of reactionNodes) {
                const fullText = r.innerText.trim();
                const countMatch = fullText.match(/[0-9.,KMkm]+/);
                const countText = countMatch ? countMatch[0] : '';
                let count = 0;
                if (countText) {
                    const cUpper = countText.toUpperCase();
                    const numMatch = cUpper.match(/[\d.]+/);
                    if (numMatch) {
                        const baseVal = parseFloat(numMatch[0]);
                        if (cUpper.includes('M')) count = Math.round(baseVal * 1000000);
                        else if (cUpper.includes('K')) count = Math.round(baseVal * 1000);
                        else count = Math.round(baseVal);
                    }
                }
                
                // Get emoji representation
                let emoji = fullText.replace(/[0-9.,KMkm\s]/g, '').trim();
                if (!emoji) {
                    const img = r.querySelector('img');
                    emoji = img ? (img.getAttribute('alt') || img.getAttribute('title') || 'reaction') : 'reaction';
                }
                if (count > 0) {
                    reactionsCount += count;
                    reactionsBreakdown[emoji || 'reaction'] = count;
                }
            }
            
            // Media extraction
            const mediaItems = [];
            
            // Photos
            const photos = msg.querySelectorAll('a.tgme_widget_message_photo_wrap');
            for (const p of photos) {
                const style = p.getAttribute('style') || '';
                const match = style.match(/background-image:\s*url\(['"]?([^'"]+)['"]?\)/i);
                if (match && match[1]) {
                    mediaItems.push({ type: 'photo', url: match[1] });
                }
            }
            
            // Videos
            const videos = msg.querySelectorAll('video.tgme_widget_message_video, video');
            for (const v of videos) {
                const src = v.src || v.querySelector('source')?.src;
                if (src) {
                    mediaItems.push({ type: 'video', url: src });
                }
            }

            // Documents / Files
            const documents = [];
            const docNodes = msg.querySelectorAll('.tgme_widget_message_document');
            for (const d of docNodes) {
                const titleEl = d.querySelector('.tgme_widget_message_document_title, .tgme_widget_message_document_name');
                const extraEl = d.querySelector('.tgme_widget_message_document_extra');
                const wrapEl = d.closest('a') || d.querySelector('a');
                const title = titleEl ? titleEl.innerText.trim() : 'attachment';
                const extra = extraEl ? extraEl.innerText.trim() : '';
                const href = wrapEl ? wrapEl.href : '';
                documents.push({
                    file_name: title,
                    file_size_formatted: extra,
                    file_url: href
                });
            }

            // Poll extraction
            let pollData = null;
            const pollNode = msg.querySelector('.tgme_widget_message_poll');
            if (pollNode) {
                const qEl = pollNode.querySelector('.tgme_widget_message_poll_question');
                const typeEl = pollNode.querySelector('.tgme_widget_message_poll_type');
                const votersEl = pollNode.querySelector('.tgme_widget_message_poll_voters');
                const question = qEl ? qEl.innerText.trim() : '';
                const pollType = typeEl ? typeEl.innerText.trim() : 'Anonymous Poll';
                const votersStr = votersEl ? votersEl.innerText.trim() : '0';
                
                const options = [];
                const optNodes = pollNode.querySelectorAll('.tgme_widget_message_poll_option');
                for (let idx = 0; idx < optNodes.length; idx++) {
                    const oNode = optNodes[idx];
                    const textEl = oNode.querySelector('.tgme_widget_message_poll_option_text');
                    const percentEl = oNode.querySelector('.tgme_widget_message_poll_option_percent');
                    const optText = textEl ? textEl.innerText.trim() : '';
                    const pctText = percentEl ? percentEl.innerText.replace('%', '').trim() : '0';
                    options.push({
                        option_id: idx + 1,
                        label: optText,
                        percentage: parseFloat(pctText) || 0.0
                    });
                }
                if (question || options.length > 0) {
                    pollData = {
                        question: question,
                        poll_type: pollType,
                        total_votes_str: votersStr,
                        options: options
                    };
                }
            }
            
            return {
                text,
                datetimeStr,
                viewsStr,
                fwdFrom,
                authorSignature,
                isEdited,
                repliesStr,
                reactionsCount,
                reactionsBreakdown,
                mediaItems,
                documents,
                pollData
            };
        }
        """

        raw_data = safe_evaluate(page, js_extract_script)
        if not raw_data or raw_data.get("error") or (not raw_data.get("text") and not raw_data.get("mediaItems") and not raw_data.get("documents")):
            # If authenticated session cookies are present, attempt direct channel post URL
            if self.cookie_files:
                try:
                    direct_url = f"https://t.me/{channel_name}/{post_id}"
                    self.logger.info(f"Attempting authenticated session navigation for @{channel_name}/{post_id} via {direct_url}")
                    page.goto(direct_url, wait_until="domcontentloaded", timeout=12000)
                    page.wait_for_timeout(1500)
                    auth_raw = safe_evaluate(page, js_extract_script)
                    if auth_raw and not auth_raw.get("error") and (auth_raw.get("text") or auth_raw.get("mediaItems") or auth_raw.get("documents")):
                        raw_data = auth_raw
                except Exception as auth_err:
                    self.logger.debug(f"Authenticated session resolution error: {auth_err}")

        if not raw_data or raw_data.get("error") or (not raw_data.get("text") and not raw_data.get("mediaItems") and not raw_data.get("documents")):
            # Fallback to public TGStat mirror if Telegram embed returns error/restricted
            tgstat_post = self._extract_tgstat_single_post(channel_name, post_id)
            if tgstat_post:
                TelegramScraper._cached_posts[cache_key] = tgstat_post
                return tgstat_post

            self.logger.warning(f"Message {channel_name}/{post_id} returned error: {raw_data}")
            raw_data = {"text": "", "viewsStr": "0", "reactionsCount": 0, "reactionsBreakdown": {}, "mediaItems": [], "documents": [], "pollData": None}

        # Build MediaItem objects
        media_list = []
        raw_media = raw_data.get("mediaItems", [])
        post_type = "text"

        if raw_media:
            for m_idx, m in enumerate(raw_media):
                m_type = m.get("type", "photo")
                m_url = m.get("url", "")
                if not m_url:
                    continue
                ext = "mp4" if m_type == "video" else get_file_extension(m_url)
                media_list.append(MediaItem(
                    media_index=m_idx,
                    media_type=m_type,
                    media_url=m_url,
                    local_path=f"media/{post_id}_{m_idx}.{ext}"
                ))
            post_type = "video" if any(m.get("type") == "video" for m in raw_media) else "photo"

        # Build DocumentItem objects
        doc_list = []
        from models.post import DocumentItem, PollData, PollOption
        raw_docs = raw_data.get("documents", [])
        for d_idx, d_obj in enumerate(raw_docs):
            d_name = d_obj.get("file_name") or f"document_{d_idx}"
            d_url = d_obj.get("file_url") or ""
            d_size = d_obj.get("file_size_formatted")
            d_ext = get_file_extension(d_name) or "bin"
            doc_list.append(DocumentItem(
                document_id=f"doc_{post_id}_{d_idx}",
                file_name=d_name,
                file_size_formatted=d_size,
                file_url=d_url,
                local_path=f"documents/{post_id}_{d_idx}.{d_ext}" if d_url else None
            ))
        if doc_list and post_type == "text":
            post_type = "document"

        # Build PollData object
        poll_obj = None
        raw_poll = raw_data.get("pollData")
        if raw_poll:
            total_v = parse_count_str(raw_poll.get("total_votes_str", "0"))
            p_opts = [
                PollOption(
                    option_id=opt.get("option_id"),
                    label=opt.get("label", ""),
                    percentage=opt.get("percentage", 0.0)
                ) for opt in raw_poll.get("options", [])
            ]
            poll_obj = PollData(
                question=raw_poll.get("question", ""),
                poll_type=raw_poll.get("poll_type", "poll"),
                total_votes=total_v,
                options=p_opts
            )
            post_type = "poll"

        # Parse engagement
        views_int = parse_count_str(raw_data.get("viewsStr", "0"))
        reactions_int = int(raw_data.get("reactionsCount", 0))
        reactions_breakdown = raw_data.get("reactionsBreakdown", {})
        replies_int = parse_count_str(raw_data.get("repliesStr", "0"))

        # Extract hashtags and mentions
        caption_text = raw_data.get("text", "")
        hashtags = re.findall(r"#(\w+)", caption_text)
        mentions = re.findall(r"@(\w+)", caption_text)

        # Extract Location / Venue coordinates if present
        loc_data = None
        m_geo = re.search(r'(?:maps\.google\.com|google\.com/maps).*?[?&]q=([\d.-]+),([\d.-]+)', caption_text)
        if m_geo:
            try:
                lat_val = float(m_geo.group(1))
                lng_val = float(m_geo.group(2))
                loc_data = LocationData(latitude=lat_val, longitude=lng_val)
            except Exception:
                pass

        post_obj = Post(
            post_id=str(post_id),
            post_url=post_url,
            post_type=post_type,
            caption=caption_text,
            hashtags=hashtags,
            mentions=mentions,
            posted_at=format_iso_timestamp(raw_data.get("datetimeStr")),
            engagement=Engagement(
                view_count=views_int,
                like_count=reactions_int,
                reactions_breakdown=reactions_breakdown,
                share_count=1 if raw_data.get("fwdFrom") else 0,
                comment_count=replies_int
            ),
            media=media_list,
            documents=doc_list,
            poll=poll_obj,
            location=loc_data,
            author_signature=raw_data.get("authorSignature"),
            is_edited=bool(raw_data.get("isEdited")),
            possibly_sensitive=bool(post_type in ("photo", "video") and len(media_list) == 0),
            comments=[]
        )

        return post_obj
