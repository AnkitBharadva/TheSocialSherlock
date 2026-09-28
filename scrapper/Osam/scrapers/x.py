import re
import os
import random
import logging
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional

from models.profile import UserProfile, Identity, BioStats
from models.post import Post, Engagement, MediaItem, Liker, PollData, PollOption, DocumentItem, CommunityNote, LocationData
from models.network import UserNetworkItem, TwitterList
from models.comment import Comment, Reply
from scrapers.base import BaseScraper, ProfileNotFoundError, PrivateProfileError, DetectionError
from scrapling.engines.toolbelt.custom import Response
from utils.media import get_file_extension


def check_x_block(response: Response) -> bool:
    """Check if the response indicates an X/Twitter rate limit, login wall, or block."""
    if response.status in (401, 403, 429):
        return True
    if "/login" in response.url or "/account/access" in response.url:
        return True
    if response.text and ("Rate limit exceeded" in response.text or "Could not authenticate you" in response.text):
        return True
    return False


def parse_twitter_date(dt_str: Optional[str]) -> str:
    """Format Twitter UTC date string (e.g. 'Wed Oct 10 20:19:24 +0000 2018') to ISO 8601 string."""
    if not dt_str:
        return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    try:
        dt = datetime.strptime(dt_str, "%a %b %d %H:%M:%S %z %Y")
        return dt.isoformat().replace("+00:00", "Z")
    except Exception:
        try:
            dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
            return dt.isoformat().replace("+00:00", "Z")
        except Exception:
            return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def clean_source_string(source_html: Optional[str]) -> Optional[str]:
    """Clean Twitter client source HTML tag into plain text (e.g. 'Twitter for iPhone')."""
    if not source_html:
        return None
    cleaned = re.sub(r'<[^>]+>', '', source_html).strip()
    return cleaned if cleaned else source_html


def get_high_res_avatar(avatar_url: Optional[str]) -> Optional[str]:
    """Convert Twitter avatar URL to high resolution variant."""
    if not avatar_url:
        return None
    # Replace '_normal.' with '_400x400.' or '_bigger.'
    return re.sub(r'_normal(\.[a-zA-Z0-9]+)$', r'_400x400\1', avatar_url)


