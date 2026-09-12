"""
Trinetra // Unified Social Cookie & Session Credential Manager.
Discovers and loads session credentials for Instagram, Twitter/X, Facebook,
and Reddit from:
1. Multi-persona directories in `Cookies/{Persona}/` (e.g. Aamanankit, Jaaman, Khaaman, etc.)
2. Dedicated platform directories in `cookies/{platform}/`
3. Environment variables (.env):
   - Instagram: INSTAGRAM_SESSION_ID
   - Twitter/X: TWITTER_AUTH_TOKEN, TWITTER_CT0
   - Facebook: FACEBOOK_C_USER, FACEBOOK_XS

Supports multi-account fleet pooling and round-robin session rotation.
"""
import itertools
import logging
import os
from pathlib import Path
from typing import Dict, List, Optional, Any

logger = logging.getLogger("trinetra.cookies")

# Candidate base directories
CANDIDATE_DIRS = [
    Path("C:/Users/mrudu/Desktop/sandbox/Cookies"),
    Path("C:/Users/mrudu/Desktop/sandbox/sandbox/Cookies"),
    Path("C:/Users/mrudu/Desktop/sandbox/sandbox/cookies"),
    Path("C:/Users/mrudu/Desktop/sandbox/cookies"),
    Path(__file__).resolve().parent.parent.parent.parent / "Cookies",
    Path(__file__).resolve().parent.parent.parent.parent.parent / "Cookies",
    Path(__file__).resolve().parent.parent.parent.parent / "cookies",
    Path(__file__).resolve().parent.parent.parent.parent.parent / "cookies",
    Path("Cookies").resolve(),
    Path("cookies").resolve(),
]


def parse_netscape_file(file_path: Path) -> Dict[str, str]:
    """Parse Netscape/Mozilla format cookies.txt into a key-value dictionary."""
    cookies: Dict[str, str] = {}
    if not file_path.exists():
        return cookies

    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line or (line.startswith("#") and not line.startswith("#HttpOnly_")):
                    continue
                if line.startswith("#HttpOnly_"):
                    line = line[len("#HttpOnly_"):]
                parts = line.split("\t")
                if len(parts) >= 7:
                    name = parts[5].strip()
                    val = parts[6].strip()
                    if name:
                        cookies[name] = val
    except Exception as exc:
        logger.debug(f"Error reading cookie file {file_path}: {exc}")

    return cookies


def parse_netscape_to_playwright(file_path: Path) -> List[Dict[str, Any]]:
    """Parse Netscape format cookies into Playwright-compatible cookie dictionaries."""
    playwright_cookies: List[Dict[str, Any]] = []
    if not file_path.exists():
        return playwright_cookies

    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line or (line.startswith("#") and not line.startswith("#HttpOnly_")):
                    continue
                http_only = False
                if line.startswith("#HttpOnly_"):
                    http_only = True
                    line = line[len("#HttpOnly_"):]
                parts = line.split("\t")
                if len(parts) >= 7:
                    domain = parts[0].strip()
                    path = parts[2].strip() or "/"
                    secure = parts[3].strip().upper() == "TRUE"
                    try:
                        expires = float(parts[4].strip())
                    except Exception:
                        expires = -1

                    name = parts[5].strip()
                    val = parts[6].strip()

                    if name:
                        cookie_entry: Dict[str, Any] = {
                            "name": name,
                            "value": val,
                            "domain": domain,
                            "path": path,
                            "secure": secure,
                            "httpOnly": http_only,
                        }
                        if expires > 0:
                            cookie_entry["expires"] = expires
                        playwright_cookies.append(cookie_entry)
    except Exception as exc:
        logger.debug(f"Error parsing Playwright cookies from {file_path}: {exc}")

    return playwright_cookies


def _find_all_cookie_files(pattern: str) -> List[Path]:
    """Search for cookie files matching a glob pattern across all candidate directories."""
    found: List[Path] = []
    seen = set()
    for base in CANDIDATE_DIRS:
        if base.exists():
            for p in base.glob(pattern):
                if p.is_file() and p.resolve() not in seen:
                    seen.add(p.resolve())
                    found.append(p)
    return found


