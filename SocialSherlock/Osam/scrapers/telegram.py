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
    """Parse count string like '23.4K', '1.5M', '760', '250,000 members' into an integer."""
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
    """

    def __init__(
        self,
        cookies_file: str = None,
        max_posts: int = 12,
        max_comments: int = 10,
        download_media: bool = True,
        output_dir: str = "./output"
    ):
        super().__init__("telegram", cookies_file, max_posts, max_comments, download_media, output_dir)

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
                page.goto(preview_url, wait_until="domcontentloaded", timeout=25000)
                page.wait_for_timeout(random.randint(1500, 2500))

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

                # Scroll to paginate messages if max_posts > 20
                target_count = min(self.max_posts, 1000)
                scroll_attempts = 0
                max_scrolls = max(2, (target_count // 15) + 3)

                while scroll_attempts < max_scrolls:
                    msg_count = safe_evaluate(page, "() => document.querySelectorAll('.tgme_widget_message').length")
                    if msg_count >= target_count:
                        break

                    # Check for "Load older messages" anchor or scroll up
                    has_more = safe_evaluate(page, """
                        () => {
                            const moreBtn = document.querySelector('.tme_messages_more');
                            if (moreBtn && moreBtn.offsetParent !== null) {
                                moreBtn.click();
                                return true;
                            }
                            window.scrollBy(0, -1500);
                            return false;
                        }
                    """)
                    page.wait_for_timeout(random.randint(1500, 2500))
                    scroll_attempts += 1

                # Extract list of discovered post IDs (message numeric IDs)
                extracted_ids = safe_evaluate(page, """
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
                """)

                # Return recent posts up to max_posts (ordered newest-first)
                if extracted_ids:
                    result_container["post_ids"] = list(reversed(extracted_ids))[:self.max_posts]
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
        if not raw_data or raw_data.get("error"):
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
            comments=[]
        )

        return post_obj
