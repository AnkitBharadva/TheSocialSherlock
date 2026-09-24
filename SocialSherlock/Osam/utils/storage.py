import os
import re
import json
import csv
import uuid
from typing import List, Any, Optional
from models.profile import UserProfile
from models.post import Post
from models.comment import Comment

WINDOWS_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10))
}

from pathlib import Path

def sanitize_path_segment(name: str) -> str:
    """Sanitize a directory/file name segment against traversal and illegal OS characters."""
    if not name:
        return "unnamed"
    clean = str(name).strip()
    clean = re.sub(r'[\\/*?:"<>|]', '_', clean)
    clean = clean.replace("..", "_")
    clean = re.sub(r'_+', '_', clean).strip(" ._")
    base_upper = clean.split(".")[0].upper()
    if base_upper in WINDOWS_RESERVED_NAMES:
        clean = f"_{clean}"
    return clean or "unnamed"

def sanitize_csv_cell(val: Any) -> Any:
    """Sanitize cell value to prevent CSV Formula Injection (CWE-1236) in spreadsheet tools."""
    if isinstance(val, str) and val.startswith(("=", "+", "-", "@", "\t", "\r")):
        return f"'{val}"
    return val

def safe_target_dir(base_output_dir: str, platform: str, username: str) -> str:
    """Safely build target directory path, preventing traversal out of base_output_dir."""
    plat_clean = sanitize_path_segment(platform)
    
    if username.startswith("tags/") or username.startswith("tags\\"):
        parts = [sanitize_path_segment(p) for p in re.split(r'[\\/]', username) if p]
        dir_path = os.path.abspath(os.path.join(base_output_dir, plat_clean, *parts))
    else:
        user_clean = sanitize_path_segment(username)
        dir_path = os.path.abspath(os.path.join(base_output_dir, plat_clean, user_clean))
        
    base_abs = os.path.abspath(base_output_dir)
    if not Path(dir_path).resolve().is_relative_to(Path(base_abs).resolve()):
        raise ValueError(f"Path traversal detected: {dir_path} is outside {base_abs}")
    return dir_path

def ensure_dir(path: str):
    """Ensure directory exists."""
    os.makedirs(path, exist_ok=True)

def _atomic_write_text(file_path: str, content: str):
    """Write text file atomically via temporary file and replace."""
    parent = os.path.dirname(file_path)
    if parent:
        ensure_dir(parent)
    temp_path = f"{file_path}.{uuid.uuid4().hex[:8]}.tmp"
    try:
        with open(temp_path, "w", encoding="utf-8") as f:
            f.write(content)
        os.replace(temp_path, file_path)
    finally:
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception:
                pass

def save_profile_json(platform: str, username: str, profile: UserProfile, base_output_dir: str) -> str:
    """Save profile to output/<platform>/<username>/profile.json (metadata only)"""
    dir_path = safe_target_dir(base_output_dir, platform, username)
    ensure_dir(dir_path)
    file_path = os.path.join(dir_path, "profile.json")
    
    profile_dict = profile.to_dict() if hasattr(profile, "to_dict") else dict(profile)
    # Provide lightweight post summaries in profile.json rather than duplicating full heavy comments tree
    posts_raw = getattr(profile, "posts", []) or []
    profile_dict["posts"] = [
        {
            "post_id": getattr(p, "post_id", None) or (p.get("post_id") if isinstance(p, dict) else ""),
            "post_url": getattr(p, "post_url", None) or (p.get("post_url") if isinstance(p, dict) else ""),
            "post_type": getattr(p, "post_type", None) or (p.get("post_type") if isinstance(p, dict) else "post"),
            "posted_at": getattr(p, "posted_at", None) or (p.get("posted_at") if isinstance(p, dict) else "")
        } for p in posts_raw
    ]
    
    _atomic_write_text(file_path, json.dumps(profile_dict, indent=2, ensure_ascii=False))
    return file_path