def get_all_instagram_sessions() -> List[Dict[str, str]]:
    """Retrieve all available Instagram session cookie dictionaries."""
    sessions: List[Dict[str, str]] = []
    files = _find_all_cookie_files("**/*_ig.txt") + _find_all_cookie_files("**/instagram/*.txt")
    for f in files:
        parsed = parse_netscape_file(f)
        if "sessionid" in parsed:
            sessions.append(parsed)

    # Fallback to environment variable
    sid = os.getenv("INSTAGRAM_SESSION_ID", "").strip()
    if sid and not any(s.get("sessionid") == sid for s in sessions):
        sessions.append({"sessionid": sid})

    return sessions


def get_all_instagram_playwright_sessions() -> List[List[Dict[str, Any]]]:
    """Retrieve all available Instagram Playwright cookie lists."""
    session_lists: List[List[Dict[str, Any]]] = []
    files = _find_all_cookie_files("**/*_ig.txt") + _find_all_cookie_files("**/instagram/*.txt")
    for f in files:
        cookies = parse_netscape_to_playwright(f)
        if any(c.get("name") == "sessionid" for c in cookies):
            session_lists.append(cookies)

    # Fallback env
    sid = os.getenv("INSTAGRAM_SESSION_ID", "").strip()
    if sid and not session_lists:
        session_lists.append([
            {"name": "sessionid", "value": sid, "domain": ".instagram.com", "path": "/", "secure": True}
        ])

    return session_lists


def get_all_twitter_sessions() -> List[Dict[str, str]]:
    """Retrieve all available Twitter/X session cookie dictionaries."""
    sessions: List[Dict[str, str]] = []
    files = _find_all_cookie_files("**/*_x.txt") + _find_all_cookie_files("**/x/*.txt")
    for f in files:
        parsed = parse_netscape_file(f)
        if "auth_token" in parsed:
            sessions.append(parsed)

    auth_token = os.getenv("TWITTER_AUTH_TOKEN", "").strip()
    ct0 = os.getenv("TWITTER_CT0", "").strip()
    if auth_token and not any(s.get("auth_token") == auth_token for s in sessions):
        s = {"auth_token": auth_token}
        if ct0:
            s["ct0"] = ct0
        sessions.append(s)

    return sessions


def get_all_twitter_playwright_sessions() -> List[List[Dict[str, Any]]]:
    """Retrieve all available Twitter/X Playwright cookie lists."""
    session_lists: List[List[Dict[str, Any]]] = []
    files = _find_all_cookie_files("**/*_x.txt") + _find_all_cookie_files("**/x/*.txt")
    for f in files:
        cookies = parse_netscape_to_playwright(f)
        if any(c.get("name") == "auth_token" for c in cookies):
            session_lists.append(cookies)

    # Fallback env
    auth_token = os.getenv("TWITTER_AUTH_TOKEN", "").strip()
    ct0 = os.getenv("TWITTER_CT0", "").strip()
    if auth_token and not session_lists:
        env_cookies = [
            {"name": "auth_token", "value": auth_token, "domain": ".x.com", "path": "/", "secure": True}
        ]
        if ct0:
            env_cookies.append({"name": "ct0", "value": ct0, "domain": ".x.com", "path": "/", "secure": True})
        session_lists.append(env_cookies)

    return session_lists


def get_all_facebook_sessions() -> List[Dict[str, str]]:
    """Retrieve all available Facebook session cookie dictionaries."""
    sessions: List[Dict[str, str]] = []
    files = _find_all_cookie_files("**/*_fb.txt") + _find_all_cookie_files("**/facebook/*.txt")
    for f in files:
        parsed = parse_netscape_file(f)
        if "c_user" in parsed:
            sessions.append(parsed)

    c_user = os.getenv("FACEBOOK_C_USER", "").strip()
    xs = os.getenv("FACEBOOK_XS", "").strip()
    if c_user and not any(s.get("c_user") == c_user for s in sessions):
        s = {"c_user": c_user}
        if xs:
            s["xs"] = xs
        sessions.append(s)

    return sessions


