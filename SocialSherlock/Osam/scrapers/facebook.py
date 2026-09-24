import re
import os
import random
import logging
import time
import hashlib
import urllib.parse
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional
from models.profile import UserProfile, Identity, BioStats
from models.post import Post, Engagement, MediaItem, LocationData
from models.comment import Comment, Reply
from models.story import StoryItem
from models.network import UserNetworkItem
from scrapers.base import BaseScraper, ProfileNotFoundError, PrivateProfileError, DetectionError
from scrapling.fetchers import DynamicFetcher
from scrapling.engines.toolbelt.custom import Response
from utils.media import get_file_extension

def check_facebook_block(response: Response) -> bool:
    """Check if the response indicates a Facebook login wall or block page."""
    if response.status in (401, 403, 429):
        return True
    if "/login" in response.url or "checkpoint" in response.url:
        return True
    if response.text and ("Log into Facebook" in response.text or "Security Check" in response.text or "Please Log In" in response.text or "Log in or sign up" in response.text or "Log In or Sign Up" in response.text):
        return True
    return False

def parse_compact_number(val_str: str) -> int:
    """Parse string representations of numbers like '1.2K', '4.5M' to integers."""
    val_str = val_str.strip().upper().replace(",", "")
    try:
        if val_str.endswith("K"):
            return int(float(val_str[:-1]) * 1000)
        elif val_str.endswith("M"):
            return int(float(val_str[:-1]) * 1000000)
        elif val_str.endswith("B"):
            return int(float(val_str[:-1]) * 1000000000)
        else:
            # Strip non-numeric characters except dots
            cleaned = re.sub(r"[^\d.]", "", val_str)
            return int(float(cleaned)) if "." in cleaned else int(cleaned)
    except Exception:
        return 0

def parse_facebook_date(date_str: str) -> Optional[int]:
    """Parse Facebook date/time string (absolute or relative) to UNIX timestamp."""
    if not date_str:
        return None
    date_str = date_str.strip()
    
    now = datetime.now(timezone.utc)
    lower_str = date_str.lower()
    
    # Strip day of week names if present (e.g., "Saturday ", "Monday, ")
    clean_str = re.sub(r'^(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)[,\s]*', '', date_str, flags=re.IGNORECASE).strip()
    
    # Check relative time patterns first
    if "just now" in lower_str:
        return int(now.timestamp())
    elif "yesterday" in lower_str:
        yesterday = now - timedelta(days=1)
        m_time = re.search(r"(\d+):(\d+)\s*(pm|am)?", lower_str)
        if m_time:
            hr = int(m_time.group(1))
            mn = int(m_time.group(2))
            is_pm = m_time.group(3) == "pm"
            if is_pm and hr < 12:
                hr += 12
            elif not is_pm and hr == 12:
                hr = 0
            yesterday = yesterday.replace(hour=hr, minute=mn, second=0, microsecond=0)
        return int(yesterday.timestamp())
        
    m_h = re.search(r"^(\d+)\s*h\b", lower_str) or re.search(r"(\d+)\s*(hr|hour)", lower_str)
    if m_h:
        return int((now - timedelta(hours=int(m_h.group(1)))).timestamp())
        
    m_m = re.search(r"^(\d+)\s*m\b", lower_str) or re.search(r"(\d+)\s*(min|minute)", lower_str)
    if m_m:
        return int((now - timedelta(minutes=int(m_m.group(1)))).timestamp())
        
    m_d = re.search(r"^(\d+)\s*d\b", lower_str) or re.search(r"(\d+)\s*day", lower_str)
    if m_d:
        return int((now - timedelta(days=int(m_d.group(1)))).timestamp())

    m_y = re.search(r"^(\d+)\s*y\b", lower_str) or re.search(r"(\d+)\s*year", lower_str)
    if m_y:
        return int((now - timedelta(days=int(m_y.group(1)) * 365)).timestamp())

    # Remove "at"
    clean_str = re.sub(r"\bat\b", "", clean_str, flags=re.IGNORECASE)
    clean_str = " ".join(clean_str.split())
    
    formats = [
        "%d %B %Y %H:%M",      # 18 July 2026 01:07
        "%d %B %Y %I:%M %p",   # 18 July 2026 01:07 PM
        "%B %d, %Y %I:%M %p",  # July 18, 2026 01:07 PM
        "%B %d %Y %I:%M %p",   # July 18 2026 01:07 PM
        "%d %B %H:%M",         # 18 July 01:07
        "%d %B %I:%M %p",      # 18 July 01:07 PM
        "%B %d %H:%M",         # July 18 01:07
        "%B %d %I:%M %p",      # July 18 01:07 PM
        "%d %B %Y",            # 18 July 2026
        "%B %d, %Y",           # July 18, 2026
        "%B %d %Y",            # July 18 2026
    ]
    
    for fmt in formats:
        try:
            dt = datetime.strptime(clean_str, fmt)
            if "%Y" not in fmt:
                dt = dt.replace(year=now.year)
            dt = dt.replace(tzinfo=timezone.utc)
            return int(dt.timestamp())
        except ValueError:
            continue

    return None

def format_iso_timestamp(ts: Any) -> str:
    """Format Unix timestamp as ISO 8601 string (e.g. 2026-06-12T10:30:00Z)."""
    if not ts:
        return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    try:
        t_val = float(ts)
        return datetime.fromtimestamp(t_val, tz=timezone.utc).isoformat().replace("+00:00", "Z")
    except Exception:
        return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