def save_posts_json(platform: str, username: str, posts: List[Post], base_output_dir: str) -> str:
    """Save posts to output/<platform>/<username>/posts.json"""
    dir_path = safe_target_dir(base_output_dir, platform, username)
    ensure_dir(dir_path)
    file_path = os.path.join(dir_path, "posts.json")
    
    posts_dict = [post.to_dict() for post in posts]
    _atomic_write_text(file_path, json.dumps(posts_dict, indent=2, ensure_ascii=False))
    return file_path

def save_posts_csv(platform: str, username: str, posts: List[Post], base_output_dir: str) -> str:
    """Save posts to output/<platform>/<username>/posts.csv (flat)"""
    dir_path = safe_target_dir(base_output_dir, platform, username)
    ensure_dir(dir_path)
    file_path = os.path.join(dir_path, "posts.csv")
    
    headers = [
        "post_id", "post_url", "post_type", "caption", "lang", "source",
        "is_quote_status", "is_repost", "original_post_url", "is_reply", "conversation_id", "possibly_sensitive",
        "hashtags", "mentions", "posted_at", "like_count", "comment_count",
        "share_count", "retweet_count", "quote_count", "bookmark_count",
        "save_count", "play_count", "view_count", "media_count"
    ]
    
    temp_path = f"{file_path}.{uuid.uuid4().hex[:8]}.tmp"
    try:
        with open(temp_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=headers)
            writer.writeheader()
            for post in posts:
                p_dict = post.to_dict()
                eng = p_dict.get("engagement", {})
                row = {
                    "post_id": p_dict.get("post_id"),
                    "post_url": p_dict.get("post_url"),
                    "post_type": p_dict.get("post_type"),
                    "caption": sanitize_csv_cell(p_dict.get("caption")),
                    "lang": sanitize_csv_cell(p_dict.get("lang")),
                    "source": sanitize_csv_cell(p_dict.get("source")),
                    "is_quote_status": p_dict.get("is_quote_status", False),
                    "is_repost": p_dict.get("is_repost", False),
                    "original_post_url": p_dict.get("original_post_url"),
                    "is_reply": p_dict.get("is_reply", False),
                    "conversation_id": p_dict.get("conversation_id"),
                    "possibly_sensitive": p_dict.get("possibly_sensitive", False),
                    "hashtags": sanitize_csv_cell(",".join(p_dict.get("hashtags") or [])),
                    "mentions": sanitize_csv_cell(",".join(p_dict.get("mentions") or [])),
                    "posted_at": p_dict.get("posted_at"),
                    "like_count": eng.get("like_count", 0),
                    "comment_count": eng.get("comment_count", 0),
                    "share_count": eng.get("share_count"),
                    "retweet_count": eng.get("retweet_count"),
                    "quote_count": eng.get("quote_count"),
                    "bookmark_count": eng.get("bookmark_count"),
                    "save_count": eng.get("save_count"),
                    "play_count": eng.get("play_count"),
                    "view_count": eng.get("view_count"),
                    "media_count": len(p_dict.get("media") or [])
                }
                writer.writerow(row)
        os.replace(temp_path, file_path)
    finally:
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception:
                pass
    return file_path