def get_all_facebook_playwright_sessions() -> List[List[Dict[str, Any]]]:
    """Retrieve all available Facebook Playwright cookie lists."""
    session_lists: List[List[Dict[str, Any]]] = []
    files = _find_all_cookie_files("**/*_fb.txt") + _find_all_cookie_files("**/facebook/*.txt")
    for f in files:
        cookies = parse_netscape_to_playwright(f)
        if any(c.get("name") == "c_user" for c in cookies):
            session_lists.append(cookies)

    c_user = os.getenv("FACEBOOK_C_USER", "").strip()
    xs = os.getenv("FACEBOOK_XS", "").strip()
    if c_user and not session_lists:
        env_cookies = [
            {"name": "c_user", "value": c_user, "domain": ".facebook.com", "path": "/", "secure": True}
        ]
        if xs:
            env_cookies.append({"name": "xs", "value": xs, "domain": ".facebook.com", "path": "/", "secure": True})
        session_lists.append(env_cookies)

    return session_lists


def get_all_reddit_sessions() -> List[Dict[str, str]]:
    """Retrieve all available Reddit session cookie dictionaries."""
    sessions: List[Dict[str, str]] = []
    files = _find_all_cookie_files("**/*_red.txt") + _find_all_cookie_files("**/reddit/*.txt")
    for f in files:
        parsed = parse_netscape_file(f)
        if "reddit_session" in parsed:
            sessions.append(parsed)
    return sessions


# Session iterators for round-robin rotation
_ig_iter = None
_x_iter = None
_fb_iter = None
_ig_pw_iter = None
_x_pw_iter = None
_fb_pw_iter = None


def get_instagram_cookies() -> Dict[str, str]:
    """Get the next Instagram session from the pool with automatic rotation."""
    global _ig_iter
    sessions = get_all_instagram_sessions()
    if not sessions:
        return {}
    if _ig_iter is None:
        _ig_iter = itertools.cycle(sessions)
    return next(_ig_iter)


def get_instagram_playwright_cookies() -> List[Dict[str, Any]]:
    """Get the next Instagram Playwright cookie list from the pool with rotation."""
    global _ig_pw_iter
    sessions = get_all_instagram_playwright_sessions()
    if not sessions:
        return []
    if _ig_pw_iter is None:
        _ig_pw_iter = itertools.cycle(sessions)
    return next(_ig_pw_iter)


def get_twitter_cookies() -> Dict[str, str]:
    """Get the next Twitter/X session from the pool with automatic rotation."""
    global _x_iter
    sessions = get_all_twitter_sessions()
    if not sessions:
        return {}
    if _x_iter is None:
        _x_iter = itertools.cycle(sessions)
    return next(_x_iter)


def get_twitter_playwright_cookies() -> List[Dict[str, Any]]:
    """Get the next Twitter/X Playwright cookie list from the pool with rotation."""
    global _x_pw_iter
    sessions = get_all_twitter_playwright_sessions()
    if not sessions:
        return []
    if _x_pw_iter is None:
        _x_pw_iter = itertools.cycle(sessions)
    return next(_x_pw_iter)


def get_facebook_cookies() -> Dict[str, str]:
    """Get the next Facebook session from the pool with automatic rotation."""
    global _fb_iter
    sessions = get_all_facebook_sessions()
    if not sessions:
        return {}
    if _fb_iter is None:
        _fb_iter = itertools.cycle(sessions)
    return next(_fb_iter)


def get_facebook_playwright_cookies() -> List[Dict[str, Any]]:
    """Get the next Facebook Playwright cookie list from the pool with rotation."""
    global _fb_pw_iter
    sessions = get_all_facebook_playwright_sessions()
    if not sessions:
        return []
    if _fb_pw_iter is None:
        _fb_pw_iter = itertools.cycle(sessions)
    return next(_fb_pw_iter)