class FacebookScraper(BaseScraper):
    def __init__(self, cookies_file: str = None, max_posts: int = 12, max_comments: int = 10, download_media: bool = True, output_dir: str = "./output"):
        super().__init__("facebook", cookies_file, max_posts, max_comments, download_media, output_dir)

    def _find_post_containers(self, page) -> list:
        """Find post container elements by walking up from 'Actions for this post' buttons.
        
        Facebook's new Comet layout does NOT use div[role='article'] for posts —
        that role is only used for individual comments. The actual post containers
        are plain <div> elements. We locate them by finding the 'Actions for this post'
        aria-label buttons and walking up the DOM tree to find the container level
        where the parent has multiple similar children (the feed).
        """
        # Step 1: Use JS to identify post container elements and mark them with a data attribute
        mark_js = """
        () => {
            // Remove any previous markers
            document.querySelectorAll('[data-fb-post-container]').forEach(el => el.removeAttribute('data-fb-post-container'));
            
            let btns = Array.from(document.querySelectorAll('[aria-label*="Actions for this post"]'));
            if (btns.length === 0) {
                btns = Array.from(document.querySelectorAll('[aria-haspopup="menu"][aria-label*="Action" i], [aria-haspopup="menu"][aria-label*="Option" i], [aria-label*="More options" i]'));
            }
            let markedCount = 0;
            
            for (const btn of btns) {
                let el = btn;
                let bestCandidate = null;
                let fallbackCandidate = null;
                
                // Walk up to find the container level where parent has multiple post children
                for (let i = 0; i < 20; i++) {
                    el = el.parentElement;
                    if (!el || el === document.body) break;

                    if (!fallbackCandidate && (el.querySelector('[data-ad-preview="message"], [data-ad-comet-preview="message"]') || el.getAttribute('data-pagelet') || el.getAttribute('role') === 'article')) {
                        fallbackCandidate = el;
                    }
                    
                    const parent = el.parentElement;
                    if (parent && parent.children.length >= 2) {
                        let siblingsWithActions = 0;
                        for (const sib of parent.children) {
                            if (sib.querySelector('[aria-label*="Actions for this post"]')) {
                                siblingsWithActions++;
                            }
                        }
                        if (siblingsWithActions >= 2) {
                            bestCandidate = el;
                            break;
                        }
                    }
                }
                
                const finalContainer = bestCandidate || fallbackCandidate;
                if (finalContainer && !finalContainer.hasAttribute('data-fb-post-container')) {
                    finalContainer.setAttribute('data-fb-post-container', String(markedCount));
                    markedCount++;
                }
            }

            // Fallback 1: Message preview or FeedUnit containers
            if (markedCount === 0) {
                const messageEls = document.querySelectorAll('[data-ad-preview="message"], [data-ad-comet-preview="message"]');
                for (const mEl of messageEls) {
                    const container = mEl.closest('div[role="feed"] > div') || mEl.closest('div[data-pagelet^="FeedUnit"]') || mEl.closest('div[role="article"]') || mEl.parentElement?.parentElement;
                    if (container && !container.hasAttribute('data-fb-post-container')) {
                        container.setAttribute('data-fb-post-container', String(markedCount));
                        markedCount++;
                    }
                }
            }

            // Fallback 2: Post permalink links
            if (markedCount === 0) {
                const postLinks = document.querySelectorAll('a[href*="/posts/"], a[href*="story_fbid="], a[href*="fbid="], a[href*="/reel/"]');
                for (const pl of postLinks) {
                    const container = pl.closest('div[role="feed"] > div') || pl.closest('div[data-pagelet^="FeedUnit"]') || pl.closest('div[role="article"]');
                    if (container && !container.hasAttribute('data-fb-post-container')) {
                        container.setAttribute('data-fb-post-container', String(markedCount));
                        markedCount++;
                    }
                }
            }
            
            return markedCount;
        }
        """
        
        count = page.evaluate(mark_js)
        
        # Step 2: Return locators for each marked container
        containers = []
        for i in range(count):
            loc = page.locator(f'[data-fb-post-container="{i}"]')
            if loc.count() > 0:
                containers.append(loc.first)
        
        return containers

    def _fetch_comments_for_posts(self, page, posts: list, username: Optional[str] = None):
        """Navigate to individual post URLs to scrape high-quality comments using a new tab."""
        if self.max_comments <= 0:
            return
            
        self.logger.info("Navigating to individual posts to fetch deep comments...")
        for p_idx, post_obj in enumerate(posts):
            # Resolve the best URL for fetching comments (prefer permalinks to avoid theater layout)
            comment_url = None
            if username and post_obj.post_id and not post_obj.post_id.startswith("fb_"):
                if post_obj.post_type == "reel":
                    comment_url = f"https://www.facebook.com/reel/{post_obj.post_id}/"
                else:
                    comment_url = f"https://www.facebook.com/{username}/posts/{post_obj.post_id}/"
            elif post_obj.post_url and post_obj.post_url.startswith("http"):
                comment_url = post_obj.post_url
                
            if comment_url:
                post_page = None
                use_current_page = False
                try:
                    curr_url_clean = page.url.rstrip("/") if hasattr(page, "url") else ""
                    if (curr_url_clean and 
                        (curr_url_clean == comment_url.rstrip("/") or 
                         (post_obj.post_id and post_obj.post_id in curr_url_clean) or 
                         (post_obj.post_url and post_obj.post_url.rstrip("/") in curr_url_clean))):
                        post_page = page
                        use_current_page = True
                    else:
                        self.logger.info(f"Fetching comments for post {post_obj.post_id} from {comment_url}...")
                        post_page = page.context.new_page()
                        post_page.goto(comment_url, wait_until="domcontentloaded")
                        post_page.wait_for_timeout(4000)
                        post_page.keyboard.press("Escape")
                        post_page.wait_for_timeout(1000)
                    
                    # If it's a Reel or Watch page, open the comment drawer panel by clicking the Comments button
                    is_reel_or_watch = "/reel/" in post_page.url or "/watch/" in post_page.url or "/share/v/" in post_page.url or "video" in post_obj.post_type
                    if is_reel_or_watch:
                        click_js = """
                        () => {
                            const btns = Array.from(document.querySelectorAll('[role="button"], div, span, button'));
                            const commentsBtn = btns.find(b => {
                                const label = (b.getAttribute('aria-label') || '').toLowerCase();
                                const text = (b.innerText || '').toLowerCase();
                                return label.includes('comment') || label.includes('write a comment') || text === 'comment' || text.includes('comments');
                            });
                            if (commentsBtn) {
                                commentsBtn.click();
                                return true;
                            }
                            const svgBtn = Array.from(document.querySelectorAll('svg')).find(s => {
                                const title = s.querySelector('title');
                                return title && title.textContent.toLowerCase().includes('comment');
                            });
                            if (svgBtn) {
                                clickable = svgBtn.closest('[role="button"]') || svgBtn.parentElement;
                                if (clickable) {
                                    clickable.click();
                                    return true;
                                }
                            }
                            return false;
                        }
                        """
                        opened = post_page.evaluate(click_js)
                        if opened:
                            self.logger.info(f"Opened comments drawer panel on Reel/Watch post {post_obj.post_id}")
                            post_page.wait_for_timeout(3000)
                    
                    # Click expand if we want even more comments
                    expand_js = """
                    () => {
                        const patterns = [
                            'View more comments',
                            'See more comments',
                            'View previous comments',
                            'View all',
                        ];
                        const allElements = document.querySelectorAll('[role="button"]');
                        for (const el of allElements) {
                            const text = (el.innerText || '').trim();
                            for (const pattern of patterns) {
                                if (text === pattern || text.startsWith(pattern)) {
                                    el.scrollIntoView({ block: 'center' });
                                    el.click();
                                    return true;
                                }
                            }
                        }
                        return false;
                    }
                    """
                    # Click up to 3 times to load more comments if needed
                    for _ in range(3):
                        if post_page.locator('div[role="article"]').count() >= self.max_comments:
                            break
                        clicked = post_page.evaluate(expand_js)
                        if not clicked:
                            break
                        post_page.wait_for_timeout(2000)
                        
                    comments_list = self._parse_comments_from_page(post_page, post_obj.posted_at)
                    if comments_list:
                        post_obj.comments = comments_list
                        self.logger.info(f"Scraped {len(comments_list)} comments for post {post_obj.post_id}")
                    else:
                        self.logger.info(f"No deep comments fetched for post {post_obj.post_id}, keeping inline comments")
                except Exception as c_err:
                    self.logger.warning(f"Failed to fetch comments for post {post_obj.post_id}: {c_err}")
                finally:
                    if post_page and not use_current_page:
                        try:
                            post_page.close()
                        except Exception:
                            pass

    def _parse_single_comment_element(self, c_el, default_posted_at: str) -> Optional[Comment]:
        """Parse a single Facebook comment element into a Comment object."""
        try:
            c_text = c_el.inner_text()
            c_username = ""
            c_user_id = "0"
            c_photo = None
            c_posted_at = None
            
            c_links = c_el.locator("a")
            for cl_idx in range(c_links.count()):
                try:
                    link = c_links.nth(cl_idx)
                    link_text = link.inner_text().strip()
                    link_href = link.get_attribute("href") or ""
                    link_label = link.get_attribute("aria-label") or ""
                    
                    # Extract comment timestamp from link label or text
                    if not c_posted_at:
                        time_candidate = link_label or link_text
                        if time_candidate and (re.match(r'^\d+[hmdy]$', link_text) or link_text in ('Yesterday', 'Just now') or any(kw in time_candidate.lower() for kw in ('at ', 'jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'))):
                            parsed_ts = parse_facebook_date(time_candidate)
                            if parsed_ts:
                                c_posted_at = format_iso_timestamp(parsed_ts)
                                
                    if not link_text or link_text == "#":
                        continue
                    if link_text.lower() in ("like", "reply", "see translation", "see more", "write a reply..."):
                        continue
                    if re.match(r'^\d+[hmdy]$', link_text) or link_text in ('Yesterday', 'Just now'):
                        continue
                        
                    c_username = link_text
                    if "facebook.com/" in link_href:
                        path_part = link_href.split("facebook.com/")[1].split("?")[0].split("/")[0]
                        if path_part == "profile.php":
                            m = re.search(r'id=(\d+)', link_href)
                            if m:
                                c_user_id = m.group(1)
                        elif path_part and path_part.isdigit():
                            c_user_id = path_part
                    break
                except Exception:
                    continue
                    
            if not c_posted_at:
                c_posted_at = default_posted_at
                
            # 2. Extract profile picture URL (avoid default generic silhouette t1.30497-1)
            image_svg = c_el.locator("image")
            if image_svg.count() > 0:
                for i_idx in range(image_svg.count()):
                    src = image_svg.nth(i_idx).get_attribute("xlink:href") or image_svg.nth(i_idx).get_attribute("href")
                    if src and not ("t1.30497-1" in src or "453178253" in src):
                        c_photo = src
                        break
                if not c_photo and image_svg.count() > 0:
                    c_photo = image_svg.first.get_attribute("xlink:href") or image_svg.first.get_attribute("href")
            else:
                img_loc = c_el.locator("img")
                if img_loc.count() > 0:
                    for i_idx in range(img_loc.count()):
                        src = img_loc.nth(i_idx).get_attribute("src")
                        if src and not src.startswith("data:") and not ("t1.30497-1" in src or "453178253" in src):
                            c_photo = src
                            break
                            
            if c_photo:
                c_photo = re.sub(r'[?&]ctp=[^&]+', '', c_photo)
                c_photo = re.sub(r'[?&]cstp=[^&]+', '', c_photo)
                
            c_body = ""
            c_body_loc = c_el.locator('div[dir="auto"]')
            if c_body_loc.count() > 0:
                c_body = c_body_loc.first.inner_text().strip()
            else:
                c_body = c_text.strip()
                
            if not c_body:
                return None
                
            is_reply = False
            is_nested = c_el.evaluate("""
                (el) => {
                    let parent = el.parentElement;
                    while (parent) {
                        if (parent.getAttribute('role') === 'article') return true;
                        parent = parent.parentElement;
                    }
                    return false;
                }
            """)
            if is_nested:
                is_reply = True
                
            import hashlib
            c_id = f"c_{hashlib.md5(c_text.encode('utf-8')).hexdigest()[:8]}"
            
            c_likes = 0
            c_replies_count = 0
            
            try:
                m_rep = re.search(r'([\d,.]+)\s*replies', c_text, re.IGNORECASE)
                if m_rep:
                    c_replies_count = parse_compact_number(m_rep.group(1))
                    
                all_descendants = c_el.locator('*')
                for d_idx in range(all_descendants.count()):
                    el = all_descendants.nth(d_idx)
                    label = el.get_attribute("aria-label") or ""
                    innerText = el.inner_text().strip()
                    m = re.search(r'[^:]+:\s*([\d\.]+[KMB]?)\s+(?:people|person)', label, re.IGNORECASE) or \
                        re.search(r'([\d\.]+[KMB]?)\s+(?:reaction|like|people)', label, re.IGNORECASE)
                    if m:
                        c_likes = parse_compact_number(m.group(1))
                        break
                    elif innerText and re.match(r'^[\d\.]+[KMB]?$', innerText) and ('like' in label.lower() or 'react' in label.lower()):
                        c_likes = parse_compact_number(innerText)
                        break
            except Exception:
                pass
                
            return Comment(
                comment_id=c_id,
                username=c_username,
                user_id=c_user_id,
                profile_pic_url=c_photo,
                is_verified=False,
                is_author=False,
                text=c_body,
                posted_at=c_posted_at,
                like_count=c_likes,
                reply_count=c_replies_count,
                is_reply=is_reply,
                parent_comment_id=None,
                mentions=[],
                replies=[],
                media_url=None,
                media_local_path=None,
                gif_url=None,
                gif_local_path=None
            )
        except Exception:
            return None

    def _parse_comments_from_page(self, page, default_posted_at: str) -> list:
        comments_list = []
        comment_locators = page.locator('div[role="article"]')
        comment_count_dom = comment_locators.count()
        
        for c_idx in range(comment_count_dom):
            if len(comments_list) >= self.max_comments:
                break
                
            c_el = comment_locators.nth(c_idx)
            comment_obj = self._parse_single_comment_element(c_el, default_posted_at)
            if comment_obj:
                comments_list.append(comment_obj)
                self.stats["comments_scraped"] += 1
                
        return comments_list

    def _parse_post_element(self, page, post_el, username: str, seen_post_ids: set, is_single_post: bool = False) -> Optional[Post]:
        post_text = post_el.inner_text()
        
        js_post_extractor = """
        (postEl, isSinglePost) => {
            let likes = 0;
            let comments = 0;
            let shares = 0;
            let caption = "";
            let mediaUrls = [];
            let postId = null;
            let postUrl = null;
            let timestampStr = null;
            
            const parseVal = (str) => {
                if (!str) return 0;
                str = str.trim().toUpperCase().replace(/,/g, '');
                let multiplier = 1;
                if (str.endsWith('K')) {
                    multiplier = 1000;
                    str = str.slice(0, -1);
                } else if (str.endsWith('M')) {
                    multiplier = 1000000;
                    str = str.slice(0, -1);
                } else if (str.endsWith('B')) {
                    multiplier = 1000000000;
                    str = str.slice(0, -1);
                }
                const val = parseFloat(str);
                return isNaN(val) ? 0 : Math.round(val * multiplier);
            };

            // Determine if this is a marked post container (from _find_post_containers)
            const isMarkedPost = postEl.hasAttribute('data-fb-post-container');
            
            // Filter out comments (only if NOT a marked post container and NOT a single post page)
            if (!isMarkedPost && !isSinglePost) {
                if (postEl.parentElement?.closest('div[role="article"]')) return { isComment: true };
                const links = Array.from(postEl.querySelectorAll('a'));
                const hasPostLink = links.some(link => {
                    const href = link.getAttribute('href') || "";
                    if (href.includes('comment_id=')) return false;
                    const path = href.split('?')[0];
                    return path.includes('/posts/') || path.includes('/reel/') || 
                           path.includes('/permalink/') || path.includes('/photos/') || path.includes('/videos/');
                });
                if (!hasPostLink) return { isComment: true };
            }

            const links = Array.from(postEl.querySelectorAll('a'));

            // 1. Header Links (permalink, post ID, timestamp)
            for (const link of links) {
                const href = link.getAttribute('href') || "";
                const path = href.split('?')[0];
                if (path.includes('/posts/') || 
                    href.includes('story_fbid=') || 
                    href.includes('fbid=') || 
                    path.includes('/reel/') || 
                    path.includes('/permalink/') || 
                    path.includes('/photos/') || 
                    path.includes('/videos/')) {
                    
                    const m1 = href.match(/\\/posts\\/([a-zA-Z0-9_-]+)/);
                    const m2 = href.match(/story_fbid=([a-zA-Z0-9_-]+)/);
                    const m3 = href.match(/fbid=([a-zA-Z0-9_-]+)/);
                    const m4 = href.match(/\\/reel\\/([a-zA-Z0-9_-]+)/);
                    const m5 = href.match(/\\/permalink\\/([a-zA-Z0-9_-]+)/);
                    const m6 = href.match(/\\/photos\\/[^/]+\\/([a-zA-Z0-9_-]+)/);
                    const m7 = href.match(/\\/videos\\/[^/]+\\/([a-zA-Z0-9_-]+)/);
                    const m8 = href.match(/\\/videos\\/([a-zA-Z0-9_-]+)/);
                    
                    let foundId = null;
                    if (m1) foundId = m1[1];
                    else if (m2) foundId = m2[1];
                    else if (m3) foundId = m3[1];
                    else if (m4) foundId = m4[1];
                    else if (m5) foundId = m5[1];
                    else if (m6) foundId = m6[1];
                    else if (m7) foundId = m7[1];
                    else if (m8) foundId = m8[1];
                    
                    if (foundId) {
                        postId = foundId;
                        if (path.includes('/posts/') || path.includes('/reel/') || path.includes('/permalink/')) {
                            postUrl = path;
                        } else {
                            postUrl = href;
                        }
                        if (!postUrl.startsWith('http')) {
                            postUrl = 'https://www.facebook.com' + postUrl;
                        }
                        break;
                    }
                }
            }

            // Fallback: Resolve postId from window.location if on a single post/reel page
            if (!postId) {
                const curHref = window.location.href;
                const mReel = curHref.match(/\\/reel\\/([a-zA-Z0-9_-]+)/);
                const mPost = curHref.match(/\\/posts\\/([a-zA-Z0-9_-]+)/);
                const mFbid = curHref.match(/fbid=([a-zA-Z0-9_-]+)/) || curHref.match(/story_fbid=([a-zA-Z0-9_-]+)/);
                if (mReel) { postId = mReel[1]; postUrl = curHref; }
                else if (mPost) { postId = mPost[1]; postUrl = curHref; }
                else if (mFbid) { postId = mFbid[1]; postUrl = curHref; }
            }

            // 1.5 Extract Timestamp String
            // Fallback A: Extract from container's innerText (first few lines)
            const textLines = (postEl.innerText || "").split('\\n').map(l => l.trim()).filter(Boolean);
            if (textLines.length > 1) {
                for (let i = 1; i < Math.min(textLines.length, 5); i++) {
                    const line = textLines[i];
                    if (line.includes('·') || /\\d/.test(line) && (line.includes('at') || line.includes(':') || line.includes('ago') || line.includes('hrs') || line.includes('mins') || line.includes('Yesterday') || line.includes('July') || line.includes('June') || line.includes('May') || line.includes('April') || line.includes('March') || line.includes('Feb') || line.includes('Jan'))) {
                        timestampStr = line.split('·')[0].trim();
                        break;
                    }
                }
            }
            // Fallback B: Loop through links to find a link with aria-label containing date/time, or text containing time indicators
            if (!timestampStr) {
                for (const link of links) {
                    const href = link.getAttribute('href') || "";
                    if (href.includes('comment_id=')) continue;
                    const ariaLabel = link.getAttribute('aria-label') || "";
                    const text = (link.innerText || "").trim();
                    if (ariaLabel && /\\d/.test(ariaLabel) && (ariaLabel.includes(':') || ariaLabel.includes('at') || ariaLabel.includes(','))) {
                        timestampStr = ariaLabel;
                        break;
                    }
                    if (text && /\\d/.test(text) && (text.includes('at') || text.includes(':') || text.includes('ago') || text.toLowerCase().includes('yesterday'))) {
                        timestampStr = text;
                        break;
                    }
                }
            }

            // 2. Caption
            const previewEl = postEl.querySelector('[data-ad-comet-preview="message"], [data-ad-preview="message"]');
            if (previewEl) {
                caption = previewEl.innerText.trim();
            } else {
                const divs = Array.from(postEl.querySelectorAll('div[dir="auto"], span[dir="auto"]'));
                const candidates = divs.filter(d => {
                    const parentArticle = d.closest('div[role="article"]');
                    if (parentArticle && parentArticle !== postEl) return false;
                    if (d.closest('span[role="toolbar"]')) return false;
                    if (d.closest('div[role="button"]')) return false;
                    if (d.closest('a')) return false;
                    
                    const text = (d.innerText || "").trim();
                    if (!text || text.length < 5) return false;
                    if (text.includes("· Follow") || text.includes("Original audio") || text.includes("Find friends") || text.includes("Reels") || text.includes("Notifications")) return false;
                    return true;
                });
                if (candidates.length > 0) {
                    candidates.sort((a, b) => b.innerText.length - a.innerText.length);
                    caption = candidates[0].innerText.trim();
                }
            }

            // 3. Likes/Comments/Shares Counts
            const reactionEl = postEl.querySelector('a[href*="/reaction/profile/"], [aria-label*="reaction" i], [aria-label*="reacted to this" i], [aria-label*="React" i], [aria-label*="like" i]');
            if (reactionEl) {
                const txt = reactionEl.innerText || reactionEl.getAttribute('aria-label') || "";
                const m = txt.match(/([\\d,.]+[KMB]?)/i);
                if (m) likes = parseVal(m[1]);
            } else {
                const rxImg = postEl.querySelector('img[src*="reaction"], img[src*="emoji"]');
                if (rxImg) {
                    const p = rxImg.closest('span, div, a');
                    if (p) {
                        const m = p.innerText.match(/([\\d,.]+[KMB]?)/i);
                        if (m) likes = parseVal(m[1]);
                    }
                }
            }

            const hasCommentLabel = (node) => {
                let curr = node;
                while (curr && curr !== postEl) {
                    const label = (curr.getAttribute('aria-label') || "").toLowerCase();
                    const className = (curr.className || "").toLowerCase();
                    if (label.includes('comment') || className.includes('comment')) return true;
                    curr = curr.parentElement;
                }
                return false;
            };
            
            const hasShareLabel = (node) => {
                let curr = node;
                while (curr && curr !== postEl) {
                    const label = (curr.getAttribute('aria-label') || "").toLowerCase();
                    const className = (curr.className || "").toLowerCase();
                    if (label.includes('share') || label.includes('send') || label.includes('profile') || label.includes('post') || label.includes('timeline') || className.includes('share')) return true;
                    curr = curr.parentElement;
                }
                return false;
            };

            const allElements = Array.from(postEl.querySelectorAll('span, a, div'));
            for (const el of allElements) {
                if (el.children.length > 1) continue;
                
                const parentArticle = el.closest('div[role="article"]');
                if (parentArticle && parentArticle !== postEl) continue;
                
                const text = (el.innerText || "").trim();
                const m = text.match(/^([\\d,.]+[KMB]?)$/i);
                if (!m) continue;
                
                if (hasCommentLabel(el)) {
                    const val = parseVal(m[1]);
                    if (val > comments) comments = val;
                }
                if (hasShareLabel(el)) {
                    const val = parseVal(m[1]);
                    if (val > shares) shares = val;
                }
            }

            // Fallback metrics from line analysis (especially on Reels layout)
            if (likes === 0 && comments === 0) {
                const allText = postEl.innerText || "";
                const lines = allText.split('\\n').map(l => l.trim()).filter(Boolean);
                const metricIdx = lines.findIndex(l => /^[\\d.]+[KMB]?$/i.test(l));
                if (metricIdx !== -1) {
                    likes = parseVal(lines[metricIdx]);
                    if (lines[metricIdx + 1] && /^[\\d.]+[KMB]?$/i.test(lines[metricIdx + 1])) {
                        comments = parseVal(lines[metricIdx + 1]);
                    }
                    if (lines[metricIdx + 2] && /^[\\d.]+[KMB]?$/i.test(lines[metricIdx + 2])) {
                        shares = parseVal(lines[metricIdx + 2]);
                    }
                }
            }

            // 4. Media URLs (images and videos)
            const imgs = Array.from(postEl.querySelectorAll('img'));
            for (const img of imgs) {
                const parentArticle = img.closest('div[role="article"]');
                if (parentArticle && parentArticle !== postEl) continue;
                
                const src = img.getAttribute('src');
                if (src && src.includes('scontent')) {
                    if (src.includes('100x100') || src.includes('50x50') || src.includes('40x40') || src.includes('75x75')) continue;
                    if (img.closest('[role="toolbar"]') || img.closest('[aria-label*="reaction" i]')) continue;
                    mediaUrls.push(src);
                }
            }

            const videoEls = Array.from(postEl.querySelectorAll('video'));
            for (const v of videoEls) {
                const src = v.currentSrc || v.src || v.querySelector('source')?.src;
                if (src && !src.startsWith('blob:') && !mediaUrls.includes(src)) {
                    mediaUrls.push(src);
                }
                const poster = v.poster || v.getAttribute('poster');
                if (poster && !mediaUrls.includes(poster)) mediaUrls.push(poster);
            }

            return { likes, comments, shares, caption, mediaUrls, postId, postUrl, timestampStr, isComment: false };
        }
        """
        
        # Hover over the query-only timestamp link to trigger Facebook's dynamic href update
        try:
            ts_link = post_el.locator('a[href^="?__cft__"], a[href^="?__tn__"]').first
            if ts_link.count() > 0:
                ts_link.hover()
                page.wait_for_timeout(500)
        except Exception:
            pass
            
        post_data = {"likes": 0, "comments": 0, "shares": 0, "caption": "", "mediaUrls": [], "postId": None, "postUrl": None, "timestampStr": None, "isComment": False}
        try:
            post_data = post_el.evaluate(js_post_extractor, is_single_post)
        except Exception as je:
            self.logger.warning(f"Failed to evaluate unified JS post extractor: {je}")
            
        if post_data.get("isComment") and not is_single_post:
            return None
            
        post_id = post_data.get("postId")
        post_url = post_data.get("postUrl")
        timestamp_str = post_data.get("timestampStr")
        caption = post_data.get("caption") or ""
        media_urls = post_data.get("mediaUrls") or []
        like_count = post_data.get("likes") or 0
        comment_count = post_data.get("comments") or 0
        share_count = post_data.get("shares") or 0
        
        # If post_id wasn't found from links, try hovering more query-only links to resolve them
        if not post_id and not is_single_post:
            try:
                cft_links = post_el.locator('a[href^="?__cft__"], a[href^="?__tn__"]')
                for li in range(min(cft_links.count(), 5)):
                    link = cft_links.nth(li)
                    try:
                        link.hover()
                        page.wait_for_timeout(400)
                    except Exception:
                        continue
                # Re-evaluate the extractor after hovering
                post_data2 = post_el.evaluate(js_post_extractor, is_single_post)
                if post_data2.get("postId"):
                    post_id = post_data2["postId"]
                    post_url = post_data2.get("postUrl")
                    if not timestamp_str:
                        timestamp_str = post_data2.get("timestampStr")
            except Exception:
                pass
        
        # Fallback post_id resolution from page URL if on single post
        if not post_id and is_single_post:
            m_id = re.search(r'/reel/([a-zA-Z0-9_-]+)', page.url) or re.search(r'/posts/([a-zA-Z0-9_-]+)', page.url) or re.search(r'fbid=([a-zA-Z0-9_-]+)', page.url)
            if m_id:
                post_id = m_id.group(1)
                post_url = page.url
                
        # Generate fallback post_id from caption hash if still not found
        if not post_id:
            if caption:
                post_id = f"fb_{hashlib.md5(caption.encode('utf-8')).hexdigest()[:12]}"
                post_url = None
                self.logger.debug(f"Generated fallback post_id from caption hash: {post_id}")
            else:
                # No post ID and no caption — likely not a real post
                return None
            
        if post_id in seen_post_ids:
            return None
        seen_post_ids.add(post_id)
        
        hashtags = re.findall(r"#(\w+)", caption)
        mentions = re.findall(r"@(\w+)", caption)
        
        post_type = "photo"
        if "video" in caption.lower() or (post_url and "watch" in post_url) or post_el.locator("video").count() > 0 or (post_url and "/reel/" in post_url):
            post_type = "video"
        elif post_url and "/reel/" in post_url:
            post_type = "reel"
        elif len(media_urls) > 1:
            post_type = "carousel"
            
        timestamp = None
        if timestamp_str:
            timestamp = parse_facebook_date(timestamp_str)
        if not timestamp:
            timestamp = int(time.time())
            
        comments_list = []
        
        # Click "View more comments" / expansion links to load more comments
        if self.max_comments > 0:
            try:
                expand_js = """
                (postEl) => {
                    const patterns = [
                        'View more comments',
                        'See more comments',
                        'View previous comments',
                        'View all',
                    ];
                    // Find ALL elements with role="button" (any tag)
                    const allElements = postEl.querySelectorAll('[role="button"]');
                    for (const el of allElements) {
                        const text = (el.innerText || '').trim();
                        for (const pattern of patterns) {
                            if (text === pattern || text.startsWith(pattern)) {
                                el.scrollIntoView({ block: 'center' });
                                el.click();
                                return true;
                            }
                        }
                    }
                    return false;
                }
                """
                for click_attempt in range(8):
                    clicked = post_el.evaluate(expand_js)
                    if not clicked:
                        break
                    page.wait_for_timeout(2500)
                    
                    # Check if we already have enough comment elements
                    current_comments = post_el.locator('div[role="article"]').count()
                    if current_comments >= self.max_comments:
                        break
            except Exception as expand_err:
                self.logger.debug(f"Comment expansion stopped: {expand_err}")
        
        comment_locators = post_el.locator('div[role="article"]')
        comment_count_dom = comment_locators.count()
        
        for c_idx in range(comment_count_dom):
            if len(comments_list) >= self.max_comments:
                break
                
            c_el = comment_locators.nth(c_idx)
            comment_obj = self._parse_single_comment_element(c_el, format_iso_timestamp(timestamp))
            if comment_obj:
                comments_list.append(comment_obj)
                self.stats["comments_scraped"] += 1
            
        engagement = Engagement(
            like_count=like_count,
            comment_count=comment_count,
            share_count=share_count,
            save_count=None,
            play_count=None,
            view_count=None
        )
        
        media_list = []
        for m_idx, m_url in enumerate(media_urls):
            m_item_type = "video" if (".mp4" in m_url.lower() or post_type in ("video", "reel")) else "image"
            ext = "mp4" if m_item_type == "video" else "jpg"
            media_list.append(MediaItem(
                media_index=m_idx,
                media_type=m_item_type,
                media_url=m_url,
                local_path=f"media/{post_id}_{m_idx}.{ext}",
                width=None,
                height=None,
                duration_sec=None
            ))
            
        # Extract check-in / location if present in post
        loc_data = None
        m_loc = re.search(r'(?:—\s*at|is\s+at|in)\s+([A-Za-z0-9\s,.-]+?)(?:\.|\n|$)', caption)
        try:
            place_link = post_el.locator('a[href*="/pages/"], a[href*="facebook.com/places/"], a[href*="/location/"]')
            if place_link.count() > 0:
                p_text = place_link.first.inner_text().strip()
                if p_text and len(p_text) > 1:
                    loc_data = LocationData(name=p_text, city=p_text.split(",")[0].strip() if "," in p_text else p_text)
            elif m_loc:
                p_name = m_loc.group(1).strip()
                if 2 < len(p_name) < 80:
                    loc_data = LocationData(name=p_name, city=p_name.split(",")[0].strip() if "," in p_name else p_name)
        except Exception:
            pass

        return Post(
            post_id=post_id,
            post_url=post_url,
            post_type=post_type,
            caption=caption,
            hashtags=hashtags,
            mentions=mentions,
            posted_at=format_iso_timestamp(timestamp),
            engagement=engagement,
            media=media_list,
            location=loc_data,
            comments=comments_list
        )

    def discover_posts(self, target: str, hashtag: bool = False) -> tuple[UserProfile, list[str]]:
        """Scrape Facebook profile/page data and posts."""
        self.stats["attempted"] += 1
        
        from scrapling.engines._browsers._controllers import DynamicSession
        kwargs = self.get_fetcher_kwargs()
        
        if hashtag:
            target_clean = target.lstrip("#").strip()
            if "hashtag/" in target_clean:
                target_clean = target_clean.split("hashtag/")[-1].strip("/")
            username = target_clean
            profile_url = f"https://www.facebook.com/hashtag/{target_clean}/"
            self.logger.info(f"Scraping Facebook hashtag for discovery: #{target_clean}")
        else:
            target_clean = target.strip()
            if target_clean.startswith("http://") or target_clean.startswith("https://"):
                from urllib.parse import urlparse
                parts = [p for p in urlparse(target_clean).path.strip("/").split("/") if p]
                if parts:
                    target_clean = parts[0]
            target_clean = target_clean.lstrip("@").strip()
            username = target_clean
            profile_url = f"https://www.facebook.com/{username}/"
            self.logger.info(f"Scraping Facebook profile for discovery: {username}")
        
        # Result containers
        result_container = {
            "profile": None,
            "posts": [], "shortcodes": [],
            "error": None,
            "error_type": None
        }
        
        def page_action_callback(page):
            try:
                # Wait for content to stabilize
                page.wait_for_timeout(8000)
                page.keyboard.press("Escape")
                
                # Check if private profile or restricted page
                body_text = page.locator("body").inner_text()
                if "Content Not Found" in body_text or "This content isn't available right now" in body_text:
                    result_container["error"] = f"Facebook {'hashtag #' + username if hashtag else 'profile ' + username} is unavailable or not found."
                    result_container["error_type"] = "ProfileNotFoundError"
                    return
                    
                # Verify login session cookies are valid
                login_btn = page.locator('a[href*="/login/"], a[href*="/login.php"]')
                is_logged_out = login_btn.count() > 0 or "Log in or sign up" in body_text or "Log In" in page.title()
                if is_logged_out:
                    result_container["error"] = "Facebook session cookies in fb_cookies.txt are invalid or expired. Please update the cookies file with a fresh login session."
                    result_container["error_type"] = "DetectionError"
                    return
                    
                if hashtag:
                    identity = Identity(
                        username=f"tag_{username}",
                        full_name=f"Hashtag: #{username}",
                        user_id="0",
                        profile_pic_url=None,
                        profile_pic_local=None,
                        is_verified=False,
                        account_type="hashtag",
                        external_url=None
                    )
                    bio_stats = BioStats(
                        bio=f"Facebook hashtag explore page for #{username}",
                        follower_count=0,
                        following_count=0,
                        post_count=0,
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
                else:
                    # Perform parsing of profile details at the top scroll position
                    self.logger.info("Parsing Facebook profile metadata...")
                    
                    # 1. Parse Profile Name
                    full_name = None
                    meta_title_loc = page.locator('meta[property="og:title"]')
                    if meta_title_loc.count() > 0:
                        meta_val = meta_title_loc.first.get_attribute("content")
                        if meta_val:
                            full_name = meta_val.split("|")[0].split("-")[0].strip()
                            
                    if not full_name:
                        name_locator = page.locator("h1")
                        for h_idx in range(name_locator.count()):
                            txt = name_locator.nth(h_idx).inner_text().strip()
                            if txt and txt not in ("Notifications", "Facebook", "Search results", "Menu", "Navigation", "Search"):
                                full_name = txt
                                break
                                
                    if not full_name:
                        # Fallback to page title
                        title = page.title()
                        if title:
                            title_clean = title.split("|")[0].split("-")[0].strip()
                            title_clean = re.sub(r"\(\d+\+?\)\s*", "", title_clean).strip()
                            if title_clean and title_clean not in ("Facebook", "Notifications", "Home"):
                                full_name = title_clean
                    if not full_name:
                        full_name = username
                            
                    # 0. User ID Extraction from HTML source
                    html_content = page.content()
                    user_id = "0"
                    m_page_id = re.search(r'"pageID":"(\d+)"', html_content) or \
                                re.search(r'"profile_id":"?(\d+)"?', html_content) or \
                                re.search(r'"userID":"?(\d+)"?', html_content) or \
                                re.search(r'meta property="page_id" content="(\d+)"', html_content) or \
                                re.search(r'fb://page/(\d+)', html_content) or \
                                re.search(r'fb://profile/(\d+)', html_content) or \
                                re.search(r'"entity_id":"?(\d+)"?', html_content)
                    if m_page_id:
                        user_id = m_page_id.group(1)

                    # 2. Parse Bio / Intro text
                    bio = None
                    intro_locator = page.locator('div:has-text("Intro")')
                    if intro_locator.count() > 0:
                        bio_text = intro_locator.first.inner_text()
                        bio = bio_text.replace("Intro", "").strip()
                        
                    # 3. Parse Followers / Following / Likes / Friends via RegEx on page text
                    followers_count = 0
                    following_count = 0
                    post_count = 0
                    
                    body_text = page.locator("body").inner_text()
                    m_followers = re.search(r"([\d,.]+[KMB]?)\s*followers", body_text, re.IGNORECASE)
                    if m_followers:
                        followers_count = parse_compact_number(m_followers.group(1))
                    else:
                        m_people = re.search(r"Followed by\s*([\d,.]+[KMB]?)\s*people", body_text, re.IGNORECASE)
                        if m_people:
                            followers_count = parse_compact_number(m_people.group(1))
                            
                    m_likes = re.search(r"([\d,.]+[KMB]?)\s*likes", body_text, re.IGNORECASE)
                    if m_likes and followers_count == 0:
                        followers_count = parse_compact_number(m_likes.group(1))
                        
                    m_friends = re.search(r"([\d,.]+[KMB]?)\s*friends", body_text, re.IGNORECASE)
                    if m_friends and followers_count == 0:
                        followers_count = parse_compact_number(m_friends.group(1))
                        
                    # 4. Profile Photo URL (avoid default generic silhouette t1.30497-1 and facebook logo)
                    profile_photo_url = None
                    photo_selectors = [
                        'div[aria-label*="profile picture" i] img',
                        'a[aria-label*="profile picture" i] img',
                        'img[aria-label="Profile picture"]',
                        'img[aria-label*="profile" i]',
                        'svg image',
                        'img[src*="scontent"]'
                    ]
                    for sel in photo_selectors:
                        img_loc = page.locator(sel)
                        for i_idx in range(img_loc.count()):
                            src = img_loc.nth(i_idx).get_attribute("src") or img_loc.nth(i_idx).get_attribute("xlink:href")
                            if src and src.startswith("http") and not ("t1.30497-1" in src or "453178253" in src or "facebook_logo" in src or "fb_icon" in src):
                                profile_photo_url = src
                                break
                        if profile_photo_url:
                            break
                    if profile_photo_url:
                        profile_photo_url = re.sub(r'[?&]ctp=[^&]+', '', profile_photo_url)
                        profile_photo_url = re.sub(r'[?&]cstp=[^&]+', '', profile_photo_url)

                    # 5. Verified Status
                    is_verified = page.locator('[aria-label="Verified"], [aria-label*="verified" i]').count() > 0
                    
                    # 6. External Link
                    external_link = None
                    link_locs = page.locator('a[href*="l.facebook.com"]')
                    if link_locs.count() > 0:
                        raw_href = link_locs.first.get_attribute("href")
                        m_url = re.search(r"[?&]u=([^&]+)", raw_href)
                        if m_url:
                            import urllib.parse
                            external_link = urllib.parse.unquote(m_url.group(1))
                        else:
                            external_link = raw_href
                            
                    # Determine Category & Account Type
                    category = None
                    cat_match = re.search(r'([A-Za-z\s]+)\s*·\s*[\d\.]+[KMB]?\s*like', body_text, re.IGNORECASE)
                    if cat_match:
                        category = cat_match.group(1).strip()
                        
                    account_type = "personal"
                    if is_verified or category or "Page" in body_text or "page" in body_text or "Government official" in body_text or "Politician" in body_text or "Public figure" in body_text:
                        account_type = "business"
                    elif "Creator" in body_text or "creator" in body_text:
                        account_type = "creator"
                        
                    profile_photo_ext = "jpg"
                    if profile_photo_url:
                        from utils.media import get_file_extension
                        profile_photo_ext = get_file_extension(profile_photo_url)
                        
                    identity = Identity(
                        username=username,
                        full_name=full_name,
                        user_id=user_id,
                        profile_pic_url=profile_photo_url,
                        profile_pic_local=f"profile_photo.{profile_photo_ext}" if profile_photo_url else None,
                        is_verified=is_verified,
                        account_type=account_type,
                        external_url=external_link
                    )
                    
                    bio_stats = BioStats(
                        bio=bio,
                        follower_count=followers_count,
                        following_count=following_count,
                        post_count=post_count,
                        is_private=False,
                        is_business=account_type == "business",
                        category=category,
                        scraped_at=format_iso_timestamp(None)
                    )
                    
                    profile = UserProfile(
                        identity=identity,
                        bio_stats=bio_stats,
                        posts=[]
                    )
                    result_container["profile"] = profile
                    
                    # 7. Navigate to "Posts" tab to ensure timeline view
                    self.logger.info("Navigating to Posts tab...")
                    try:
                        posts_tab = page.locator(f'a[href*="/{username}/"]').filter(has_text="Posts")
                        if posts_tab.count() > 0:
                            posts_tab.first.click()
                            page.wait_for_timeout(3000)
                            self.logger.info("Clicked Posts tab successfully.")
                    except Exception as tab_err:
                        self.logger.warning(f"Could not navigate to Posts tab: {tab_err}")
                
                # 8. Scroll page dynamically to load enough posts
                self.logger.info("Scrolling feed to load posts...")
                max_scroll_attempts = 15
                last_count = 0
                no_new_scrolls = 0
                
                for attempt in range(max_scroll_attempts):
                    action_btns = page.locator('[aria-label*="Actions for this post"]')
                    count = action_btns.count()
                            
                    self.logger.info(f"Scroll attempt {attempt + 1}: Found {count} top-level posts (target: {self.max_posts})")
                    if count >= self.max_posts:
                        break
                    
                    if count > 0 and count == last_count:
                        no_new_scrolls += 1
                        if no_new_scrolls >= 3:
                            self.logger.info("No new posts loaded. Stopping scroll loop.")
                            break
                    else:
                        no_new_scrolls = 0
                        
                    last_count = count
                    
                    page.keyboard.press("Escape")
                    scroll_distance = random.randint(1000, 1600)
                    page.evaluate(f"window.scrollBy(0, {scroll_distance})")
                    page.wait_for_timeout(random.randint(2000, 3500))
                    
                # 9. Find post containers by walking up from "Actions for this post" buttons
                post_containers = self._find_post_containers(page)
                self.logger.info(f"Found {len(post_containers)} post containers in the DOM.")
                
                seen_post_ids = set()
                shortcodes = []
                for idx, post_el in enumerate(post_containers):
                    if len(shortcodes) >= self.max_posts:
                        break
                        
                    post_obj = self._parse_post_element(page, post_el, username, seen_post_ids)
                    if post_obj:
                        sc = post_obj.post_url or post_obj.post_id
                        if sc and sc not in shortcodes:
                            shortcodes.append(sc)
                
                # Fallback: DOM link extraction if containers returned fewer than max_posts
                if len(shortcodes) < self.max_posts:
                    link_locs = page.locator('a[href*="/posts/"], a[href*="story_fbid="], a[href*="/reel/"], a[href*="/permalink/"]')
                    for l_idx in range(link_locs.count()):
                        if len(shortcodes) >= self.max_posts:
                            break
                        try:
                            href = link_locs.nth(l_idx).get_attribute("href")
                            if href and not ("comment_id=" in href or "reply_comment_id=" in href):
                                clean_href = href.split("?")[0] if "/posts/" in href or "/reel/" in href else href
                                if not clean_href.startswith("http"):
                                    clean_href = f"https://www.facebook.com{clean_href}"
                                if clean_href not in shortcodes:
                                    shortcodes.append(clean_href)
                        except Exception:
                            continue
                
                if result_container["profile"] and hasattr(result_container["profile"], "bio_stats"):
                    result_container["profile"].bio_stats.post_count = len(shortcodes)
                result_container["shortcodes"] = shortcodes
                    
            except Exception as e:
                result_container["error"] = str(e)
                
        with DynamicSession(**kwargs) as session:
            self.logger.info(f"Navigating to {profile_url}")
            res = session.fetch(profile_url, page_action=page_action_callback)
            
            if check_facebook_block(res):
                raise DetectionError(f"Blocked or redirected to login wall while visiting {profile_url}")
                
            if res.status == 404:
                raise ProfileNotFoundError(f"Facebook profile/page '{username}' not found.")
                
        if result_container["error"]:
            err_msg = result_container["error"]
            err_type = result_container.get("error_type")
            if err_type == "ProfileNotFoundError":
                raise ProfileNotFoundError(err_msg)
            elif err_type == "DetectionError":
                raise DetectionError(err_msg)
            else:
                raise RuntimeError(err_msg)

        if not result_container["profile"]:
            identity = Identity(
                username=username,
                full_name=username,
                user_id="0",
                profile_pic_url=None,
                profile_pic_local=None,
                is_verified=False,
                account_type="personal",
                external_url=None
            )
            bio_stats = BioStats(
                bio=None,
                follower_count=0,
                following_count=0,
                post_count=len(result_container.get("shortcodes", [])),
                is_private=False,
                is_business=False,
                category=None,
                scraped_at=format_iso_timestamp(None)
            )
            result_container["profile"] = UserProfile(
                identity=identity,
                bio_stats=bio_stats,
                posts=[]
            )
                
        self.stats["succeeded"] += 1
        return result_container["profile"], result_container.get("shortcodes", [])

    def scrape_post(self, target_username: str, shortcode: str, page) -> Post:
        """Fetch details for a single Facebook post via permalink/ID using an open browser page context."""
        if shortcode.startswith("http"):
            post_url = shortcode
        else:
            post_url = f"https://www.facebook.com/{target_username}/posts/{shortcode}"
            
        self.logger.info(f"Scraping FB post: {post_url}")
        
        try:
            page.goto(post_url, wait_until="domcontentloaded", timeout=15000)
            page.wait_for_timeout(3000)
            
            # Check if we got redirected to a login wall or block page
            current_url = page.url.lower()
            if "login" in current_url or "checkpoint" in current_url or "consent" in current_url:
                from scrapers.base import DetectionError
                raise DetectionError(f"Redirected to {current_url} while scraping {post_url}. Cookie may be expired or blocked.")
                
        except Exception as e:
            from scrapers.base import DetectionError
            if isinstance(e, DetectionError):
                raise e
            self.logger.warning(f"Navigation to {post_url} failed: {e}")
            return None
            
        post_containers = self._find_post_containers(page)
        if not post_containers:
            main_loc = page.locator('div[role="main"]')
            if main_loc.count() > 0:
                post_containers = [main_loc.first]
            else:
                post_containers = [page.locator("body").first]
            
        post_el = post_containers[0]
        seen_post_ids = set()
        post_obj = self._parse_post_element(page, post_el, target_username, seen_post_ids, is_single_post=True)
        
        if post_obj:
            if not post_obj.post_id or post_obj.post_id.startswith("fb_"):
                m_sid = re.search(r'/reel/([a-zA-Z0-9_-]+)', post_url) or re.search(r'/posts/([a-zA-Z0-9_-]+)', post_url) or re.search(r'fbid=([a-zA-Z0-9_-]+)', post_url)
                post_obj.post_id = m_sid.group(1) if m_sid else shortcode
            if not post_obj.post_url:
                post_obj.post_url = post_url
            self._fetch_comments_for_posts(page, [post_obj], target_username)
            self.stats["posts_scraped"] += 1
            return post_obj
        return None

    def scrape_profile(self, username: str) -> Dict[str, Any]:
        """Scrape Facebook profile/page data and posts."""
        self.stats["attempted"] += 1
        
        from scrapling.engines._browsers._controllers import DynamicSession
        kwargs = self.get_fetcher_kwargs()
        
        profile_url = f"https://www.facebook.com/{username}/"
        self.logger.info(f"Scraping Facebook profile: {username}")
        
        # Result containers
        result_container = {
            "profile": None,
            "posts": [],
            "error": None,
            "error_type": None
        }
        
        def page_action_callback(page):
            try:
                # Wait for content to stabilize
                page.wait_for_timeout(8000)
                page.keyboard.press("Escape")
                
                # Check if private profile or restricted page
                body_text = page.locator("body").inner_text()
                if "Content Not Found" in body_text or "This content isn't available right now" in body_text:
                    result_container["error"] = f"Facebook profile '{username}' is unavailable or not found."
                    result_container["error_type"] = "ProfileNotFoundError"
                    return
                    
                # Verify login session cookies are valid
                login_btn = page.locator('a[href*="/login/"], a[href*="/login.php"]')
                is_logged_out = login_btn.count() > 0 or "Log in or sign up" in body_text or "Log In" in page.title()
                if is_logged_out:
                    result_container["error"] = "Facebook session cookies in fb_cookies.txt are invalid or expired. Please update the cookies file with a fresh login session."
                    result_container["error_type"] = "DetectionError"
                    return
                    
                # Perform parsing of profile details at the top scroll position
                self.logger.info("Parsing Facebook profile metadata...")
                
                # 1. Parse Profile Name
                full_name = None
                meta_title_loc = page.locator('meta[property="og:title"]')
                if meta_title_loc.count() > 0:
                    meta_val = meta_title_loc.first.get_attribute("content")
                    if meta_val:
                        # e.g., "Narendra Modi | Facebook" -> "Narendra Modi"
                        full_name = meta_val.split("|")[0].split("-")[0].strip()
                        
                if not full_name:
                    name_locator = page.locator("h1")
                    for h_idx in range(name_locator.count()):
                        txt = name_locator.nth(h_idx).inner_text().strip()
                        if txt and txt not in ("Notifications", "Facebook", "Search results", "Menu", "Navigation", "Search"):
                            full_name = txt
                            break
                            
                if not full_name:
                    # Fallback to page title
                    title = page.title()
                    if title:
                        title_clean = title.split("|")[0].split("-")[0].strip()
                        # Remove notification counts like (20+) or (1)
                        title_clean = re.sub(r"\(\d+\+?\)\s*", "", title_clean).strip()
                        if title_clean and title_clean not in ("Facebook", "Notifications", "Home"):
                            full_name = title_clean
                if not full_name:
                    full_name = username
                        
                # 0. User ID Extraction from HTML source
                html_content = page.content()
                user_id = "0"
                m_page_id = re.search(r'"pageID":"(\d+)"', html_content) or \
                            re.search(r'"profile_id":"?(\d+)"?', html_content) or \
                            re.search(r'"userID":"?(\d+)"?', html_content) or \
                            re.search(r'meta property="page_id" content="(\d+)"', html_content) or \
                            re.search(r'fb://page/(\d+)', html_content) or \
                            re.search(r'fb://profile/(\d+)', html_content) or \
                            re.search(r'"entity_id":"?(\d+)"?', html_content)
                if m_page_id:
                    user_id = m_page_id.group(1)

                # 2. Parse Bio / Intro text
                bio = None
                intro_locator = page.locator('div:has-text("Intro")')
                if intro_locator.count() > 0:
                    bio_text = intro_locator.first.inner_text()
                    bio = bio_text.replace("Intro", "").strip()
                    
                # 3. Parse Followers / Following / Likes / Friends via RegEx on page text
                followers_count = 0
                following_count = 0
                post_count = 0
                
                body_text = page.locator("body").inner_text()
                m_followers = re.search(r"([\d,.]+[KMB]?)\s*followers", body_text, re.IGNORECASE)
                if m_followers:
                    followers_count = parse_compact_number(m_followers.group(1))
                else:
                    m_people = re.search(r"Followed by\s*([\d,.]+[KMB]?)\s*people", body_text, re.IGNORECASE)
                    if m_people:
                        followers_count = parse_compact_number(m_people.group(1))
                        
                m_likes = re.search(r"([\d,.]+[KMB]?)\s*likes", body_text, re.IGNORECASE)
                if m_likes and followers_count == 0:
                    followers_count = parse_compact_number(m_likes.group(1))
                    
                m_friends = re.search(r"([\d,.]+[KMB]?)\s*friends", body_text, re.IGNORECASE)
                if m_friends and followers_count == 0:
                    followers_count = parse_compact_number(m_friends.group(1))
                    
                # 4. Profile Photo URL (avoid default generic silhouette t1.30497-1 and facebook logo)
                profile_photo_url = None
                photo_selectors = [
                    'div[aria-label*="profile picture" i] img',
                    'a[aria-label*="profile picture" i] img',
                    'img[aria-label="Profile picture"]',
                    'img[aria-label*="profile" i]',
                    'svg image',
                    'img[src*="scontent"]'
                ]
                for sel in photo_selectors:
                    img_loc = page.locator(sel)
                    for i_idx in range(img_loc.count()):
                        src = img_loc.nth(i_idx).get_attribute("src") or img_loc.nth(i_idx).get_attribute("xlink:href")
                        if src and src.startswith("http") and not ("t1.30497-1" in src or "453178253" in src or "facebook_logo" in src or "fb_icon" in src):
                            profile_photo_url = src
                            break
                    if profile_photo_url:
                        break
                if profile_photo_url:
                    profile_photo_url = re.sub(r'[?&]ctp=[^&]+', '', profile_photo_url)
                    profile_photo_url = re.sub(r'[?&]cstp=[^&]+', '', profile_photo_url)

                # 5. Verified Status
                is_verified = page.locator('[aria-label="Verified"], [aria-label*="verified" i]').count() > 0
                
                # 6. External Link
                external_link = None
                link_locs = page.locator('a[href*="l.facebook.com"]')
                if link_locs.count() > 0:
                    raw_href = link_locs.first.get_attribute("href")
                    m_url = re.search(r"[?&]u=([^&]+)", raw_href)
                    if m_url:
                        import urllib.parse
                        external_link = urllib.parse.unquote(m_url.group(1))
                    else:
                        external_link = raw_href
                        
                # Determine Category & Account Type
                category = None
                cat_match = re.search(r'([A-Za-z\s]+)\s*·\s*[\d\.]+[KMB]?\s*like', body_text, re.IGNORECASE)
                if cat_match:
                    category = cat_match.group(1).strip()
                    
                account_type = "personal"
                if is_verified or category or "Page" in body_text or "page" in body_text or "Government official" in body_text or "Politician" in body_text or "Public figure" in body_text:
                    account_type = "business"
                elif "Creator" in body_text or "creator" in body_text:
                    account_type = "creator"
                    
                profile_photo_ext = "jpg"
                if profile_photo_url:
                    from utils.media import get_file_extension
                    profile_photo_ext = get_file_extension(profile_photo_url)
                    
                identity = Identity(
                    username=username,
                    full_name=full_name,
                    user_id=user_id,
                    profile_pic_url=profile_photo_url,
                    profile_pic_local=f"profile_photo.{profile_photo_ext}" if profile_photo_url else None,
                    is_verified=is_verified,
                    account_type=account_type,
                    external_url=external_link
                )
                
                bio_stats = BioStats(
                    bio=bio,
                    follower_count=followers_count,
                    following_count=following_count,
                    post_count=post_count,
                    is_private=False,
                    is_business=account_type == "business",
                    category=category,
                    scraped_at=format_iso_timestamp(None)
                )
                
                profile = UserProfile(
                    identity=identity,
                    bio_stats=bio_stats,
                    posts=[]
                )
                result_container["profile"] = profile
                
                # 7. Navigate to "Posts" tab to ensure timeline view
                self.logger.info("Navigating to Posts tab...")
                try:
                    posts_tab = page.locator(f'a[href*="/{username}/"]').filter(has_text="Posts")
                    if posts_tab.count() > 0:
                        posts_tab.first.click()
                        page.wait_for_timeout(3000)
                        self.logger.info("Clicked Posts tab successfully.")
                except Exception as tab_err:
                    self.logger.warning(f"Could not navigate to Posts tab: {tab_err}")
                
                # 8. Scroll page dynamically to load enough posts
                self.logger.info("Scrolling feed to load posts...")
                max_scroll_attempts = 15
                last_count = 0
                no_new_scrolls = 0
                
                for attempt in range(max_scroll_attempts):
                    action_btns = page.locator('[aria-label*="Actions for this post"]')
                    count = action_btns.count()
                            
                    self.logger.info(f"Scroll attempt {attempt + 1}: Found {count} top-level posts (target: {self.max_posts})")
                    if count >= self.max_posts:
                        break
                    
                    if count > 0 and count == last_count:
                        no_new_scrolls += 1
                        if no_new_scrolls >= 3:
                            self.logger.info("No new posts loaded. Stopping scroll loop.")
                            break
                    else:
                        no_new_scrolls = 0
                        
                    last_count = count
                    
                    page.keyboard.press("Escape")
                    scroll_distance = random.randint(1000, 1600)
                    page.evaluate(f"window.scrollBy(0, {scroll_distance})")
                    page.wait_for_timeout(random.randint(2000, 3500))
                    
                # 9. Find post containers by walking up from "Actions for this post" buttons
                post_containers = self._find_post_containers(page)
                self.logger.info(f"Found {len(post_containers)} post containers in the DOM.")
                
                seen_post_ids = set()
                for idx, post_el in enumerate(post_containers):
                    if len(result_container["posts"]) >= self.max_posts:
                        break
                        
                    post_obj = self._parse_post_element(page, post_el, username, seen_post_ids)
                    if post_obj:
                        result_container["posts"].append(post_obj)
                        self.stats["posts_scraped"] += 1
                self._fetch_comments_for_posts(page, result_container["posts"], username)
                
                # Sort posts chronologically by posted_at timestamp descending (newest first)
                result_container["posts"].sort(key=lambda p: p.posted_at or "", reverse=True)
                bio_stats.post_count = len(result_container["posts"])
                profile.posts = result_container["posts"]
                    
            except Exception as e:
                result_container["error"] = str(e)
                
        with DynamicSession(**kwargs) as session:
            self.logger.info(f"Navigating to {profile_url}")
            res = session.fetch(profile_url, page_action=page_action_callback)
            
            if check_facebook_block(res):
                raise DetectionError(f"Blocked or redirected to login wall while visiting {profile_url}")
                
            if res.status == 404:
                raise ProfileNotFoundError(f"Facebook profile/page '{username}' not found.")
                
        if result_container["error"]:
            err_msg = result_container["error"]
            err_type = result_container.get("error_type")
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

    def scrape_hashtag(self, tag_name: str) -> Dict[str, Any]:
        """Scrape Facebook hashtag posts."""
        self.stats["attempted"] += 1
        
        # Clean tag_name
        tag_name = tag_name.lstrip("#").strip()
        
        from scrapling.engines._browsers._controllers import DynamicSession
        kwargs = self.get_fetcher_kwargs()
        
        hashtag_url = f"https://www.facebook.com/hashtag/{tag_name}/"
        self.logger.info(f"Scraping Facebook hashtag: #{tag_name}")
        
        # Result containers
        result_container = {
            "profile": None,
            "posts": [],
            "error": None,
            "error_type": None
        }
        
        def page_action_callback(page):
            try:
                # Wait for content to stabilize
                page.wait_for_timeout(8000)
                page.keyboard.press("Escape")
                
                # Check if restricted page
                body_text = page.locator("body").inner_text()
                if "Content Not Found" in body_text or "This content isn't available right now" in body_text:
                    result_container["error"] = f"Facebook hashtag '#{tag_name}' is unavailable or not found."
                    result_container["error_type"] = "ProfileNotFoundError"
                    return
                    
                # Verify login session cookies are valid
                login_btn = page.locator('a[href*="/login/"], a[href*="/login.php"]')
                is_logged_out = login_btn.count() > 0 or "Log in or sign up" in body_text or "Log In" in page.title()
                if is_logged_out:
                    result_container["error"] = "Facebook session cookies in fb_cookies.txt are invalid or expired. Please update the cookies file with a fresh login session."
                    result_container["error_type"] = "DetectionError"
                    return
                    
                # Perform parsing of hashtag details at the top scroll position
                self.logger.info("Constructing hashtag identity metadata...")
                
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
                    bio=f"Facebook hashtag page for #{tag_name}",
                    follower_count=0,
                    following_count=0,
                    post_count=0,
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
                
                # Extract posts
                # Scroll page dynamically to load enough posts
                self.logger.info("Scrolling hashtag feed to load posts...")
                max_scroll_attempts = 15
                last_count = 0
                no_new_scrolls = 0
                
                for attempt in range(max_scroll_attempts):
                    action_btns = page.locator('[aria-label*="Actions for this post"]')
                    count = action_btns.count()
                            
                    self.logger.info(f"Scroll attempt {attempt + 1}: Found {count} top-level posts (target: {self.max_posts})")
                    if count >= self.max_posts:
                        break
                    
                    if count > 0 and count == last_count:
                        no_new_scrolls += 1
                        if no_new_scrolls >= 3:
                            self.logger.info("No new posts loaded. Stopping scroll loop.")
                            break
                    else:
                        no_new_scrolls = 0
                        
                    last_count = count
                    
                    page.keyboard.press("Escape")
                    scroll_distance = random.randint(1000, 1600)
                    page.evaluate(f"window.scrollBy(0, {scroll_distance})")
                    page.wait_for_timeout(random.randint(2000, 3500))
                    
                # Find post containers by walking up from "Actions for this post" buttons
                post_containers = self._find_post_containers(page)
                self.logger.info(f"Found {len(post_containers)} post containers in the DOM.")
                
                seen_post_ids = set()
                for idx, post_el in enumerate(post_containers):
                    if len(result_container["posts"]) >= self.max_posts:
                        break
                        
                    post_obj = self._parse_post_element(page, post_el, f"hashtag/{tag_name}", seen_post_ids)
                    if post_obj:
                        result_container["posts"].append(post_obj)
                        self.stats["posts_scraped"] += 1
                self._fetch_comments_for_posts(page, result_container["posts"])
                profile.posts = result_container["posts"]
                    
            except Exception as e:
                result_container["error"] = str(e)
                
        with DynamicSession(**kwargs) as session:
            self.logger.info(f"Navigating to {hashtag_url}")
            res = session.fetch(hashtag_url, page_action=page_action_callback)
            
            if check_facebook_block(res):
                raise DetectionError(f"Blocked or redirected to login wall while visiting {hashtag_url}")
                
            if res.status == 404:
                raise ProfileNotFoundError(f"Facebook hashtag '#{tag_name}' not found.")
                
        if result_container["error"]:
            err_msg = result_container["error"]
            err_type = result_container.get("error_type")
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

    def scrape_stories(self, target: str, page=None) -> List[StoryItem]:
        """Scrape active 24-hour stories for target Facebook profile/page."""
        if page is None:
            from scrapling.engines._browsers._controllers import DynamicSession
            kwargs = self.get_fetcher_kwargs()
            res_items: List[StoryItem] = []
            def action(p):
                nonlocal res_items
                p.wait_for_timeout(2000)
                res_items = self.scrape_stories(target, page=p)
            try:
                with DynamicSession(**kwargs) as session:
                    session.fetch(f"https://www.facebook.com/stories/{target}/", page_action=action)
            except Exception as e:
                self.logger.warning(f"Session error scraping Facebook stories for {target}: {e}")
            return res_items

        self.logger.info(f"Scraping active stories for Facebook target: {target}...")
        stories_url = f"https://www.facebook.com/stories/{target}/"
        stories_list: List[StoryItem] = []
        try:
            page.goto(stories_url, wait_until="domcontentloaded", timeout=15000)
            page.wait_for_timeout(2000)
            
            # Check for active story elements in DOM
            js_extract = """
            () => {
                const results = [];
                const storyCards = document.querySelectorAll('div[data-pagelet*="Story"], div[role="main"] img, div[role="main"] video');
                storyCards.forEach((el, idx) => {
                    const isVideo = el.tagName.toLowerCase() === 'video';
                    const src = el.getAttribute('src') || el.querySelector('video, img')?.getAttribute('src');
                    if (src && !src.startsWith('data:') && !results.some(r => r.src === src)) {
                        results.push({
                            id: `fb_story_${idx}_${Date.now()}`,
                            type: isVideo ? 'video' : 'photo',
                            src: src
                        });
                    }
                });
                return results;
            }
            """
            items = page.evaluate(js_extract) or []
            self.logger.info(f"Found {len(items)} active story items for {target}")
            for it in items:
                m_url = it["src"]
                ext = "mp4" if it["type"] == "video" else "jpg"
                s_id = it["id"]
                stories_list.append(StoryItem(
                    story_id=s_id,
                    media_type=it["type"],
                    media_url=m_url,
                    local_path=f"stories/media/{s_id}.{ext}",
                    posted_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
                ))
        except Exception as e:
            self.logger.warning(f"Error scraping Facebook stories for {target}: {e}")
            
        return stories_list

    def scrape_followers(self, target: str, page=None, max_followers: int = 50) -> List[UserNetworkItem]:
        """Scrape followers for Facebook target page/profile up to max_followers."""
        if page is None:
            from scrapling.engines._browsers._controllers import DynamicSession
            kwargs = self.get_fetcher_kwargs()
            res_items: List[UserNetworkItem] = []
            def action(p):
                nonlocal res_items
                p.wait_for_timeout(2000)
                res_items = self.scrape_followers(target, page=p, max_followers=max_followers)
            try:
                target_clean = target.strip().rstrip("/")
                f_url = f"https://www.facebook.com/{target_clean}/followers" if not target_clean.startswith("profile.php") else f"https://www.facebook.com/{target_clean}&sk=followers"
                with DynamicSession(**kwargs) as session:
                    session.fetch(f_url, page_action=action)
            except Exception as e:
                self.logger.warning(f"Session error scraping Facebook followers for {target}: {e}")
            return res_items

        self.logger.info(f"Scraping up to {max_followers} followers for Facebook target: {target}...")
        target_clean = target.strip().rstrip("/")
        followers_url = f"https://www.facebook.com/{target_clean}/followers" if not target_clean.startswith("profile.php") else f"https://www.facebook.com/{target_clean}&sk=followers"
        followers_list: List[UserNetworkItem] = []
        try:
            page.goto(followers_url, wait_until="domcontentloaded", timeout=15000)
            page.wait_for_timeout(2500)
            
            js_extract = """
            (args) => {
                const maxLimit = args.maxLimit;
                const targetName = (args.target || "").toLowerCase();
                const results = [];
                const reservedHandles = new Set([
                    'profile.php', 'friends', 'followers', 'following', 'about', 'photos',
                    'videos', 'groups', 'pages', 'watch', 'reel', 'reels', 'events',
                    'marketplace', 'gaming', 'stories', 'settings', 'messages', 'help',
                    'notifications', 'bookmarks', 'login', 'recover', 'checkpoint', 'policies',
                    'allactivity', 'privacy', 'ad_preferences', 'home.php'
                ]);

                const candidateLinks = document.querySelectorAll('div[data-pagelet*="ProfileAppSection"] a[role="link"], div[role="main"] a[role="link"]');
                candidateLinks.forEach(linkEl => {
                    if (results.length >= maxLimit) return;
                    const href = linkEl.getAttribute('href') || "";
                    if (!href) return;

                    let username = "";
                    let userId = "";

                    // Case 1: profile.php?id=12345678
                    const idMatch = href.match(/profile\\.php\\?id=(\\d+)/i) || href.match(/[?&]id=(\\d+)/i);
                    if (idMatch && idMatch[1]) {
                        userId = idMatch[1];
                        username = idMatch[1];
                    } else {
                        // Case 2: vanity handle
                        try {
                            let clean = href.replace(/^https?:\\/\\/(www\\.|m\\.)?facebook\\.com\\/?/i, '');
                            clean = clean.split('?')[0].split('#')[0].replace(/^\\/+|\\/+$/g, '');
                            const firstPart = clean.split('/')[0];
                            if (firstPart && !reservedHandles.has(firstPart.toLowerCase()) && firstPart.toLowerCase() !== targetName) {
                                username = firstPart;
                                userId = firstPart;
                            }
                        } catch (e) {}
                    }

                    if (!username) return;

                    // Extract full name
                    let name = linkEl.textContent?.trim() || "";
                    const card = linkEl.closest('div[role="listitem"]') || linkEl.closest('div.x1rg5ohu') || linkEl.parentElement;
                    if ((!name || name.length < 2 || name.includes("Facebook")) && card) {
                        const headingOrSpan = card.querySelector('span[dir="auto"], strong, h3, h4');
                        if (headingOrSpan) {
                            name = headingOrSpan.textContent?.trim() || "";
                        }
                    }

                    if (name && /^(Follow|Following|Add Friend|Remove|Message|Mutual friends|\\d+\\s+mutual|Friends)$/i.test(name)) {
                        name = username;
                    }

                    // Extract avatar
                    let pfp = "";
                    const imgEl = linkEl.querySelector('img') || card?.querySelector('img');
                    if (imgEl) {
                        pfp = imgEl.getAttribute('src') || "";
                    }

                    if (!results.some(r => r.username.toLowerCase() === username.toLowerCase())) {
                        results.push({
                            username: username,
                            userId: userId || username,
                            fullName: name || username,
                            pfp: pfp
                        });
                    }
                });
                return results;
            }
            """
            
            raw_items_dict = {}
            scroll_rounds = max(2, min(12, (max_followers + 7) // 8))
            for r in range(scroll_rounds):
                batch = page.evaluate(js_extract, {"maxLimit": max_followers, "target": target_clean}) or []
                for item in batch:
                    u_key = item.get("username", "").strip().lower()
                    if u_key and u_key not in raw_items_dict:
                        raw_items_dict[u_key] = item
                if len(raw_items_dict) >= max_followers:
                    break
                page.evaluate("window.scrollBy(0, 1500)")
                page.wait_for_timeout(1200)

            self.logger.info(f"Found {len(raw_items_dict)} follower profiles for {target}")
            for u in list(raw_items_dict.values())[:max_followers]:
                followers_list.append(UserNetworkItem(
                    user_id=str(u.get("userId") or u.get("username")),
                    username=str(u.get("username")),
                    full_name=u.get("fullName") or u.get("username"),
                    profile_pic_url=u.get("pfp"),
                    relationship_type="follower",
                    scraped_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
                ))
        except Exception as e:
            self.logger.warning(f"Error scraping Facebook followers for {target}: {e}")
            
        return followers_list

    def scrape_following(self, target: str, page=None, max_following: int = 50) -> List[UserNetworkItem]:
        """Scrape following/friends for Facebook target up to max_following."""
        if page is None:
            from scrapling.engines._browsers._controllers import DynamicSession
            kwargs = self.get_fetcher_kwargs()
            res_items: List[UserNetworkItem] = []
            def action(p):
                nonlocal res_items
                p.wait_for_timeout(2000)
                res_items = self.scrape_following(target, page=p, max_following=max_following)
            try:
                target_clean = target.strip().rstrip("/")
                f_url = f"https://www.facebook.com/{target_clean}/following" if not target_clean.startswith("profile.php") else f"https://www.facebook.com/{target_clean}&sk=following"
                with DynamicSession(**kwargs) as session:
                    session.fetch(f_url, page_action=action)
            except Exception as e:
                self.logger.warning(f"Session error scraping Facebook following for {target}: {e}")
            return res_items

        self.logger.info(f"Scraping up to {max_following} following/friends for Facebook target: {target}...")
        target_clean = target.strip().rstrip("/")
        following_url = f"https://www.facebook.com/{target_clean}/following" if not target_clean.startswith("profile.php") else f"https://www.facebook.com/{target_clean}&sk=following"
        following_list: List[UserNetworkItem] = []
        try:
            page.goto(following_url, wait_until="domcontentloaded", timeout=15000)
            page.wait_for_timeout(2500)
            
            js_extract = """
            (args) => {
                const maxLimit = args.maxLimit;
                const targetName = (args.target || "").toLowerCase();
                const results = [];
                const reservedHandles = new Set([
                    'profile.php', 'friends', 'followers', 'following', 'about', 'photos',
                    'videos', 'groups', 'pages', 'watch', 'reel', 'reels', 'events',
                    'marketplace', 'gaming', 'stories', 'settings', 'messages', 'help',
                    'notifications', 'bookmarks', 'login', 'recover', 'checkpoint', 'policies',
                    'allactivity', 'privacy', 'ad_preferences', 'home.php'
                ]);

                const candidateLinks = document.querySelectorAll('div[data-pagelet*="ProfileAppSection"] a[role="link"], div[role="main"] a[role="link"]');
                candidateLinks.forEach(linkEl => {
                    if (results.length >= maxLimit) return;
                    const href = linkEl.getAttribute('href') || "";
                    if (!href) return;

                    let username = "";
                    let userId = "";

                    // Case 1: profile.php?id=12345678
                    const idMatch = href.match(/profile\\.php\\?id=(\\d+)/i) || href.match(/[?&]id=(\\d+)/i);
                    if (idMatch && idMatch[1]) {
                        userId = idMatch[1];
                        username = idMatch[1];
                    } else {
                        // Case 2: vanity handle
                        try {
                            let clean = href.replace(/^https?:\\/\\/(www\\.|m\\.)?facebook\\.com\\/?/i, '');
                            clean = clean.split('?')[0].split('#')[0].replace(/^\\/+|\\/+$/g, '');
                            const firstPart = clean.split('/')[0];
                            if (firstPart && !reservedHandles.has(firstPart.toLowerCase()) && firstPart.toLowerCase() !== targetName) {
                                username = firstPart;
                                userId = firstPart;
                            }
                        } catch (e) {}
                    }

                    if (!username) return;

                    // Extract full name
                    let name = linkEl.textContent?.trim() || "";
                    const card = linkEl.closest('div[role="listitem"]') || linkEl.closest('div.x1rg5ohu') || linkEl.parentElement;
                    if ((!name || name.length < 2 || name.includes("Facebook")) && card) {
                        const headingOrSpan = card.querySelector('span[dir="auto"], strong, h3, h4');
                        if (headingOrSpan) {
                            name = headingOrSpan.textContent?.trim() || "";
                        }
                    }

                    if (name && /^(Follow|Following|Add Friend|Remove|Message|Mutual friends|\\d+\\s+mutual|Friends)$/i.test(name)) {
                        name = username;
                    }

                    // Extract avatar
                    let pfp = "";
                    const imgEl = linkEl.querySelector('img') || card?.querySelector('img');
                    if (imgEl) {
                        pfp = imgEl.getAttribute('src') || "";
                    }

                    if (!results.some(r => r.username.toLowerCase() === username.toLowerCase())) {
                        results.push({
                            username: username,
                            userId: userId || username,
                            fullName: name || username,
                            pfp: pfp
                        });
                    }
                });
                return results;
            }
            """
            
            raw_items_dict = {}
            scroll_rounds = max(2, min(12, (max_following + 7) // 8))
            for r in range(scroll_rounds):
                batch = page.evaluate(js_extract, {"maxLimit": max_following, "target": target_clean}) or []
                for item in batch:
                    u_key = item.get("username", "").strip().lower()
                    if u_key and u_key not in raw_items_dict:
                        raw_items_dict[u_key] = item
                if len(raw_items_dict) >= max_following:
                    break
                page.evaluate("window.scrollBy(0, 1500)")
                page.wait_for_timeout(1200)

            self.logger.info(f"Found {len(raw_items_dict)} following profiles for {target}")
            for u in list(raw_items_dict.values())[:max_following]:
                following_list.append(UserNetworkItem(
                    user_id=str(u.get("userId") or u.get("username")),
                    username=str(u.get("username")),
                    full_name=u.get("fullName") or u.get("username"),
                    profile_pic_url=u.get("pfp"),
                    relationship_type="following",
                    scraped_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
                ))
        except Exception as e:
            self.logger.warning(f"Error scraping Facebook following for {target}: {e}")
            
        return following_list