def save_comments_csv(platform: str, username: str, posts: List[Post], base_output_dir: str) -> str:
    """Save comments to output/<platform>/<username>/comments.csv (flat)"""
    dir_path = safe_target_dir(base_output_dir, platform, username)
    ensure_dir(dir_path)
    file_path = os.path.join(dir_path, "comments.csv")
    
    headers = [
        "post_id", "comment_id", "username", "user_id", "is_verified", "is_author",
        "text", "posted_at", "like_count", "reply_count", "is_reply",
        "parent_comment_id", "mentions", "media_url", "media_local_path",
        "gif_url", "gif_local_path"
    ]
    
    temp_path = f"{file_path}.{uuid.uuid4().hex[:8]}.tmp"
    try:
        with open(temp_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=headers)
            writer.writeheader()
            for post in posts:
                for comment in post.comments:
                    c_dict = comment.to_dict()
                    row = {
                        "post_id": post.post_id,
                        "comment_id": c_dict.get("comment_id"),
                        "username": sanitize_csv_cell(c_dict.get("username")),
                        "user_id": c_dict.get("user_id", "0"),
                        "is_verified": c_dict.get("is_verified", False),
                        "is_author": c_dict.get("is_author", False),
                        "text": sanitize_csv_cell(c_dict.get("text")),
                        "posted_at": c_dict.get("posted_at"),
                        "like_count": c_dict.get("like_count", 0),
                        "reply_count": c_dict.get("reply_count", 0),
                        "is_reply": False,
                        "parent_comment_id": None,
                        "mentions": sanitize_csv_cell(",".join(c_dict.get("mentions") or [])),
                        "media_url": c_dict.get("media_url"),
                        "media_local_path": c_dict.get("media_local_path"),
                        "gif_url": c_dict.get("gif_url"),
                        "gif_local_path": c_dict.get("gif_local_path")
                    }
                    writer.writerow(row)
                    
                    # Write nested replies
                    for reply in comment.replies:
                        r_dict = reply.to_dict() if hasattr(reply, "to_dict") else reply
                        r_row = {
                            "post_id": post.post_id,
                            "comment_id": r_dict.get("reply_id"),
                            "username": sanitize_csv_cell(r_dict.get("username")),
                            "user_id": r_dict.get("user_id", "0"),
                            "is_verified": r_dict.get("is_verified", False),
                            "is_author": False,
                            "text": sanitize_csv_cell(r_dict.get("text")),
                            "posted_at": r_dict.get("posted_at"),
                            "like_count": r_dict.get("like_count", 0),
                            "reply_count": 0,
                            "is_reply": True,
                            "parent_comment_id": c_dict.get("comment_id"),
                            "mentions": sanitize_csv_cell(r_dict.get("replied_to_user") or ""),
                            "media_url": r_dict.get("media_url"),
                            "media_local_path": r_dict.get("media_local_path"),
                            "gif_url": r_dict.get("gif_url"),
                            "gif_local_path": r_dict.get("gif_local_path")
                        }
                        writer.writerow(r_row)
        os.replace(temp_path, file_path)
    finally:
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception:
                pass
    return file_path

def save_post_isolated(platform: str, username: str, post: Post, base_output_dir: str) -> str:
    """Save post isolated details and comments to Level 2 nested directories."""
    target_dir = safe_target_dir(base_output_dir, platform, username)
    post_id_clean = sanitize_path_segment(str(post.post_id))
    post_dir = os.path.join(target_dir, post_id_clean)
    ensure_dir(post_dir)
    
    details_path = os.path.join(post_dir, "post_details.json")
    comments_path = os.path.join(post_dir, "comments.json")
    
    post_dict = post.to_dict()
    comments_list = post_dict.pop("comments", [])
    
    _atomic_write_text(details_path, json.dumps(post_dict, indent=2, ensure_ascii=False))
    _atomic_write_text(comments_path, json.dumps(comments_list, indent=2, ensure_ascii=False))
        
    # Asynchronously / non-blockingly index into Vault FTS5 search index
    try:
        from utils.search_index import get_vault_index
        index_dict = dict(post_dict)
        index_dict["comments"] = comments_list
        get_vault_index(base_output_dir).index_post(platform, username, index_dict)
    except Exception:
        pass

    return post_dir