class XScraper(BaseScraper):
    """Production-ready X (Twitter) Scraper extracting full account, post, media, hashtag, and relational data."""

    def __init__(
        self,
        cookies_file: str = "x.com_cookies.txt",
        max_posts: int = 12,
        max_comments: int = 10,
        download_media: bool = True,
        output_dir: str = "./output"
    ):
        # Default to x.com_cookies.txt if no cookie file explicitly provided
        if cookies_file is None and os.path.exists("x.com_cookies.txt"):
            cookies_file = "x.com_cookies.txt"
            
        super().__init__("x", cookies_file, max_posts, max_comments, download_media, output_dir)
        self._discovered_posts_cache: Dict[str, Post] = {}

    def _parse_user_object(self, user_result: dict, fallback_username: str = "") -> Identity:
        """Parse raw X GraphQL user result into an Identity model object."""
        legacy = user_result.get("legacy", {})
        core = user_result.get("core", {})
        avatar_dict = user_result.get("avatar", {})
        banner_dict = user_result.get("banner", {})
        bio_dict = user_result.get("profile_bio", {})
        website_dict = user_result.get("website", {})
        loc_dict = user_result.get("location", {})
        pinned_dict = user_result.get("pinned_items", {})

        rest_id = user_result.get("rest_id") or user_result.get("id") or "0"
        username = core.get("screen_name") or legacy.get("screen_name") or fallback_username
        full_name = core.get("name") or legacy.get("name") or username
        bio = bio_dict.get("description") or legacy.get("description")
        
        raw_avatar = avatar_dict.get("image_url") or legacy.get("profile_image_url_https")
        avatar_url = get_high_res_avatar(raw_avatar)
        banner_url = banner_dict.get("image_url") or legacy.get("profile_banner_url")
        
        # High res banner extension if present
        avatar_ext = get_file_extension(avatar_url) if avatar_url else "jpg"
        banner_ext = get_file_extension(banner_url) if banner_url else "jpg"

        is_verified = (
            user_result.get("verification", {}).get("verified", False)
            or legacy.get("verified", False)
            or user_result.get("is_blue_verified", False)
        )
        
        # Determine verified type (Blue, Gold/Business, Grey/Government, None)
        verified_type = None
        if is_verified:
            verified_type = (
                user_result.get("verification_info", {}).get("reason", {}).get("description", {}).get("text")
                or user_result.get("verified_type")
                or legacy.get("verified_type")
            )
            if not verified_type:
                if user_result.get("is_blue_verified"):
                    verified_type = "Blue"
                elif user_result.get("business_account"):
                    verified_type = "Gold/Business"
                else:
                    verified_type = "Verified"

        account_type = "personal"
        if user_result.get("business_account") or legacy.get("business_account"):
            account_type = "business"
        elif user_result.get("professional"):
            account_type = "creator"

        external_url = website_dict.get("url") or legacy.get("url")
        if not external_url and legacy.get("entities", {}).get("url", {}).get("urls"):
            external_url = legacy["entities"]["url"]["urls"][0].get("expanded_url")

        location = (loc_dict.get("location") if isinstance(loc_dict, dict) else str(loc_dict)) or legacy.get("location")
        pinned_tweets = pinned_dict.get("tweet_ids_str", []) if isinstance(pinned_dict, dict) else legacy.get("pinned_tweet_ids_str", [])
        pinned_tweet_id = pinned_tweets[0] if pinned_tweets else None
        created_at = parse_twitter_date(core.get("created_at") or legacy.get("created_at"))

        return Identity(
            username=username,
            full_name=full_name,
            user_id=str(rest_id),
            profile_pic_url=avatar_url,
            profile_pic_local=f"profile_photo.{avatar_ext}",
            profile_banner_url=banner_url,
            profile_banner_local=f"profile_banner.{banner_ext}" if banner_url else None,
            is_verified=is_verified,
            verified_type=verified_type,
            account_type=account_type,
            external_url=external_url,
            location=location,
            pinned_tweet_id=pinned_tweet_id,
            created_at=created_at
        )

    def _parse_bio_stats(self, user_result: dict) -> BioStats:
        """Parse raw X GraphQL user result into a BioStats model object."""
        legacy = user_result.get("legacy", {})
        bio_dict = user_result.get("profile_bio", {})
        rel_dict = user_result.get("relationship_counts", {})
        tweet_dict = user_result.get("tweet_counts", {})
        privacy_dict = user_result.get("privacy", {})
        
        bio = bio_dict.get("description") or legacy.get("description")
        follower_count = rel_dict.get("followers") or legacy.get("followers_count", 0)
        following_count = rel_dict.get("following") or legacy.get("friends_count", 0)
        statuses_count = tweet_dict.get("tweets") or legacy.get("statuses_count", 0)
        media_count = tweet_dict.get("media_tweets") or legacy.get("media_count", 0)
        listed_count = legacy.get("listed_count", 0)
        is_private = (
            privacy_dict.get("protected", False)
            if isinstance(privacy_dict, dict)
            else legacy.get("protected", False)
        )
        
        category = None
        prof = user_result.get("professional")
        if isinstance(prof, dict):
            cats = prof.get("category", [])
            if isinstance(cats, list) and len(cats) > 0 and isinstance(cats[0], dict):
                category = cats[0].get("name")

        return BioStats(
            bio=bio,
            follower_count=follower_count,
            following_count=following_count,
            post_count=statuses_count,
            media_count=media_count,
            listed_count=listed_count,
            is_private=is_private,
            is_business=bool(user_result.get("business_account")),
            category=category,
            scraped_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        )

    def _parse_tweet_object(self, tweet_node: dict, author_name: str = "") -> Optional[Post]:
        """Parse a single X Tweet GraphQL node into a Post model object."""
        if not tweet_node:
            return None
            
        # Handle tweet results wrapper formats (e.g. tweetWithVisibilityResults or direct tweet_results)
        result = tweet_node.get("tweet") or tweet_node.get("result") or tweet_node
        if result.get("__typename") == "TweetWithVisibilityResults":
            result = result.get("tweet", {})
            
        legacy = result.get("legacy", {})
        if not legacy and "full_text" not in result:
            return None

        tweet_id = result.get("rest_id") or legacy.get("id_str")
        if not tweet_id:
            return None

        # Author user handle
        user_result = result.get("core", {}).get("user_results", {}).get("result", {})
        user_legacy = user_result.get("legacy", {})
        user_core = user_result.get("core", {})
        screen_name = user_legacy.get("screen_name") or user_core.get("screen_name") or author_name or "i"
        author_full_name = user_legacy.get("name") or user_core.get("name") or screen_name
        
        post_url = f"https://x.com/{screen_name}/status/{tweet_id}"
        full_text = legacy.get("full_text") or result.get("full_text") or ""
        created_at = parse_twitter_date(legacy.get("created_at"))
        lang = legacy.get("lang")
        source = clean_source_string(legacy.get("source"))
        
        is_quote_status = legacy.get("is_quote_status", False)
        in_reply_to_tweet_id = legacy.get("in_reply_to_status_id_str")
        in_reply_to_user_id = legacy.get("in_reply_to_user_id_str")
        is_reply = bool(in_reply_to_tweet_id or in_reply_to_user_id)
        conversation_id = legacy.get("conversation_id_str")
        possibly_sensitive = legacy.get("possibly_sensitive", False)

        # Engagement Metrics
        favorite_count = legacy.get("favorite_count", 0)
        retweet_count = legacy.get("retweet_count", 0)
        reply_count = legacy.get("reply_count", 0)
        quote_count = legacy.get("quote_count", 0)
        bookmark_count = legacy.get("bookmark_count", 0)
        
        views_dict = result.get("views", {})
        view_count = None
        if views_dict and "count" in views_dict:
            try:
                view_count = int(views_dict["count"])
            except (ValueError, TypeError):
                view_count = None

        engagement = Engagement(
            like_count=favorite_count,
            comment_count=reply_count,
            share_count=retweet_count,
            retweet_count=retweet_count,
            quote_count=quote_count,
            bookmark_count=bookmark_count,
            view_count=view_count
        )

        # Media & Entities Object Parsing
        entities = legacy.get("entities", {})
        extended_entities = legacy.get("extended_entities", {}) or entities

        # 1. Hashtags
        hashtags = []
        for h in entities.get("hashtags", []):
            tag_text = h.get("text")
            if tag_text:
                hashtags.append(f"#{tag_text}")

        # 2. User Mentions
        mentions_str = []
        user_mentions = []
        for m in entities.get("user_mentions", []):
            sname = m.get("screen_name")
            uid = m.get("id_str") or str(m.get("id", "0"))
            if sname:
                mentions_str.append(f"@{sname}")
                user_mentions.append({"username": sname, "user_id": uid})

        # 3. Links / URLs
        urls = []
        for u in entities.get("urls", []):
            urls.append({
                "url": u.get("url"),
                "expanded_url": u.get("expanded_url"),
                "display_url": u.get("display_url")
            })

        # 4. Media Metadata
        media_items: List[MediaItem] = []
        raw_media_list = extended_entities.get("media", [])
        
        post_type = "text"
        if is_quote_status:
            post_type = "quote"
        elif is_reply:
            post_type = "reply"

        for idx, m in enumerate(raw_media_list, 1):
            m_type = m.get("type", "photo")  # photo / video / animated_gif
            m_url = m.get("media_url_https") or m.get("media_url")
            if not m_url:
                continue

            sizes = m.get("sizes", {}).get("large", {})
            width = sizes.get("w")
            height = sizes.get("h")
            alt_text = m.get("ext_alt_text")

            video_info_dict = None
            media_view_count = None
            duration_sec = None

            if m_type in ("video", "animated_gif"):
                post_type = "video"
                raw_vinfo = m.get("video_info", {})
                duration_ms = raw_vinfo.get("duration_millis")
                if duration_ms:
                    duration_sec = duration_ms / 1000.0

                aspect_ratio = raw_vinfo.get("aspect_ratio")
                variants = raw_vinfo.get("variants", [])

                # Find highest bitrate .mp4 and streaming .m3u8 URLs
                mp4_urls = []
                m3u8_url = None
                best_bitrate = -1
                best_mp4 = None

                for v in variants:
                    v_url = v.get("url")
                    v_type = v.get("content_type", "")
                    bitrate = v.get("bitrate", 0)

                    if "application/x-mpegURL" in v_type or ".m3u8" in v_url:
                        m3u8_url = v_url
                    elif "video/mp4" in v_type or ".mp4" in v_url:
                        mp4_urls.append(v_url)
                        if bitrate > best_bitrate:
                            best_bitrate = bitrate
                            best_mp4 = v_url

                if best_mp4:
                    m_url = best_mp4  # Use direct MP4 link for downloading video

                video_info_dict = {
                    "duration_ms": duration_ms,
                    "aspect_ratio": aspect_ratio,
                    "mp4_urls": mp4_urls,
                    "m3u8_url": m3u8_url,
                    "highest_quality_mp4": best_mp4
                }

                # Media views count
                media_stats = m.get("media_stats") or result.get("video_info")
                if media_stats and "viewCount" in media_stats:
                    media_view_count = media_stats.get("viewCount")

            elif m_type == "photo":
                if post_type == "text":
                    post_type = "photo" if len(raw_media_list) == 1 else "carousel"

            ext = get_file_extension(m_url)
            local_path = f"media/{tweet_id}_{idx}.{ext}"

            media_items.append(
                MediaItem(
                    media_index=idx,
                    media_type=m_type,
                    media_url=m_url,
                    local_path=local_path,
                    width=width,
                    height=height,
                    duration_sec=duration_sec,
                    video_info=video_info_dict,
                    media_view_count=media_view_count,
                    alt_text=alt_text
                )
            )

        # Relational: Repost & Quoted tweet parsing
        is_repost = False
        original_post_url = None

        # 1. Direct Retweet / Repost
        retweeted_status_result = result.get("retweeted_status_result") or legacy.get("retweeted_status_result")
        if retweeted_status_result:
            is_repost = True
            retweet_node = retweeted_status_result.get("result", {})
            retweet_legacy = retweet_node.get("legacy", {})
            orig_id = retweet_node.get("rest_id") or retweet_legacy.get("id_str")
            orig_user_node = retweet_node.get("core", {}).get("user_results", {}).get("result", {})
            orig_uname = self._extract_username(orig_user_node)
            if orig_id and orig_uname != "unknown":
                original_post_url = f"https://x.com/{orig_uname}/status/{orig_id}"
            elif orig_id:
                original_post_url = f"https://x.com/i/status/{orig_id}"

        # 2. Quote Tweet / Quoted Repost
        quote_tweets = []
        quoted_status_result = result.get("quoted_status_result") or legacy.get("quoted_status_result")
        quoted_permalink = legacy.get("quoted_status_permalink", {})

        if is_quote_status or quoted_status_result or quoted_permalink:
            is_repost = True
            if quoted_permalink and quoted_permalink.get("expanded"):
                original_post_url = quoted_permalink.get("expanded")
            elif quoted_status_result:
                q_node = quoted_status_result.get("result", {})
                q_legacy = q_node.get("legacy", {})
                orig_id = q_node.get("rest_id") or q_legacy.get("id_str")
                orig_user_node = q_node.get("core", {}).get("user_results", {}).get("result", {})
                orig_uname = self._extract_username(orig_user_node)
                if orig_id and orig_uname != "unknown":
                    original_post_url = f"https://x.com/{orig_uname}/status/{orig_id}"
                elif orig_id:
                    original_post_url = f"https://x.com/i/status/{orig_id}"

        if quoted_status_result:
            parsed_quote = self._parse_tweet_object(quoted_status_result)
            if parsed_quote:
                q_dict = parsed_quote.to_dict()
                if "x.com/" in parsed_quote.post_url:
                    q_dict["author_username"] = parsed_quote.post_url.split("x.com/")[1].split("/status")[0]
                elif "twitter.com/" in parsed_quote.post_url:
                    q_dict["author_username"] = parsed_quote.post_url.split("twitter.com/")[1].split("/status")[0]
                quote_tweets.append(q_dict)
                # Also include quoted tweet media in main tweet media_items so media downloader captures it
                for qm in parsed_quote.media:
                    if qm not in media_items:
                        media_items.append(qm)

        # Poll parsing
        poll_data = None
        card = result.get("card", {})
        if card and isinstance(card, dict):
            legacy_card = card.get("legacy", {})
            b_values = legacy_card.get("binding_values", [])
            b_dict = {}
            if isinstance(b_values, list):
                for b in b_values:
                    if isinstance(b, dict) and "key" in b:
                        val_obj = b.get("value", {})
                        b_dict[b["key"]] = val_obj.get("string_value") or val_obj.get("boolean_value") or val_obj.get("scribe_key")
            elif isinstance(b_values, dict):
                b_dict = b_values
            
            poll_opts = []
            for i in range(1, 5):
                lbl_key = f"choice{i}_label"
                cnt_key = f"choice{i}_count"
                pct_key = f"choice{i}_percentage"
                if lbl_key in b_dict:
                    votes = int(b_dict.get(cnt_key) or 0)
                    pct = float(b_dict.get(pct_key) or 0.0)
                    poll_opts.append(PollOption(
                        option_id=i,
                        label=str(b_dict[lbl_key]),
                        votes=votes,
                        percentage=pct
                    ))
            if poll_opts:
                total_v = sum(o.votes for o in poll_opts if o.votes) or 0
                end_time = b_dict.get("end_datetime_utc")
                poll_data = PollData(
                    question=full_text or "Poll",
                    total_votes=total_v,
                    options=poll_opts,
                    end_time=end_time,
                    is_closed=bool(b_dict.get("counts_are_final", False))
                )
                if post_type == "text":
                    post_type = "poll"

        # Community notes / Birdwatch
        community_notes = []
        birdwatch = result.get("birdwatch_pivot", {}) or legacy.get("birdwatch", {})
        if birdwatch and isinstance(birdwatch, dict):
            sub_title = birdwatch.get("subtitle", {})
            note_text = sub_title.get("text") if isinstance(sub_title, dict) else str(birdwatch.get("text", ""))
            if note_text:
                community_notes.append(CommunityNote(
                    note_id=str(tweet_id),
                    text=note_text,
                    state="displayed"
                ))

        # Location / Place extraction
        location_data = None
        place_obj = legacy.get("place") or result.get("place")
        geo_obj = legacy.get("geo") or result.get("geo")
        
        lat = None
        lng = None
        if geo_obj and isinstance(geo_obj, dict):
            coords = geo_obj.get("coordinates")
            if isinstance(coords, list) and len(coords) >= 2:
                try:
                    lat = float(coords[0])
                    lng = float(coords[1])
                except (ValueError, TypeError):
                    pass

        if place_obj and isinstance(place_obj, dict):
            p_name = place_obj.get("full_name") or place_obj.get("name")
            p_id = place_obj.get("id")
            p_country = place_obj.get("country")
            p_cc = place_obj.get("country_code")
            bbox = place_obj.get("bounding_box", {}).get("coordinates")
            if not lat and bbox and isinstance(bbox, list) and len(bbox) > 0 and isinstance(bbox[0], list) and len(bbox[0]) > 0:
                try:
                    lng_c = sum(float(pt[0]) for pt in bbox[0]) / len(bbox[0])
                    lat_c = sum(float(pt[1]) for pt in bbox[0]) / len(bbox[0])
                    lat = lat_c
                    lng = lng_c
                except Exception:
                    pass

            location_data = LocationData(
                name=p_name,
                place_id=p_id,
                latitude=lat,
                longitude=lng,
                city=p_name.split(",")[0].strip() if p_name and "," in p_name else p_name,
                country=p_country,
                country_code=p_cc,
                bounding_box=bbox
            )
        elif lat is not None and lng is not None:
            location_data = LocationData(
                latitude=lat,
                longitude=lng
            )

        return Post(
            post_id=str(tweet_id),
            post_url=post_url,
            post_type=post_type,
            author_username=screen_name if screen_name and screen_name != "i" else None,
            author_name=author_full_name if screen_name and screen_name != "i" else None,
            caption=full_text,
            lang=lang,
            source=source,
            is_quote_status=is_quote_status,
            is_repost=is_repost,
            original_post_url=original_post_url,
            is_reply=is_reply,
            in_reply_to_tweet_id=in_reply_to_tweet_id,
            in_reply_to_user_id=in_reply_to_user_id,
            conversation_id=conversation_id,
            possibly_sensitive=possibly_sensitive,
            hashtags=hashtags,
            mentions=mentions_str,
            user_mentions=user_mentions,
            urls=urls,
            posted_at=created_at,
            engagement=engagement,
            media=media_items,
            location=location_data,
            poll=poll_data,
            community_notes=community_notes,
            comments=[],
            likers=[],
            reposters=[],
            quote_tweets=quote_tweets
        )

    def scrape_profile(self, username: str) -> Dict[str, Any]:
        """Scrape X (Twitter) profile data, tweets, replies, media, and engagement details."""
        self.stats["attempted"] += 1
        clean_user = username.lstrip("@").strip()
        profile_url = f"https://x.com/{clean_user}"
        
        self.logger.info(f"Starting X profile scrape for: @{clean_user}")

        captured_data = {
            "user": None,
            "timeline_tweets": [],
            "replies": {},
            "likers": {},
            "reposters": {},
            "error": None
        }

        def page_setup_callback(page):
            # Listen to network responses to capture hidden GraphQL API payloads
            def on_response(response):
                try:
                    url = response.url
                    if "graphql" not in url:
                        return

                    # 1. User profile data endpoint
                    if "UserByScreenName" in url:
                        json_body = response.json()
                        captured_data["user"] = json_body.get("data", {}).get("user", {}).get("result", {})

                    # 2. Timeline tweets endpoint
                    elif any(kw in url for kw in ("UserTweets", "UserOriginalsTimeline", "UserTweetsAndReplies", "ProfileTimeline", "UserMedia", "UserReplies", "Timeline")) and "UserByScreenName" not in url:
                        json_body = response.json()
                        user_obj = json_body.get("data", {}).get("user", {}).get("result", {})
                        if not captured_data["user"] and user_obj:
                            captured_data["user"] = user_obj

                        def extract_tweet_results(node):
                            res = []
                            if isinstance(node, dict):
                                if "tweet_results" in node and isinstance(node["tweet_results"], dict) and node["tweet_results"].get("result"):
                                    res.append(node["tweet_results"])
                                for k, v in node.items():
                                    if k != "tweet_results":
                                        res.extend(extract_tweet_results(v))
                            elif isinstance(node, list):
                                for item in node:
                                    res.extend(extract_tweet_results(item))
                            return res

                        found_tweets = extract_tweet_results(json_body)
                        for tw in found_tweets:
                            captured_data["timeline_tweets"].append(tw)

                    # 3. Tweet detail (replies/thread) endpoint
                    elif "TweetDetail" in url:
                        json_body = response.json()
                        captured_data["tweet_details_raw"] = json_body

                except Exception as ex:
                    self.logger.debug(f"Error parsing background response: {ex}")

            page.on("response", on_response)

        def page_action_callback(page):
            # Wait for initial page load
            page.wait_for_timeout(3500)
            
            last_count = 0
            stuck_count = 0
            
            # Continuously scroll until max_posts is reached or timeline stops producing new tweets
            while len(captured_data["timeline_tweets"]) < self.max_posts and stuck_count < 10:
                current_count = len(captured_data["timeline_tweets"])
                if current_count == last_count:
                    stuck_count += 1
                else:
                    stuck_count = 0
                    last_count = current_count

                page.evaluate("window.scrollBy(0, 2500)")
                page.wait_for_timeout(2500)

        # Fetch profile page
        try:
            response = self.fetch_with_retry(
                profile_url,
                is_block_func=check_x_block,
                page_setup=page_setup_callback,
                page_action=page_action_callback
            )
        except Exception as ex:
            if captured_data["user"]:
                self.logger.warning(f"Profile fetch encountered notice ({ex}), but user profile was captured.")
            else:
                raise ex

        if not captured_data["user"]:
            raise ProfileNotFoundError(f"User @{clean_user} not found on X or profile is unavailable.")

        # Check private profile
        user_identity = self._parse_user_object(captured_data["user"], clean_user)
        bio_stats = self._parse_bio_stats(captured_data["user"])

        if bio_stats.is_private:
            self.logger.warning(f"Profile @{clean_user} is protected/private.")

        # Process parsed posts up to max_posts
        seen_ids = set()
        posts_list: List[Post] = []

        for tweet_node in captured_data["timeline_tweets"]:
            if len(posts_list) >= self.max_posts:
                break
            post_obj = self._parse_tweet_object(tweet_node, clean_user)
            if post_obj and post_obj.post_id not in seen_ids:
                seen_ids.add(post_obj.post_id)
                posts_list.append(post_obj)

        # If max_posts is not reached, fetch from with_replies tab (where X stores user's replies, retweets & subthreads)
        if len(posts_list) < self.max_posts:
            self.logger.info(f"Fetching additional posts from @{clean_user}/with_replies...")
            replies_url = f"https://x.com/{clean_user}/with_replies"
            try:
                self.fetch_with_retry(
                    replies_url,
                    is_block_func=check_x_block,
                    page_setup=page_setup_callback,
                    page_action=page_action_callback
                )
                for tweet_node in captured_data["timeline_tweets"]:
                    if len(posts_list) >= self.max_posts:
                        break
                    post_obj = self._parse_tweet_object(tweet_node, clean_user)
                    if post_obj and post_obj.post_id not in seen_ids:
                        seen_ids.add(post_obj.post_id)
                        posts_list.append(post_obj)
            except Exception as ex:
                self.logger.debug(f"Could not fetch with_replies tab for @{clean_user}: {ex}")

        # Scrape top comments and their replies if max_comments > 0
        if self.max_comments > 0:
            for post_obj in posts_list:
                if post_obj.engagement.comment_count and post_obj.engagement.comment_count > 0:
                    comments = self._scrape_tweet_comments(post_obj)
                    post_obj.comments = comments

        profile_obj = UserProfile(
            identity=user_identity,
            bio_stats=bio_stats,
            posts=posts_list
        )

        self.stats["succeeded"] += 1
        self.stats["posts_scraped"] += len(posts_list)

        self.logger.info(f"Successfully scraped @{clean_user}: {len(posts_list)} posts extracted.")

        return {
            "profile": profile_obj,
            "posts": posts_list
        }

    def _extract_username(self, user_result_node: dict) -> str:
        """Helper to extract screen_name handle from user_results GraphQL node."""
        if not isinstance(user_result_node, dict):
            return "unknown"

        node = user_result_node.get("user") or user_result_node.get("result") or user_result_node
        if isinstance(node, dict):
            if "legacy" in node and isinstance(node["legacy"], dict) and node["legacy"].get("screen_name"):
                return node["legacy"]["screen_name"]
            if "core" in node and isinstance(node["core"], dict) and node["core"].get("screen_name"):
                return node["core"]["screen_name"]
            if node.get("screen_name"):
                return node["screen_name"]

        # Recursive fallback search for screen_name key
        def _find_screen_name(d):
            if isinstance(d, dict):
                if "screen_name" in d and d["screen_name"]:
                    return d["screen_name"]
                for v in d.values():
                    found = _find_screen_name(v)
                    if found:
                        return found
            return None

        found = _find_screen_name(user_result_node)
        return found or "unknown"

    def _scrape_tweet_comments(self, post: Post) -> List[Comment]:
        """Fetch a single Tweet's status page to extract top comments and nested replies."""
        self.logger.info(f"Scraping top comments & replies for tweet ID: {post.post_id}...")
        tweet_detail_raw = {}

        def comment_setup(page):
            def on_response(response):
                try:
                    if "graphql" in response.url and "TweetDetail" in response.url:
                        tweet_detail_raw["data"] = response.json()
                except Exception as ex:
                    self.logger.debug(f"Error reading TweetDetail response: {ex}")

            page.on("response", on_response)

        def comment_action(page):
            page.wait_for_timeout(3500)
            page.evaluate("window.scrollBy(0, 600)")
            page.wait_for_timeout(2000)

        try:
            self.fetch_with_retry(
                post.post_url,
                is_block_func=check_x_block,
                page_setup=comment_setup,
                page_action=comment_action
            )
            if tweet_detail_raw.get("data"):
                comments = self._parse_tweet_detail_comments(tweet_detail_raw["data"], post.post_id, self.max_comments)
                
                # Fetch sub-replies for top comments with reply_count > 0 and no replies yet
                for c_obj in comments:
                    if c_obj.reply_count > 0 and len(c_obj.replies) == 0:
                        c_replies = self._fetch_comment_sub_replies(c_obj)
                        c_obj.replies = c_replies
                        
                return comments
        except Exception as e:
            self.logger.warning(f"Could not scrape comments for tweet {post.post_id}: {e}")
        return []

    def _fetch_comment_sub_replies(self, comment: Comment) -> List[Reply]:
        """Fetch sub-replies for a specific comment by navigating to its status URL."""
        self.logger.info(f"Fetching sub-replies for comment @{comment.username} ({comment.comment_id})...")
        sub_url = f"https://x.com/i/status/{comment.comment_id}"
        detail_raw = {}

        def sub_setup(page):
            def on_response(response):
                try:
                    if "graphql" in response.url and "TweetDetail" in response.url:
                        detail_raw["data"] = response.json()
                except Exception as ex:
                    self.logger.debug(f"Error reading sub-reply response: {ex}")

            page.on("response", on_response)

        def sub_action(page):
            page.wait_for_timeout(3500)

        try:
            self.fetch_with_retry(
                sub_url,
                is_block_func=check_x_block,
                page_setup=sub_setup,
                page_action=sub_action
            )
            if detail_raw.get("data"):
                return self._parse_sub_replies_from_detail(detail_raw["data"], comment.comment_id)
        except Exception as e:
            self.logger.warning(f"Failed fetching sub-replies for comment {comment.comment_id}: {e}")
        return []

    def _parse_sub_replies_from_detail(self, json_data: dict, parent_comment_id: str) -> List[Reply]:
        """Extract direct replies to a comment from a TweetDetail payload."""
        def extract_tweet_results(node):
            res = []
            if isinstance(node, dict):
                if "tweet_results" in node and isinstance(node["tweet_results"], dict) and node["tweet_results"].get("result"):
                    res.append(node["tweet_results"].get("result"))
                for k, v in node.items():
                    if k != "tweet_results":
                        res.extend(extract_tweet_results(v))
            elif isinstance(node, list):
                for item in node:
                    res.extend(extract_tweet_results(item))
            return res

        replies: List[Reply] = []
        seen_ids = set()
        nodes = extract_tweet_results(json_data)

        for n in nodes:
            legacy = n.get("legacy", {})
            tid = legacy.get("id_str")
            if not tid or tid == parent_comment_id or tid in seen_ids:
                continue

            reply_to = legacy.get("in_reply_to_status_id_str")
            if reply_to == parent_comment_id:
                seen_ids.add(tid)
                user_res = n.get("core", {}).get("user_results", {}).get("result", {})
                uname = self._extract_username(user_res)
                uid = str(user_res.get("rest_id", "0"))
                text = legacy.get("full_text") or ""
                posted_at = parse_twitter_date(legacy.get("created_at"))
                like_count = legacy.get("favorite_count", 0)

                ext_entities = legacy.get("extended_entities", {}) or legacy.get("entities", {})
                media_list = ext_entities.get("media", [])
                c_media_url = None
                c_media_local_path = None
                if media_list:
                    m_item = media_list[0]
                    c_media_url = m_item.get("media_url_https") or m_item.get("media_url")
                    if c_media_url:
                        ext = get_file_extension(c_media_url)
                        c_media_local_path = f"comment_media/{tid}_1.{ext}"

                replies.append(
                    Reply(
                        reply_id=str(tid),
                        username=uname,
                        user_id=uid,
                        text=text,
                        posted_at=posted_at,
                        like_count=like_count,
                        replied_to_user=legacy.get("in_reply_to_screen_name"),
                        media_url=c_media_url,
                        media_local_path=c_media_local_path
                    )
                )

        return replies

    def _parse_tweet_detail_comments(self, json_data_list: List[dict], focal_id: str, max_comments: int) -> List[Comment]:
        """Parse multiple TweetDetail GraphQL responses into top level Comment objects with nested Reply lists."""
        def extract_tweet_results(node):
            res = []
            if isinstance(node, dict):
                if "tweet_results" in node and isinstance(node["tweet_results"], dict) and node["tweet_results"].get("result"):
                    res.append(node["tweet_results"].get("result"))
                for k, v in node.items():
                    if k != "tweet_results":
                        res.extend(extract_tweet_results(v))
            elif isinstance(node, list):
                for item in node:
                    res.extend(extract_tweet_results(item))
            return res

        nodes = []
        for jd in json_data_list:
            nodes.extend(extract_tweet_results(jd))
        top_comments_map: Dict[str, Comment] = {}
        sub_replies_list: List[dict] = []
        seen_ids = set()

        for n in nodes:
            legacy = n.get("legacy", {})
            tid = legacy.get("id_str")
            if not tid or tid == focal_id or tid in seen_ids:
                continue

            seen_ids.add(tid)
            user_res = n.get("core", {}).get("user_results", {}).get("result", {})
            uname = self._extract_username(user_res)
            uid = str(user_res.get("rest_id", "0"))
            is_verified = bool(user_res.get("is_blue_verified") or user_res.get("legacy", {}).get("verified"))

            text = legacy.get("full_text") or ""
            posted_at = parse_twitter_date(legacy.get("created_at"))
            like_count = legacy.get("favorite_count", 0)
            reply_count = legacy.get("reply_count", 0)
            reply_to_id = legacy.get("in_reply_to_status_id_str")

            mentions = [f"@{m.get('screen_name')}" for m in legacy.get("entities", {}).get("user_mentions", []) if m.get("screen_name")]

            ext_entities = legacy.get("extended_entities", {}) or legacy.get("entities", {})
            media_list = ext_entities.get("media", [])
            c_media_url = None
            c_media_local_path = None
            if media_list:
                m_item = media_list[0]
                c_media_url = m_item.get("media_url_https") or m_item.get("media_url")
                if c_media_url:
                    ext = get_file_extension(c_media_url)
                    c_media_local_path = f"comment_media/{tid}_1.{ext}"

            if reply_to_id == focal_id or not reply_to_id:
                if len(top_comments_map) < max_comments:
                    c_obj = Comment(
                        comment_id=str(tid),
                        username=uname,
                        user_id=uid,
                        is_verified=is_verified,
                        text=text,
                        posted_at=posted_at,
                        like_count=like_count,
                        reply_count=reply_count,
                        is_reply=False,
                        mentions=mentions,
                        media_url=c_media_url,
                        media_local_path=c_media_local_path,
                        replies=[]
                    )
                    top_comments_map[str(tid)] = c_obj
            else:
                sub_replies_list.append({
                    "reply_id": str(tid),
                    "reply_to_id": str(reply_to_id),
                    "username": uname,
                    "user_id": uid,
                    "text": text,
                    "posted_at": posted_at,
                    "like_count": like_count,
                    "replied_to_user": legacy.get("in_reply_to_screen_name"),
                    "media_url": c_media_url,
                    "media_local_path": c_media_local_path
                })

        for sr in sub_replies_list:
            parent_id = sr["reply_to_id"]
            if parent_id in top_comments_map:
                r_obj = Reply(
                    reply_id=sr["reply_id"],
                    username=sr["username"],
                    user_id=sr["user_id"],
                    text=sr["text"],
                    posted_at=sr["posted_at"],
                    like_count=sr["like_count"],
                    replied_to_user=sr["replied_to_user"],
                    media_url=sr.get("media_url"),
                    media_local_path=sr.get("media_local_path")
                )
                top_comments_map[parent_id].replies.append(r_obj)

        return list(top_comments_map.values())

    def scrape_hashtag(self, hashtag: str) -> Dict[str, Any]:
        """Scrape X (Twitter) posts by hashtag or keyword search stream."""
        import urllib.parse
        self.stats["attempted"] += 1
        clean_tag = hashtag.lstrip("#").strip()
        clean_tag = re.sub(r'\s+', ' ', clean_tag)
        
        is_explicit_tag = hashtag.strip().startswith("#") and " " not in clean_tag
        if is_explicit_tag:
            encoded_q = f"%23{urllib.parse.quote(clean_tag)}"
        else:
            encoded_q = urllib.parse.quote(clean_tag)

        search_url = f"https://x.com/search?q={encoded_q}&f=live"
        self.logger.info(f"Starting X search scrape for: {'#' + clean_tag if is_explicit_tag else clean_tag} via {search_url}")

        captured_tweets = []

        def page_action_callback(page):
            def on_response(response):
                try:
                    if "graphql" in response.url and "SearchTimeline" in response.url:
                        json_body = response.json()
                        def extract_tweet_results(node):
                            res = []
                            if isinstance(node, dict):
                                if "tweet_results" in node and isinstance(node["tweet_results"], dict) and node["tweet_results"].get("result"):
                                    res.append(node["tweet_results"])
                                for k, v in node.items():
                                    if k != "tweet_results":
                                        res.extend(extract_tweet_results(v))
                            elif isinstance(node, list):
                                for item in node:
                                    res.extend(extract_tweet_results(item))
                            return res

                        found_tweets = extract_tweet_results(json_body)
                        for tw in found_tweets:
                            captured_tweets.append(tw)
                except Exception as ex:
                    self.logger.debug(f"Error intercepting SearchTimeline: {ex}")

            page.on("response", on_response)
            page.wait_for_timeout(3500)
            
            last_count = 0
            stuck_count = 0

            while len(captured_tweets) < self.max_posts and stuck_count < 10:
                current_count = len(captured_tweets)
                if current_count == last_count:
                    stuck_count += 1
                else:
                    stuck_count = 0
                    last_count = current_count

                page.evaluate("window.scrollBy(0, 2500)")
                page.wait_for_timeout(2500)

        response = self.fetch_with_retry(
            search_url,
            is_block_func=check_x_block,
            page_action=page_action_callback
        )

        # Fallback to Top search if Live search returned 0
        if not captured_tweets:
            top_search_url = f"https://x.com/search?q={encoded_q}"
            self.logger.info(f"Live search returned 0 tweets. Falling back to Top search: {top_search_url}")
            self.fetch_with_retry(
                top_search_url,
                is_block_func=check_x_block,
                page_action=page_action_callback
            )

        seen_ids = set()
        posts_list: List[Post] = []

        for tweet_node in captured_tweets:
            if len(posts_list) >= self.max_posts:
                break
            post_obj = self._parse_tweet_object(tweet_node)
            if post_obj and post_obj.post_id not in seen_ids:
                seen_ids.add(post_obj.post_id)
                posts_list.append(post_obj)

        safe_tag = re.sub(r'[^a-zA-Z0-9_]', '_', clean_tag)
        prefix = "hashtag" if is_explicit_tag else "search"
        dummy_identity = Identity(
            username=f"{prefix}_{safe_tag}",
            full_name=f"#{clean_tag}" if is_explicit_tag else f"Search: {clean_tag}",
            user_id="0",
            profile_pic_url=None,
            account_type="hashtag" if is_explicit_tag else "search"
        )
        dummy_biostats = BioStats(
            bio=f"Posts matching {'#' + clean_tag if is_explicit_tag else clean_tag}",
            post_count=len(posts_list),
            scraped_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        )
        profile_obj = UserProfile(
            identity=dummy_identity,
            bio_stats=dummy_biostats,
            posts=posts_list
        )

        self.stats["succeeded"] += 1
        self.stats["posts_scraped"] += len(posts_list)

        return {
            "profile": profile_obj,
            "posts": posts_list
        }

    def discover_posts(self, target: str, hashtag: bool = False) -> tuple[Any, List[str]]:
        """Lightweight Producer: discovers profile metadata and tweet IDs only. No comment scraping."""
        clean_name = target.lstrip("#@").strip()
        self.logger.info(f"[Producer] Discovering tweets for {'hashtag #' + clean_name if hashtag else '@' + clean_name}...")

        if hashtag:
            import urllib.parse
            # Hashtag / Keyword search discovery — intercept SearchTimeline GraphQL for tweet IDs
            clean_tag = re.sub(r'\s+', ' ', clean_name)
            is_explicit_tag = target.strip().startswith("#") and " " not in clean_tag
            if is_explicit_tag:
                encoded_q = f"%23{urllib.parse.quote(clean_tag)}"
            else:
                encoded_q = urllib.parse.quote(clean_tag)

            search_url = f"https://x.com/search?q={encoded_q}&f=live"
            self.logger.info(f"[Producer] Starting X search discovery for: {'#' + clean_tag if is_explicit_tag else clean_tag} via {search_url}")

            captured_tweets = []

            def hashtag_page_action(page):
                def on_response(response):
                    try:
                        if "graphql" in response.url and "SearchTimeline" in response.url:
                            json_body = response.json()

                            def extract_tweet_results(node):
                                res = []
                                if isinstance(node, dict):
                                    if "tweet_results" in node and isinstance(node["tweet_results"], dict) and node["tweet_results"].get("result"):
                                        res.append(node["tweet_results"])
                                    for k, v in node.items():
                                        if k != "tweet_results":
                                            res.extend(extract_tweet_results(v))
                                elif isinstance(node, list):
                                    for item in node:
                                        res.extend(extract_tweet_results(item))
                                return res

                            found = extract_tweet_results(json_body)
                            for tw in found:
                                captured_tweets.append(tw)
                    except Exception as ex:
                        self.logger.debug(f"Error intercepting SearchTimeline in discover_posts: {ex}")

                page.on("response", on_response)
                page.wait_for_timeout(3500)

                last_count = 0
                stuck_count = 0
                while len(captured_tweets) < self.max_posts and stuck_count < 10:
                    current = len(captured_tweets)
                    if current == last_count:
                        stuck_count += 1
                    else:
                        stuck_count = 0
                        last_count = current
                    page.evaluate("window.scrollBy(0, 2500)")
                    page.wait_for_timeout(2500)

            self.fetch_with_retry(search_url, is_block_func=check_x_block, page_action=hashtag_page_action)

            # Fallback to Top search if Live search returned 0 tweets
            if not captured_tweets:
                top_search_url = f"https://x.com/search?q={encoded_q}"
                self.logger.info(f"[Producer] Live search returned 0 tweets. Falling back to Top search: {top_search_url}")
                self.fetch_with_retry(top_search_url, is_block_func=check_x_block, page_action=hashtag_page_action)

            seen_ids = set()
            tweet_ids = []
            discovered_posts = []
            for tw_node in captured_tweets:
                post_obj = self._parse_tweet_object(tw_node)
                if post_obj and post_obj.post_id not in seen_ids:
                    seen_ids.add(post_obj.post_id)
                    tweet_ids.append(post_obj.post_id)
                    discovered_posts.append(post_obj)
                    self._discovered_posts_cache[str(post_obj.post_id)] = post_obj
                if len(tweet_ids) >= self.max_posts:
                    break

            safe_tag = re.sub(r'[^a-zA-Z0-9_]', '_', clean_tag)
            prefix = "hashtag" if is_explicit_tag else "search"
            dummy_identity = Identity(
                username=f"{prefix}_{safe_tag}",
                full_name=f"#{clean_tag}" if is_explicit_tag else f"Search: {clean_tag}",
                user_id="0",
                profile_pic_url=None,
                account_type="hashtag" if is_explicit_tag else "search"
            )
            dummy_biostats = BioStats(
                bio=f"Posts matching {'#' + clean_tag if is_explicit_tag else clean_tag}",
                post_count=len(tweet_ids),
                scraped_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            )
            profile_obj = UserProfile(identity=dummy_identity, bio_stats=dummy_biostats, posts=discovered_posts)
            self.logger.info(f"[Producer] Search/hashtag discovery complete. Found {len(tweet_ids)} tweet IDs ({len(discovered_posts)} post objects cached).")
            return profile_obj, tweet_ids

        # --- Profile discovery (non-hashtag) ---
        profile_url = f"https://x.com/{clean_name}"

        captured_data = {
            "user": None,
            "timeline_tweets": [],
        }
        seen_ids = set()
        tweet_ids = []

        def extract_tweet_results(node):
            res = []
            if isinstance(node, dict):
                if "tweet_results" in node and isinstance(node["tweet_results"], dict) and node["tweet_results"].get("result"):
                    res.append(node["tweet_results"])
                for k, v in node.items():
                    if k != "tweet_results":
                        res.extend(extract_tweet_results(v))
            elif isinstance(node, list):
                for item in node:
                    res.extend(extract_tweet_results(item))
            return res

        def process_tweet_node(tw_node):
            try:
                post_obj = self._parse_tweet_object(tw_node, clean_name)
                if post_obj and post_obj.post_id and post_obj.post_id not in seen_ids:
                    seen_ids.add(post_obj.post_id)
                    tweet_ids.append(post_obj.post_id)
                    self._discovered_posts_cache[str(post_obj.post_id)] = post_obj
            except Exception:
                pass

        def page_setup_callback(page):
            def on_response(response):
                try:
                    url = response.url
                    if "graphql" not in url:
                        return

                    if "UserByScreenName" in url:
                        json_body = response.json()
                        captured_data["user"] = json_body.get("data", {}).get("user", {}).get("result", {})

                    elif any(kw in url for kw in ("UserTweets", "UserOriginalsTimeline", "UserTweetsAndReplies", "ProfileTimeline", "UserMedia", "UserReplies", "Timeline", "SearchTimeline")) and "UserByScreenName" not in url:
                        json_body = response.json()
                        user_obj = json_body.get("data", {}).get("user", {}).get("result", {})
                        if not captured_data["user"] and user_obj:
                            captured_data["user"] = user_obj

                        found = extract_tweet_results(json_body)
                        for tw in found:
                            captured_data["timeline_tweets"].append(tw)
                            process_tweet_node(tw)

                except Exception as ex:
                    self.logger.debug(f"[Producer] Error parsing response: {ex}")

            page.on("response", on_response)

        def harvest_dom_ids(page):
            try:
                found_ids = page.evaluate("""(uname) => {
                    const links = Array.from(document.querySelectorAll('a[href*="/status/"]'));
                    const ids = [];
                    const uLow = uname.toLowerCase();
                    for (const a of links) {
                        const href = (a.getAttribute('href') || "").toLowerCase();
                        const m = href.match(/\\/status\\/(\\d+)/);
                        if (m && m[1] && !ids.includes(m[1])) {
                            // Prioritize status links containing user's handle, or include all status links on profile
                            if (href.includes('/' + uLow + '/status/') || !href.startsWith('/i/')) {
                                ids.push(m[1]);
                            }
                        }
                    }
                    return ids;
                }""", clean_name)
                for did in (found_ids or []):
                    if did not in seen_ids:
                        seen_ids.add(did)
                        tweet_ids.append(did)
            except Exception:
                pass

        def create_scroll_action(target_max):
            def page_action(page):
                page.wait_for_timeout(3000)
                harvest_dom_ids(page)
                last_len = len(tweet_ids)
                stuck = 0
                max_stuck = 12

                while len(tweet_ids) < target_max and stuck < max_stuck:
                    page.evaluate("window.scrollBy(0, 2500)")
                    page.wait_for_timeout(1600)
                    harvest_dom_ids(page)

                    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                    page.wait_for_timeout(1800)
                    harvest_dom_ids(page)

                    cur_len = len(tweet_ids)
                    if cur_len == last_len:
                        stuck += 1
                        # Jiggle scroll: scroll up slightly then back down to wake Twitter's virtual scroll observer
                        if stuck % 3 == 0:
                            page.evaluate("window.scrollBy(0, -700)")
                            page.wait_for_timeout(800)
                            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                            page.wait_for_timeout(1500)
                            harvest_dom_ids(page)
                    else:
                        stuck = 0
                        last_len = cur_len

            return page_action

        # Phase 1: Main timeline
        try:
            self.fetch_with_retry(
                profile_url,
                is_block_func=check_x_block,
                page_setup=page_setup_callback,
                page_action=create_scroll_action(self.max_posts)
            )
        except Exception as ex:
            if captured_data["user"] or tweet_ids:
                self.logger.warning(
                    f"[Producer] Main timeline navigation encountered notice ({ex}), "
                    f"but user profile and {len(tweet_ids)} tweets were captured. Continuing..."
                )
            else:
                raise ex

        if not captured_data["user"]:
            raise ProfileNotFoundError(f"User @{clean_name} not found on X or profile is unavailable.")

        user_identity = self._parse_user_object(captured_data["user"], clean_name)
        bio_stats = self._parse_bio_stats(captured_data["user"])

        # Process any remaining GraphQL tweet nodes captured
        for tw in captured_data["timeline_tweets"]:
            process_tweet_node(tw)

        # Phase 2: with_replies tab if more posts needed
        if len(tweet_ids) < self.max_posts:
            self.logger.info(f"[Producer] Discovered {len(tweet_ids)} tweets from main tab (target: {self.max_posts}). Fetching from @{clean_name}/with_replies...")
            replies_url = f"https://x.com/{clean_name}/with_replies"
            try:
                self.fetch_with_retry(
                    replies_url,
                    is_block_func=check_x_block,
                    page_setup=page_setup_callback,
                    page_action=create_scroll_action(self.max_posts)
                )
            except Exception as ex:
                self.logger.debug(f"[Producer] Could not fetch with_replies: {ex}")

        # Phase 3: media tab if more posts needed
        if len(tweet_ids) < self.max_posts:
            self.logger.info(f"[Producer] Discovered {len(tweet_ids)} tweets so far (target: {self.max_posts}). Fetching from @{clean_name}/media...")
            media_url = f"https://x.com/{clean_name}/media"
            try:
                self.fetch_with_retry(
                    media_url,
                    is_block_func=check_x_block,
                    page_setup=page_setup_callback,
                    page_action=create_scroll_action(self.max_posts)
                )
            except Exception as ex:
                self.logger.debug(f"[Producer] Could not fetch media: {ex}")

        # Phase 4: Full Search timeline via from:{clean_name} if still fewer than max_posts
        if len(tweet_ids) < self.max_posts:
            self.logger.info(f"[Producer] Discovered {len(tweet_ids)} tweets so far (target: {self.max_posts}). Searching complete history via from:{clean_name}...")
            search_url = f"https://x.com/search?q=from%3A{clean_name}&f=live"
            try:
                self.fetch_with_retry(
                    search_url,
                    is_block_func=check_x_block,
                    page_setup=page_setup_callback,
                    page_action=create_scroll_action(self.max_posts)
                )
            except Exception as ex:
                self.logger.debug(f"[Producer] Could not search from:{clean_name}: {ex}")

        discovered_posts = [self._discovered_posts_cache[tid] for tid in tweet_ids[:self.max_posts] if tid in self._discovered_posts_cache]
        profile_obj = UserProfile(
            identity=user_identity,
            bio_stats=bio_stats,
            posts=discovered_posts
        )

        final_tweet_ids = tweet_ids[:self.max_posts]
        self.stats["succeeded"] += 1
        self.logger.info(f"[Producer] Discovery complete for @{clean_name}: {len(final_tweet_ids)} tweet IDs collected ({len(discovered_posts)} post objects cached).")
        return profile_obj, final_tweet_ids

    def scrape_post(self, target_username: str, post_id: str, page) -> Post:
        """Fetch and parse details for a single X tweet via post ID using an open browser page context."""
        clean_user = target_username.lstrip("@").strip()
        # Canonicalize tweet_url: if target is a search query or hashtag, use official /i/status/ URL
        if " " in clean_user or clean_user.startswith(("search_", "hashtag_")) or not clean_user.replace("_", "").isalnum():
            tweet_url = f"https://x.com/i/status/{post_id}"
        else:
            tweet_url = f"https://x.com/{clean_user}/status/{post_id}"
        self.logger.info(f"Scraping tweet: {post_id} ({tweet_url})")

        captured_data = {
            "tweet_node": None,
            "tweet_details_raw_list": []
        }

        def on_response(response):
            try:
                url = response.url
                if "graphql" in url and any(kw in url for kw in ("TweetDetail", "TweetResultByRestId")):
                    json_body = response.json()
                    if "TweetDetail" in url:
                        captured_data["tweet_details_raw_list"].append(json_body)

                    def extract_tweet_results(node):
                        res_list = []
                        if isinstance(node, dict):
                            if "tweet_results" in node and isinstance(node["tweet_results"], dict) and node["tweet_results"].get("result"):
                                res_list.append(node["tweet_results"].get("result"))
                            for k, v in node.items():
                                if k != "tweet_results":
                                    res_list.extend(extract_tweet_results(v))
                        elif isinstance(node, list):
                            for item in node:
                                res_list.extend(extract_tweet_results(item))
                        return res_list

                    nodes = extract_tweet_results(json_body)
                    for n in nodes:
                        # Handle TweetWithVisibilityResults wrapper
                        actual = n
                        if actual.get("__typename") == "TweetWithVisibilityResults":
                            actual = actual.get("tweet", {})
                        legacy = actual.get("legacy", {})
                        rest_id = actual.get("rest_id")
                        if not captured_data["tweet_node"]:
                            if (legacy.get("id_str") == str(post_id)) or (str(rest_id) == str(post_id)):
                                captured_data["tweet_node"] = actual
            except Exception as ex:
                self.logger.debug(f"Error reading TweetDetail payload: {ex}")

        # Remove any stale listeners from previous scrape_post calls on this page
        try:
            page.remove_listener("response", on_response)
        except Exception:
            pass

        page.on("response", on_response)

        try:
            page.goto(tweet_url, wait_until="domcontentloaded")
            page.wait_for_timeout(3500)
            
            # Check if we got redirected to a login wall or block page
            current_url = page.url.lower()
            if "login" in current_url or "checkpoint" in current_url or "consent" in current_url or "flow" in current_url:
                from scrapers.base import DetectionError
                raise DetectionError(f"Redirected to {current_url} while scraping {tweet_url}. Cookie may be expired or blocked.")

            # Scroll to load more replies/comments
            for _ in range(3):
                page.evaluate("window.scrollBy(0, 1200)")
                page.wait_for_timeout(1500)
        except Exception as nav_ex:
            self.logger.warning(f"Navigation error for tweet {post_id}: {nav_ex}")

        # Clean up listener to prevent stacking across tweets
        try:
            page.remove_listener("response", on_response)
        except Exception:
            pass

        post_obj = None
        if captured_data["tweet_node"]:
            # Wrap it back into the format _parse_tweet_object expects
            post_obj = self._parse_tweet_object({"result": captured_data["tweet_node"]}, clean_user)

        if not post_obj:
            if str(post_id) in self._discovered_posts_cache:
                self.logger.info(f"Using discovery-cached post object for tweet {post_id}")
                post_obj = self._discovered_posts_cache[str(post_id)].model_copy(deep=True)
            else:
                self.logger.warning(f"Could not parse tweet {post_id} from GraphQL. Creating minimal post object.")
                post_obj = Post(
                    post_id=str(post_id),
                    post_url=tweet_url,
                    post_type="tweet",
                    caption=f"Tweet {post_id}",
                    posted_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                    engagement=Engagement(like_count=0, comment_count=0),
                    media=[],
                    comments=[],
                    likers=[]
                )

        if self.max_comments > 0 and captured_data["tweet_details_raw_list"]:
            comments = self._parse_tweet_detail_comments(captured_data["tweet_details_raw_list"], str(post_id), self.max_comments)
            post_obj.comments = comments

        self.stats["posts_scraped"] += 1
        return post_obj

    def scrape_network(self, username: str, network_type: str = "followers", max_users: int = 50) -> List[UserNetworkItem]:
        """Scrape target's followers or following user network list."""
        clean_user = username.lstrip("@").strip()
        endpoint_url = f"https://x.com/{clean_user}/{network_type}"
        self.logger.info(f"Scraping X network ({network_type}) for: @{clean_user}")

        discovered_users: List[UserNetworkItem] = []
        captured_user_nodes = []
        dom_users = []

        def page_setup_callback(page):
            def on_response(response):
                try:
                    url = response.url
                    if "graphql" in url and any(kw in url for kw in ("Followers", "Following", "BlueVerifiedFollowers")):
                        json_body = response.json()
                        def extract_users(node):
                            if isinstance(node, dict):
                                if "user_results" in node and isinstance(node["user_results"], dict) and node["user_results"].get("result"):
                                    captured_user_nodes.append(node["user_results"]["result"])
                                for v in node.values():
                                    extract_users(v)
                            elif isinstance(node, list):
                                for item in node:
                                    extract_users(item)
                        extract_users(json_body)
                except Exception:
                    pass

            page.on("response", on_response)

        def page_action_callback(page):
            nonlocal dom_users
            page.wait_for_timeout(3000)
            
            js_dom_users = """
            () => {
                const users = [];
                const cells = document.querySelectorAll('div[data-testid="UserCell"]');
                cells.forEach(cell => {
                    let handle = "";
                    const atSpans = Array.from(cell.querySelectorAll('span'));
                    const handleSpan = atSpans.find(s => s.textContent && s.textContent.trim().startsWith('@'));
                    if (handleSpan) {
                        handle = handleSpan.textContent.trim().replace(/^@/, '');
                    } else {
                        const profileLink = cell.querySelector('a[role="link"][href^="/"]');
                        if (profileLink) {
                            const href = profileLink.getAttribute('href') || "";
                            const clean = href.replace(/^\\//, '').split('/')[0].split('?')[0];
                            if (clean && !['home', 'explore', 'notifications', 'messages', 'i'].includes(clean.toLowerCase())) {
                                handle = clean;
                            }
                        }
                    }
                    if (!handle) return;

                    let name = "";
                    for (const s of atSpans) {
                        const t = s.textContent?.trim() || "";
                        if (t && !t.startsWith('@') && !['Follow', 'Following', 'Follows you', 'Pending'].includes(t)) {
                            name = t;
                            break;
                        }
                    }

                    const img = cell.querySelector('img[src*="profile_images"]')?.getAttribute('src') || "";
                    const bioEl = cell.querySelector('div[dir="auto"]:not(:first-child)');
                    const bio = bioEl ? bioEl.textContent?.trim() : "";
                    const isVerified = Boolean(cell.querySelector('svg[data-testid="icon-verified"]'));

                    users.push({
                        username: handle,
                        fullName: name || handle,
                        pfp: img,
                        bio: bio,
                        isVerified: isVerified
                    });
                });
                return users;
            }
            """
            scroll_rounds = max(2, min(12, (max_users + 7) // 8))
            for _ in range(scroll_rounds):
                batch = page.evaluate(js_dom_users) or []
                for b in batch:
                    if not any(d["username"].lower() == b["username"].lower() for d in dom_users):
                        dom_users.append(b)
                if len(captured_user_nodes) >= max_users and len(dom_users) >= max_users:
                    break
                page.evaluate("window.scrollBy(0, 2000)")
                page.wait_for_timeout(1800)

        try:
            self.fetch_with_retry(
                endpoint_url,
                is_block_func=check_x_block,
                page_setup=page_setup_callback,
                page_action=page_action_callback
            )
        except Exception as e:
            self.logger.warning(f"Error fetching network for @{clean_user}: {e}")

        seen_uids = set()
        seen_unames = set()

        for u_node in captured_user_nodes:
            if len(discovered_users) >= max_users:
                break
            
            # Deep unwrap nested user results
            node = u_node.get("result", u_node) if isinstance(u_node, dict) else {}
            core = node.get("core", {})
            core_res = core.get("user_results", {}).get("result", {})
            legacy = node.get("legacy") or core_res.get("legacy") or {}

            uid = str(node.get("rest_id") or core_res.get("rest_id") or legacy.get("id_str") or "")
            uname = (
                legacy.get("screen_name")
                or core.get("screen_name")
                or node.get("screen_name")
                or ""
            ).strip().lstrip("@")

            if not uname and uid:
                # Look up in DOM users by uid if possible
                uname = f"user_{uid}"

            if not uname:
                continue

            fname = legacy.get("name") or core.get("name") or node.get("name") or uname

            if uname.lower() not in seen_unames:
                seen_unames.add(uname.lower())
                if uid:
                    seen_uids.add(uid)
                avatar = get_high_res_avatar(legacy.get("profile_image_url_https"))
                discovered_users.append(UserNetworkItem(
                    user_id=uid or uname,
                    username=uname,
                    full_name=fname,
                    profile_pic_url=avatar,
                    bio=legacy.get("description"),
                    is_verified=bool(legacy.get("verified") or node.get("is_blue_verified")),
                    followers_count=legacy.get("followers_count", 0),
                    following_count=legacy.get("friends_count", 0),
                    relationship_type=network_type,
                    scraped_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
                ))

        # Merge DOM-extracted users if GraphQL yielded fewer than max_users
        if len(discovered_users) < max_users and dom_users:
            for du in dom_users:
                if len(discovered_users) >= max_users:
                    break
                d_uname = du.get("username", "").strip().lstrip("@")
                if d_uname and d_uname.lower() not in seen_unames:
                    seen_unames.add(d_uname.lower())
                    discovered_users.append(UserNetworkItem(
                        user_id=d_uname,
                        username=d_uname,
                        full_name=du.get("fullName") or d_uname,
                        profile_pic_url=du.get("pfp"),
                        bio=du.get("bio"),
                        is_verified=bool(du.get("isVerified")),
                        relationship_type=network_type,
                        scraped_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
                    ))

        self.logger.info(f"Retrieved {len(discovered_users)} {network_type} for @{clean_user}")
        return discovered_users

    def scrape_likes(self, username: str, max_posts: int = 20) -> List[Post]:
        """Scrape posts liked by the target account."""
        clean_user = username.lstrip("@").strip()
        likes_url = f"https://x.com/{clean_user}/likes"
        self.logger.info(f"Scraping liked tweets for: @{clean_user}")

        captured_tweets = []

        def page_setup_callback(page):
            def on_response(response):
                try:
                    url = response.url
                    if "graphql" in url and "Likes" in url:
                        json_body = response.json()
                        def extract_tweets(node):
                            if isinstance(node, dict):
                                if "tweet_results" in node and isinstance(node["tweet_results"], dict) and node["tweet_results"].get("result"):
                                    captured_tweets.append(node["tweet_results"])
                                for v in node.values():
                                    extract_tweets(v)
                            elif isinstance(node, list):
                                for item in node:
                                    extract_tweets(item)
                        extract_tweets(json_body)
                except Exception:
                    pass

            page.on("response", on_response)

        def page_action_callback(page):
            page.wait_for_timeout(3000)
            for _ in range(max(2, max_posts // 10)):
                if len(captured_tweets) >= max_posts:
                    break
                page.evaluate("window.scrollBy(0, 2000)")
                page.wait_for_timeout(2000)

        try:
            self.fetch_with_retry(
                likes_url,
                is_block_func=check_x_block,
                page_setup=page_setup_callback,
                page_action=page_action_callback
            )
        except Exception as e:
            self.logger.warning(f"Error fetching likes for @{clean_user}: {e}")

        seen_ids = set()
        posts_list: List[Post] = []
        for tw in captured_tweets:
            if len(posts_list) >= max_posts:
                break
            p = self._parse_tweet_object(tw, clean_user)
            if p and p.post_id not in seen_ids:
                seen_ids.add(p.post_id)
                posts_list.append(p)

        return posts_list

    def search_tweets(self, query: str, max_posts: int = 20) -> List[Post]:
        """Execute advanced search query on X (keywords, geocode, date ranges, filters)."""
        import urllib.parse
        encoded_q = urllib.parse.quote(query)
        search_url = f"https://x.com/search?q={encoded_q}&f=live"
        self.logger.info(f"Executing advanced X search: '{query}' via {search_url}")

        captured_tweets = []

        def page_setup_callback(page):
            def on_response(response):
                try:
                    url = response.url
                    if "graphql" in url and "SearchTimeline" in url:
                        json_body = response.json()
                        def extract_tweets(node):
                            if isinstance(node, dict):
                                if "tweet_results" in node and isinstance(node["tweet_results"], dict) and node["tweet_results"].get("result"):
                                    captured_tweets.append(node["tweet_results"])
                                for v in node.values():
                                    extract_tweets(v)
                            elif isinstance(node, list):
                                for item in node:
                                    extract_tweets(item)
                        extract_tweets(json_body)
                except Exception:
                    pass

            page.on("response", on_response)

        def page_action_callback(page):
            page.wait_for_timeout(3500)
            for _ in range(max(2, max_posts // 10)):
                if len(captured_tweets) >= max_posts:
                    break
                page.evaluate("window.scrollBy(0, 2500)")
                page.wait_for_timeout(2000)

        try:
            self.fetch_with_retry(
                search_url,
                is_block_func=check_x_block,
                page_setup=page_setup_callback,
                page_action=page_action_callback
            )
        except Exception as e:
            self.logger.warning(f"Error executing search '{query}': {e}")

        seen_ids = set()
        posts_list: List[Post] = []
        for tw in captured_tweets:
            if len(posts_list) >= max_posts:
                break
            p = self._parse_tweet_object(tw, "search")
            if p and p.post_id not in seen_ids:
                seen_ids.add(p.post_id)
                posts_list.append(p)

        return posts_list

    def scrape_retweeters(self, tweet_id: str, max_users: int = 50) -> List[Liker]:
        """Scrape profile dossiers of users who reposted/retweeted a specific tweet."""
        retweets_url = f"https://x.com/i/status/{tweet_id}/retweets"
        self.logger.info(f"Scraping retweeters for tweet {tweet_id} via {retweets_url}")

        reposters: List[Liker] = []
        captured_user_nodes = []

        def page_setup_callback(page):
            def on_response(response):
                try:
                    url = response.url
                    if "graphql" in url and "Retweeters" in url:
                        json_body = response.json()
                        def extract_users(node):
                            if isinstance(node, dict):
                                if "user_results" in node and isinstance(node["user_results"], dict) and node["user_results"].get("result"):
                                    captured_user_nodes.append(node["user_results"]["result"])
                                for v in node.values():
                                    extract_users(v)
                            elif isinstance(node, list):
                                for item in node:
                                    extract_users(item)
                        extract_users(json_body)
                except Exception:
                    pass

            page.on("response", on_response)

        def page_action_callback(page):
            page.wait_for_timeout(3000)
            for _ in range(max(2, max_users // 15)):
                if len(captured_user_nodes) >= max_users:
                    break
                page.evaluate("window.scrollBy(0, 2000)")
                page.wait_for_timeout(2000)

        try:
            self.fetch_with_retry(
                retweets_url,
                is_block_func=check_x_block,
                page_setup=page_setup_callback,
                page_action=page_action_callback
            )
        except Exception as e:
            self.logger.warning(f"Error fetching retweeters for tweet {tweet_id}: {e}")

        seen_uids = set()
        for u_node in captured_user_nodes:
            if len(reposters) >= max_users:
                break
            legacy = u_node.get("legacy", {})
            uid = str(u_node.get("rest_id") or legacy.get("id_str") or "")
            uname = legacy.get("screen_name") or ""
            if uid and uid not in seen_uids:
                seen_uids.add(uid)
                avatar = get_high_res_avatar(legacy.get("profile_image_url_https"))
                reposters.append(Liker(
                    username=uname,
                    full_name=legacy.get("name"),
                    user_id=uid,
                    profile_pic_url=avatar,
                    description=legacy.get("description"),
                    followers_count=legacy.get("followers_count", 0),
                    is_verified=bool(legacy.get("verified") or u_node.get("is_blue_verified"))
                ))

        self.logger.info(f"Captured {len(reposters)} reposter profile dossiers for tweet {tweet_id}")
        return reposters

    def scrape_likers(self, tweet_id: str, max_users: int = 50) -> List[Liker]:
        """Scrape profile dossiers of users who liked/favorited a specific tweet."""
        likes_url = f"https://x.com/i/status/{tweet_id}/likes"
        self.logger.info(f"Scraping likers for tweet {tweet_id} via {likes_url}")

        likers: List[Liker] = []
        captured_user_nodes = []

        def page_setup_callback(page):
            def on_response(response):
                try:
                    url = response.url
                    if "graphql" in url and ("Favoriters" in url or "Likes" in url):
                        json_body = response.json()
                        def extract_users(node):
                            if isinstance(node, dict):
                                if "user_results" in node and isinstance(node["user_results"], dict) and node["user_results"].get("result"):
                                    captured_user_nodes.append(node["user_results"]["result"])
                                for v in node.values():
                                    extract_users(v)
                            elif isinstance(node, list):
                                for item in node:
                                    extract_users(item)
                        extract_users(json_body)
                except Exception:
                    pass

            page.on("response", on_response)

        def page_action_callback(page):
            page.wait_for_timeout(3000)
            for _ in range(max(2, max_users // 15)):
                if len(captured_user_nodes) >= max_users:
                    break
                page.evaluate("window.scrollBy(0, 2000)")
                page.wait_for_timeout(2000)

        try:
            self.fetch_with_retry(
                likes_url,
                is_block_func=check_x_block,
                page_setup=page_setup_callback,
                page_action=page_action_callback
            )
        except Exception as e:
            self.logger.warning(f"Error fetching likers for tweet {tweet_id}: {e}")

        seen_uids = set()
        for u_node in captured_user_nodes:
            if len(likers) >= max_users:
                break
            legacy = u_node.get("legacy", {})
            uid = str(u_node.get("rest_id") or legacy.get("id_str") or "")
            uname = legacy.get("screen_name") or ""
            if uid and uid not in seen_uids:
                seen_uids.add(uid)
                avatar = get_high_res_avatar(legacy.get("profile_image_url_https"))
                likers.append(Liker(
                    username=uname,
                    full_name=legacy.get("name"),
                    user_id=uid,
                    profile_pic_url=avatar,
                    description=legacy.get("description"),
                    followers_count=legacy.get("followers_count", 0),
                    is_verified=bool(legacy.get("verified") or u_node.get("is_blue_verified"))
                ))

        self.logger.info(f"Captured {len(likers)} liker profile dossiers for tweet {tweet_id}")
        return likers