def is_post_scraped(platform: str, username: str, post_id_or_shortcode: str, base_output_dir: str) -> bool:
    """Check if a post has already been scraped and saved under the target folder structure."""
    try:
        target_dir = safe_target_dir(base_output_dir, platform, username)
        post_id_clean = sanitize_path_segment(str(post_id_or_shortcode))
        post_dir = os.path.join(target_dir, post_id_clean)
        details_path = os.path.join(post_dir, "post_details.json")
        if os.path.exists(details_path) and os.path.getsize(details_path) > 0:
            return True

        # Check monolithic posts.json (used by X and Facebook)
        posts_json = os.path.join(target_dir, "posts.json")
        if os.path.exists(posts_json) and os.path.getsize(posts_json) > 0:
            with open(posts_json, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return any(str(p.get("post_id")) == str(post_id_clean) for p in data if isinstance(p, dict))
        return False
    except Exception:
        return False

def save_network_json(platform: str, username: str, network_type: str, items: list, base_output_dir: str) -> str:
    """Save followers/following network items to output/<platform>/<username>/network/<network_type>.json"""
    dir_path = safe_target_dir(base_output_dir, platform, username)
    net_dir = os.path.join(dir_path, "network")
    ensure_dir(net_dir)
    clean_type = sanitize_path_segment(network_type)
    file_path = os.path.join(net_dir, f"{clean_type}.json")
    
    items_dict = [item.to_dict() if hasattr(item, "to_dict") else item for item in items]
    _atomic_write_text(file_path, json.dumps(items_dict, indent=2, ensure_ascii=False))
    return file_path

def save_likes_json(platform: str, username: str, posts: List[Post], base_output_dir: str) -> str:
    """Save liked posts to output/<platform>/<username>/likes.json"""
    dir_path = safe_target_dir(base_output_dir, platform, username)
    ensure_dir(dir_path)
    file_path = os.path.join(dir_path, "likes.json")
    
    posts_dict = [post.to_dict() for post in posts]
    _atomic_write_text(file_path, json.dumps(posts_dict, indent=2, ensure_ascii=False))
    return file_path

def save_reposters_json(platform: str, username: str, post_id: str, reposters: list, base_output_dir: str) -> str:
    """Save reposters/retweeters profile dossiers to output/<platform>/<username>/<post_id>/reposters.json"""
    target_dir = safe_target_dir(base_output_dir, platform, username)
    post_id_clean = sanitize_path_segment(str(post_id))
    post_dir = os.path.join(target_dir, post_id_clean)
    ensure_dir(post_dir)
    file_path = os.path.join(post_dir, "reposters.json")
    
    items_dict = [item.to_dict() if hasattr(item, "to_dict") else item for item in reposters]
    _atomic_write_text(file_path, json.dumps(items_dict, indent=2, ensure_ascii=False))
    return file_path

def save_likers_json(platform: str, username: str, post_id: str, likers: list, base_output_dir: str) -> str:
    """Save likers profile dossiers to output/<platform>/<username>/<post_id>/likers.json"""
    target_dir = safe_target_dir(base_output_dir, platform, username)
    post_id_clean = sanitize_path_segment(str(post_id))
    post_dir = os.path.join(target_dir, post_id_clean)
    ensure_dir(post_dir)
    file_path = os.path.join(post_dir, "likers.json")
    
    items_dict = [item.to_dict() if hasattr(item, "to_dict") else item for item in likers]
    _atomic_write_text(file_path, json.dumps(items_dict, indent=2, ensure_ascii=False))
    return file_path

def save_stories_json(platform: str, username: str, stories: list, base_output_dir: str) -> str:
    """Save active 24h stories to data/<platform>/<username>/stories/stories.json"""
    target_dir = safe_target_dir(base_output_dir, platform, username)
    stories_dir = os.path.join(target_dir, "stories")
    ensure_dir(stories_dir)
    file_path = os.path.join(stories_dir, "stories.json")
    
    items_dict = [item.to_dict() if hasattr(item, "to_dict") else item for item in stories]
    _atomic_write_text(file_path, json.dumps(items_dict, indent=2, ensure_ascii=False))
    return file_path

def save_highlights_json(platform: str, username: str, highlights: list, base_output_dir: str) -> str:
    """Save curated story highlight albums to data/<platform>/<username>/highlights/highlights.json"""
    target_dir = safe_target_dir(base_output_dir, platform, username)
    highlights_dir = os.path.join(target_dir, "highlights")
    ensure_dir(highlights_dir)
    file_path = os.path.join(highlights_dir, "highlights.json")
    
    items_dict = [item.to_dict() if hasattr(item, "to_dict") else item for item in highlights]
    _atomic_write_text(file_path, json.dumps(items_dict, indent=2, ensure_ascii=False))
    return file_path

