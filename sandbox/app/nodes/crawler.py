"""
Stealth Crawler Node — LangGraph node for concurrent web + social media scraping.
Refactored from guest_scanner.py with advanced anti-bot evasion and
platform-specific extractors (Discord, Telegram, Reddit, YouTube, Instagram, Facebook).
All social scrapers use cookie/session-based Playwright — NO API keys required.
"""
import os
import sys
import asyncio
import base64
import json
import time
import re
from typing import Optional
import random
from urllib.parse import urlparse, urljoin
from bs4 import BeautifulSoup
import httpx


try:
    from playwright_stealth import stealth_async
except ImportError:
    stealth_async = None

try:
    from playwright.async_api import async_playwright
except ImportError:
    async_playwright = None

try:
    from crawl4ai import AsyncWebCrawler, CacheMode
except ImportError:
    AsyncWebCrawler = None
    CacheMode = None

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import config
from app.utils.stealth import (
    get_random_fingerprint, get_stealth_headers,
    get_playwright_stealth_args, STEALTH_JS,
    human_delay, human_scroll, USER_AGENTS, get_proxy_config
)
from app.utils.network_intel import gather_network_intel
from app.graph.state import PipelineState

import random
from app.utils.stealth_proxy import rotate_tor_ip, get_swarm_proxy

# Add this right after the 'import random' line near the top
TOR_PROXY_URL = "socks5://tor-proxy:9050"

# ─── Platform Detection ──────────────────────────────────────────────────────

PLATFORM_PATTERNS = {
    "discord": [r"discord\.com", r"discord\.gg", r"discordapp\.com"],
    "telegram": [r"t\.me", r"telegram\.org", r"telegram\.me"],
    "reddit": [r"reddit\.com", r"redd\.it", r"old\.reddit\.com"],
    "youtube": [r"youtube\.com", r"youtu\.be", r"yt\.be"],
    "instagram": [r"instagram\.com", r"instagr\.am"],
    "facebook": [r"facebook\.com", r"fb\.com", r"fb\.me", r"m\.facebook\.com"],
    "twitter": [r"twitter\.com", r"x\.com", r"t\.co"],
}


def detect_platform(url: str) -> str:
    """Detect which platform a URL belongs to."""
    domain = urlparse(url).netloc.lower()
    for platform, patterns in PLATFORM_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, domain):
                return platform
    return "web"


# ─── Core Stealth Browser Context ────────────────────────────────────────────

async def create_stealth_context(playwright_instance, fingerprint: Optional[dict] = None):
    """Create a Playwright browser context with full stealth configuration."""
    fp = fingerprint or get_random_fingerprint()

    browser = await playwright_instance.chromium.launch(
        headless=True,
        args=get_playwright_stealth_args(),
        proxy=get_proxy_config(config.PROXY_URL)
    )

    context = await browser.new_context(
        viewport=fp["viewport"],
        user_agent=fp["user_agent"],
        locale=fp["locale"],
        timezone_id=fp["timezone_id"],
        color_scheme="light",
        device_scale_factor=fp["device_scale_factor"],
        has_touch=False,
        java_script_enabled=True,
        bypass_csp=True,
        ignore_https_errors=True,
    )

    # Inject stealth scripts on every new page
    await context.add_init_script(STEALTH_JS)

    return browser, context

async def apply_stealth_to_page(page):
    """Apply playwright-stealth library to evasively spoof."""
    if stealth_async:
        await stealth_async(page)



# ─── Generic Web Crawler ─────────────────────────────────────────────────────

async def crawl_web(url: str, proxy_override: str = None) -> dict:
    """
    Primary web crawler using raw Playwright with strict Tor circuit isolation.
    Demoted Crawl4AI to fallback as it sometimes bypasses isolated proxies.
    """
    result_data = {
        "raw_html": "",
        "raw_markdown": "",
        "screenshot_b64": "",
        "raw_media": {"images": [], "videos": [], "audio": []},
        "crawl_metadata": {},
    }

    start = time.time()
    
    # ─── Bulletproof Proxy Logic ─────────────────────────────────────────────
    # Get a unique circuit proxy (agent_...:isolated@tor-proxy:9050)
    proxy_to_use = get_swarm_proxy()
    
    # 🕵️ Mandatory IP Guard: REFUSE to crawl if it's the India IP
    restricted_ip = getattr(config, "RESTRICTED_EGRESS_IP", os.getenv("RESTRICTED_EGRESS_IP", "")).strip()
    
    # Use socks5h for verification (h = remote DNS)
    httpx_proxy = proxy_to_use.replace("socks5://", "socks5h://")
    
    # Retry verification up to 3 times
    for v_attempt in range(3):
        try:
            async with httpx.AsyncClient(proxy=httpx_proxy, timeout=10.0) as client:
                print(f"[CRAWLER] [VERIFY] IP Verification Attempt {v_attempt+1}...")
                ip_resp = await client.get("https://api.ipify.org")
                current_ip = ip_resp.text.strip()
                print(f"[CRAWLER] [GUARD] Guard Verification: Current Agent IP is {current_ip}")
                
                if restricted_ip and current_ip == restricted_ip:
                    print(f"[CRAWLER] [LEAK] CRITICAL: India IP {restricted_ip} LEAK. Aborting.")
                    return {"crawl_metadata": {"error": "IP Leak Guard Triggered", "leaked": True}}
                
                result_data["crawl_metadata"]["outbound_ip"] = current_ip
                break
        except Exception as e:
            print(f"[CRAWLER] [WARN] IP Verification Attempt {v_attempt+1} failed: {e}")
            if v_attempt == 2:
                print(f"[CRAWLER] [ABORT] Guard Failure: Aborting to prevent leak.")
                return {"crawl_metadata": {"error": "Could not verify Tor IP", "success": False}}
            await asyncio.sleep(1)

    # Attempt 1: Raw Playwright (Best for isolation)
    try:
        async with async_playwright() as p:
            import re
            # Extract credentials for Playwright's strict format
            # Format: socks5h?://user:pass@host:port
            proxy_match = re.match(r"socks5h?://([^:]+):([^@]+)@([^:]+):(\d+)", proxy_to_use)
            
            launch_args = {
                "headless": True,
                "args": get_playwright_stealth_args()
            }
            
            if proxy_match:
                user, password, host, port = proxy_match.groups()
                # Playwright needs the server without 'h'
                launch_args["proxy"] = {
                    "server": f"socks5://{host}:{port}",
                    "username": user,
                    "password": password
                }
            else:
                launch_args["proxy"] = {"server": proxy_to_use}
            
            browser = await p.chromium.launch(**launch_args)
            custom_fp = get_random_fingerprint()
            
            context = await browser.new_context(
                viewport=custom_fp["viewport"],
                user_agent=custom_fp["user_agent"],
                locale=custom_fp["locale"],
                timezone_id=custom_fp["timezone_id"],
                color_scheme="light",
                device_scale_factor=custom_fp["device_scale_factor"],
                has_touch=False,
                java_script_enabled=True,
                bypass_csp=True,
                ignore_https_errors=True,
            )
            await context.add_init_script(STEALTH_JS)

            page = await context.new_page()
            await apply_stealth_to_page(page)

            try:
                await page.goto(url, timeout=config.CRAWL_TIMEOUT_MS, wait_until="domcontentloaded")
                await human_delay(1500, 3000)
                await human_scroll(page, steps=3)

                result_data["raw_html"] = await page.content()
                
                # Metadata extraction
                result_data["crawl_metadata"].update({
                    "method": "playwright_isolated",
                    "success": True,
                })

                if config.SCREENSHOT_ENABLED:
                    screenshot_bytes = await page.screenshot(full_page=False)
                    result_data["screenshot_b64"] = base64.b64encode(screenshot_bytes).decode()

                # Simple text extraction
                result_data["raw_markdown"] = await page.evaluate(
                    "() => document.body ? document.body.innerText : ''"
                )
                
                # Extract media URLs from HTML
                if result_data["raw_html"]:
                    result_data["raw_media"]["images"] = _extract_media_urls(
                        result_data["raw_html"], r'<img[^>]+src=["\']([^"\']+)["\']'
                    )
                    result_data["raw_media"]["videos"] = _extract_media_urls(
                        result_data["raw_html"], r'<(?:video|source)[^>]+src=["\']([^"\']+)["\']'
                    )
                
                result_data["crawl_metadata"]["duration_ms"] = int((time.time() - start) * 1000)
                return result_data
                
            finally:
                await browser.close()

    except Exception as e:
        result_data["crawl_metadata"]["playwright_error"] = str(e)
        print(f"[CRAWLER] Playwright failed, falling back to Crawl4AI: {e}")

    # Attempt 2: Crawl4AI Fallback
    try:
        async with AsyncWebCrawler(verbose=False, proxy=proxy_to_use) as crawler:
            result = await crawler.arun(
                url=url,
                cache_mode=CacheMode.BYPASS,
                magic=True,
                screenshot=config.SCREENSHOT_ENABLED,
                js_code="window.scrollTo(0, document.body.scrollHeight);",
		excluded_tags=["nav", "footer", "header", "aside", "menu", "form"],
            )

            if result.success:
                result_data["raw_html"] = result.html or ""
                result_data["raw_markdown"] = result.markdown or ""
                result_data["screenshot_b64"] = result.screenshot or ""
                result_data["crawl_metadata"].update({
                    "method": "crawl4ai_fallback",
                    "success": True,
                    "duration_ms": int((time.time() - start) * 1000)
                })
                return result_data
    except Exception as e:
        result_data["crawl_metadata"]["crawl4ai_error"] = str(e)

    result_data["crawl_metadata"]["duration_ms"] = int((time.time() - start) * 1000)
    return result_data

# ─── Discord Scraper (No API — Playwright Session) ───────────────────────────

async def crawl_discord(url: str) -> dict:
    """
    Scrape Discord channel/server content using Playwright.
    Requires DISCORD_TOKEN env var (user token from browser DevTools localStorage).
    Without token: scrapes publicly visible invite page info only.
    """
    result_data = {
        "raw_html": "",
        "raw_markdown": "",
        "screenshot_b64": "",
        "raw_media": {"images": [], "videos": [], "audio": []},
        "crawl_metadata": {"platform": "discord"},
    }
    start = time.time()

    try:
        async with async_playwright() as p:
            browser, context = await create_stealth_context(p)
            page = await context.new_page()
            await apply_stealth_to_page(page)

            # If we have a Discord token, inject it

            try:
                await page.goto(url, timeout=config.CRAWL_TIMEOUT_MS, wait_until="domcontentloaded")
                await human_delay(3000, 5000)  # Discord is heavy JS

                # Scroll to load messages
                for _ in range(5):
                    await human_scroll(page, steps=1)
                    await human_delay(800, 1500)

                result_data["raw_html"] = await page.content()

                # Extract messages
                messages = await page.evaluate("""
                    () => {
                        const msgs = document.querySelectorAll('[class*="message"]');
                        return Array.from(msgs).map(m => ({
                            author: m.querySelector('[class*="username"]')?.textContent || 'Unknown',
                            content: m.querySelector('[class*="messageContent"]')?.textContent || '',
                            timestamp: m.querySelector('time')?.getAttribute('datetime') || '',
                        })).filter(m => m.content);
                    }
                """)

                result_data["raw_markdown"] = "\n".join(
                    f"**{m['author']}** ({m['timestamp']}): {m['content']}"
                    for m in messages
                ) if messages else await page.evaluate("() => document.body.innerText")

                if config.SCREENSHOT_ENABLED:
                    screenshot_bytes = await page.screenshot(full_page=False)
                    result_data["screenshot_b64"] = base64.b64encode(screenshot_bytes).decode()

            finally:
                await browser.close()

    except Exception as e:
        result_data["crawl_metadata"]["error"] = str(e)

    result_data["crawl_metadata"]["duration_ms"] = int((time.time() - start) * 1000)
    return result_data


# ─── Telegram Scraper (No API — Playwright Public Channel) ───────────────────

async def crawl_telegram(url: str) -> dict:
    """
    Scrape Telegram public channel/group via web preview (t.me/s/ prefix).
    Uses high-speed httpx extraction first (1-2s), falling back to Playwright if needed.
    """
    result_data = {
        "raw_html": "",
        "raw_markdown": "",
        "screenshot_b64": "",
        "raw_media": {"images": [], "videos": [], "audio": []},
        "crawl_metadata": {"platform": "telegram"},
    }
    start = time.time()

    # Convert t.me/channel to t.me/s/channel for web preview
    parsed = urlparse(url)
    path = parsed.path.strip("/")
    if not path.startswith("s/"):
        target_preview_url = f"https://t.me/s/{path}"
    else:
        target_preview_url = url

    # Method 1: Fast direct HTTP extraction
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
        async with httpx.AsyncClient(headers=headers, timeout=12.0, follow_redirects=True) as client:
            resp = await client.get(target_preview_url)
            if resp.status_code == 200 and len(resp.text) > 1000:
                result_data["raw_html"] = resp.text
                soup = BeautifulSoup(resp.text, "html.parser")

                title_el = soup.select_one(".tgme_channel_info_header_title, .tgme_page_title")
                title = title_el.get_text(strip=True) if title_el else f"Telegram @{path}"

                extra_el = soup.select_one(".tgme_channel_info_counters, .tgme_page_extra")
                extra = extra_el.get_text(strip=True) if extra_el else ""

                desc_el = soup.select_one(".tgme_channel_info_description, .tgme_page_description")
                desc = desc_el.get_text(strip=True) if desc_el else ""

                avatar_el = soup.select_one(".tgme_page_photo_image img, .tgme_channel_info .tgme_page_photo_image img")
                avatar = avatar_el.get("src") if avatar_el else ""

                md_parts = [f"# Telegram: {title}\n"]
                if extra:
                    md_parts.append(f"**Handle / Info:** {extra}\n")
                if desc:
                    md_parts.append(f"**Bio / Description:** {desc}\n")

                posts = soup.select(".tgme_widget_message_wrap")
                if posts:
                    md_parts.append("\n---\n## Recent Broadcasts & Messages\n")
                    for p in posts:
                        author_el = p.select_one(".tgme_widget_message_owner_name")
                        content_el = p.select_one(".tgme_widget_message_text")
                        date_el = p.select_one(".tgme_widget_message_date time")
                        views_el = p.select_one(".tgme_widget_message_views")

                        content = content_el.get_text(strip=True) if content_el else ""
                        if not content:
                            continue
                        author = author_el.get_text(strip=True) if author_el else title
                        dt = date_el.get("datetime") if date_el else ""
                        views = views_el.get_text(strip=True) if views_el else "N/A"

                        md_parts.append(f"\n**{author}** ({dt}) [Views: {views}]\n{content}\n")

                result_data["raw_markdown"] = "".join(md_parts)
                if avatar:
                    result_data["raw_media"]["images"].append(avatar)

                result_data["crawl_metadata"]["method"] = "httpx_preview"
                result_data["crawl_metadata"]["duration_ms"] = int((time.time() - start) * 1000)
                print(f"[CRAWLER - Telegram] Fast HTTP extraction succeeded in {result_data['crawl_metadata']['duration_ms']}ms ({len(result_data['raw_markdown'])} chars)")
                return result_data
    except Exception as e:
        print(f"[CRAWLER - Telegram] Fast HTTP failed ({e}), falling back to Playwright...")

    # Method 2: Playwright fallback
    try:
        async with async_playwright() as p:
            browser, context = await create_stealth_context(p)
            page = await context.new_page()
            await apply_stealth_to_page(page)

            try:
                await page.goto(target_preview_url, timeout=15000, wait_until="domcontentloaded")
                await human_delay(1000, 2000)

                # Quick scroll to load messages
                for _ in range(3):
                    await page.evaluate("window.scrollTo(0, 0)")
                    await human_delay(400, 700)

                result_data["raw_html"] = await page.content()

                tg_data = await page.evaluate("""
                    () => {
                        const title = document.querySelector('.tgme_page_title, .tgme_channel_info_header_title')?.textContent?.trim() || '';
                        const extra = document.querySelector('.tgme_page_extra, .tgme_channel_info_counters')?.textContent?.trim() || '';
                        const desc = document.querySelector('.tgme_page_description, .tgme_channel_info_description')?.textContent?.trim() || '';
                        const avatar = document.querySelector('.tgme_page_photo_image img, .tgme_page_photo_image')?.src || '';

                        const posts = document.querySelectorAll('.tgme_widget_message_wrap');
                        const messages = Array.from(posts).map(p => ({
                            author: p.querySelector('.tgme_widget_message_owner_name')?.textContent?.trim() || '',
                            content: p.querySelector('.tgme_widget_message_text')?.textContent?.trim() || '',
                            date: p.querySelector('.tgme_widget_message_date time')?.getAttribute('datetime') || '',
                            views: p.querySelector('.tgme_widget_message_views')?.textContent?.trim() || '',
                        })).filter(m => m.content);

                        return { title, extra, desc, avatar, messages };
                    }
                """)

                md_parts = []
                if tg_data.get("title"):
                    md_parts.append(f"# Telegram: {tg_data['title']}\n")
                if tg_data.get("extra"):
                    md_parts.append(f"**Handle / Info:** {tg_data['extra']}\n")
                if tg_data.get("desc"):
                    md_parts.append(f"**Bio / Description:** {tg_data['desc']}\n")

                if tg_data.get("messages"):
                    md_parts.append("\n---\n## Recent Broadcasts & Messages\n")
                    for m in tg_data["messages"]:
                        md_parts.append(f"\n**{m['author']}** ({m['date']}) [Views: {m['views']}]\n{m['content']}\n")

                result_data["raw_markdown"] = "".join(md_parts) or await page.evaluate("() => document.body.innerText")
                if tg_data.get("avatar"):
                    result_data["raw_media"]["images"].append(tg_data["avatar"])

                if config.SCREENSHOT_ENABLED:
                    screenshot_bytes = await page.screenshot(full_page=False)
                    result_data["screenshot_b64"] = base64.b64encode(screenshot_bytes).decode()

                result_data["crawl_metadata"]["method"] = "playwright"

            finally:
                await browser.close()

    except Exception as e:
        result_data["crawl_metadata"]["error"] = str(e)

    result_data["crawl_metadata"]["duration_ms"] = int((time.time() - start) * 1000)
    return result_data


# ─── Reddit Scraper (No API — Old Reddit Playwright) ─────────────────────────

async def crawl_reddit(url: str) -> dict:
    """
    Scrape Reddit posts + comments via old.reddit.com (lighter, easier to parse).
    No API key needed — public content only.
    """
    result_data = {
        "raw_html": "",
        "raw_markdown": "",
        "screenshot_b64": "",
        "raw_media": {"images": [], "videos": [], "audio": []},
        "crawl_metadata": {"platform": "reddit"},
    }
    start = time.time()

    # Use old reddit for cleaner HTML
    url = url.replace("www.reddit.com", "old.reddit.com")
    url = url.replace("reddit.com", "old.reddit.com")

    try:
        async with async_playwright() as p:
            browser, context = await create_stealth_context(p)
            page = await context.new_page()

            try:
                await page.goto(url, timeout=config.CRAWL_TIMEOUT_MS, wait_until="domcontentloaded")
                await human_delay(1500, 3000)
                await human_scroll(page, steps=3)

                result_data["raw_html"] = await page.content()

                # Extract post content + comments
                post_data = await page.evaluate("""
                    () => {
                        // Post title
                        const title = document.querySelector('.title a.title')?.textContent || '';
                        // Post body (self-text)
                        const selftext = document.querySelector('.usertext-body .md')?.textContent || '';
                        // Comments
                        const comments = Array.from(document.querySelectorAll('.comment')).map(c => ({
                            author: c.querySelector('.author')?.textContent || '[deleted]',
                            text: c.querySelector('.usertext-body .md')?.textContent || '',
                            score: c.querySelector('.score')?.textContent || '',
                        })).filter(c => c.text);

                        return { title, selftext, comments };
                    }
                """)

                # Build markdown
                md_parts = [f"# {post_data.get('title', '')}\n"]
                if post_data.get("selftext"):
                    md_parts.append(f"\n{post_data['selftext']}\n")
                md_parts.append("\n---\n## Comments\n")
                for c in post_data.get("comments", []):
                    md_parts.append(f"\n**u/{c['author']}** ({c['score']}):\n{c['text']}\n")

                result_data["raw_markdown"] = "".join(md_parts)

                if config.SCREENSHOT_ENABLED:
                    screenshot_bytes = await page.screenshot(full_page=False)
                    result_data["screenshot_b64"] = base64.b64encode(screenshot_bytes).decode()

            finally:
                await browser.close()

    except Exception as e:
        result_data["crawl_metadata"]["error"] = str(e)

    result_data["crawl_metadata"]["duration_ms"] = int((time.time() - start) * 1000)
    return result_data


# ─── YouTube Scraper (yt-dlp — No API) ───────────────────────────────────────

async def crawl_youtube(url: str) -> dict:
    """
    Extract YouTube video metadata, comments, and transcript using yt-dlp.
    No API key required — uses public pages.
    """
    result_data = {
        "raw_html": "",
        "raw_markdown": "",
        "screenshot_b64": "",
        "raw_media": {"images": [], "videos": [url], "audio": []},
        "crawl_metadata": {"platform": "youtube"},
    }
    start = time.time()

    try:
        import subprocess

        # Extract metadata with yt-dlp
        cmd = [
            "yt-dlp", "--dump-json", "--no-download",
            "--write-comments", "--extractor-args", "youtube:max_comments=100",
            url
        ]
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)

        if stdout:
            metadata = json.loads(stdout.decode())

            # Build comprehensive markdown
            md_parts = [
                f"# {metadata.get('title', 'Unknown Title')}\n",
                f"**Channel:** {metadata.get('uploader', 'Unknown')}\n",
                f"**Upload Date:** {metadata.get('upload_date', 'Unknown')}\n",
                f"**Views:** {metadata.get('view_count', 0):,}\n",
                f"**Likes:** {metadata.get('like_count', 0):,}\n",
                f"**Duration:** {metadata.get('duration_string', 'Unknown')}\n",
                f"\n## Description\n{metadata.get('description', 'No description')}\n",
                f"\n## Tags\n{', '.join(metadata.get('tags', []))}\n",
            ]

            # Comments
            comments = metadata.get("comments", [])
            if comments:
                md_parts.append(f"\n## Comments ({len(comments)} loaded)\n")
                for c in comments[:50]:  # Limit to 50
                    md_parts.append(
                        f"\n**{c.get('author', 'Anon')}** "
                        f"(👍 {c.get('like_count', 0)}):\n{c.get('text', '')}\n"
                    )

            result_data["raw_markdown"] = "".join(md_parts)
            result_data["raw_media"]["images"] = [metadata.get("thumbnail", "")]

            # Store full metadata
            result_data["crawl_metadata"]["yt_metadata"] = {
                "title": metadata.get("title"),
                "channel": metadata.get("uploader"),
                "duration": metadata.get("duration"),
                "view_count": metadata.get("view_count"),
                "categories": metadata.get("categories", []),
            }

        # Also take a screenshot of the page
        try:
            async with async_playwright() as p:
                browser, context = await create_stealth_context(p)
                page = await context.new_page()
                await page.goto(url, timeout=15000, wait_until="domcontentloaded")
                await human_delay(2000, 3000)
                result_data["raw_html"] = await page.content()
                if config.SCREENSHOT_ENABLED:
                    ss_bytes = await page.screenshot(full_page=False)
                    result_data["screenshot_b64"] = base64.b64encode(ss_bytes).decode()
                await browser.close()
        except Exception:
            pass

    except Exception as e:
        result_data["crawl_metadata"]["error"] = str(e)

    result_data["crawl_metadata"]["duration_ms"] = int((time.time() - start) * 1000)
    return result_data


# ─── Instagram Scraper (No API — Playwright Session Cookie) ──────────────────

async def crawl_instagram(url: str) -> dict:
    """
    Scrape Instagram profile/post content using Playwright with authenticated session cookies.
    Loads sessionid and authentication cookies from the multi-persona cookie pool.
    """
    result_data = {
        "raw_html": "",
        "raw_markdown": "",
        "screenshot_b64": "",
        "raw_media": {"images": [], "videos": [], "audio": []},
        "crawl_metadata": {"platform": "instagram"},
    }
    start = time.time()

    try:
        async with async_playwright() as p:
            browser, context = await create_stealth_context(p)
            page = await context.new_page()
            await apply_stealth_to_page(page)

            # Inject session cookies from pool
            from app.scrapers.social.cookie_loader import get_instagram_playwright_cookies
            ig_cookies = get_instagram_playwright_cookies()
            if ig_cookies:
                try:
                    await context.add_cookies(ig_cookies)
                    result_data["crawl_metadata"]["authenticated"] = True
                    print(f"[CRAWLER - Instagram] Injected {len(ig_cookies)} authenticated session cookies.")
                except Exception as c_err:
                    print(f"[CRAWLER - Instagram] [WARN] Error injecting cookies: {c_err}")
            else:
                print("[CRAWLER - Instagram] [WARN] No Instagram cookies available in cookie pool.")

            try:
                await page.goto(url, timeout=config.CRAWL_TIMEOUT_MS, wait_until="domcontentloaded")
                await human_delay(2000, 3000)  # Wait for initial DOM

                # Handle account switcher ("Continue as ..."), login dialogs, cookie banners
                continue_btn = page.locator('[role="button"]:has-text("Continue"), button:has-text("Continue")').first
                if await continue_btn.is_visible(timeout=2000):
                    await continue_btn.click()
                    await human_delay(1500, 2500)

                for selector in ['[aria-label="Close"]', 'button:has-text("Not now")', 'button:has-text("Decline optional cookies")', 'button:has-text("Allow all cookies")']:
                    try:
                        btn = page.locator(selector).first
                        if await btn.is_visible(timeout=1000):
                            await btn.click()
                            await human_delay(500, 1000)
                    except Exception:
                        pass

                # If clicking Continue redirected to root or feed, navigate back to target profile
                target_path = urlparse(url).path.strip("/")
                current_path = urlparse(page.url).path.strip("/")
                if target_path and target_path != current_path:
                    print(f"[CRAWLER - Instagram] Session activated, navigating to profile target: {url}")
                    await page.goto(url, timeout=config.CRAWL_TIMEOUT_MS, wait_until="domcontentloaded")
                    await human_delay(3000, 4500)

                await human_scroll(page, steps=4)
                result_data["raw_html"] = await page.content()

                # Extract profile or post data
                content = await page.evaluate("""
                    () => {
                        // Title and Meta tags
                        const pageTitle = document.title || '';
                        const metaDesc = document.querySelector('meta[property="og:description"], meta[name="description"]')?.getAttribute('content') || '';
                        const metaImage = document.querySelector('meta[property="og:image"]')?.getAttribute('content') || '';

                        // Profile page elements
                        const headerH2 = document.querySelector('header h2, header h1')?.textContent?.trim() || '';
                        const fullName = document.querySelector('header section span span, header section h1')?.textContent?.trim() || '';
                        const bio = document.querySelector('header section div span, header section div[dir="auto"]')?.textContent?.trim() || '';
                        
                        // Header stats (Followers, Following, Posts)
                        const stats = Array.from(document.querySelectorAll('header section ul li')).map(li => li.textContent.trim()).join(' | ');

                        // Posts grid and images
                        const postArticles = document.querySelectorAll('article a[href*="/p/"] img, main a[href*="/p/"] img, article img');
                        const imageUrls = Array.from(postArticles).map(img => img.src).filter(Boolean);
                        const postLinks = Array.from(document.querySelectorAll('article a[href*="/p/"]')).map(a => a.href);

                        // Post page elements (if single post URL)
                        const caption = document.querySelector('h1[dir="auto"], div[role="button"] span')?.textContent?.trim() || '';
                        const likes = document.querySelector('section span span, a[href*="liked_by"]')?.textContent?.trim() || '';
                        const comments = Array.from(document.querySelectorAll('ul ul span')).map(el => el.textContent?.trim()).filter(Boolean);

                        return {
                            pageTitle, metaDesc, metaImage, headerH2, fullName, bio, stats,
                            imageUrls: Array.from(new Set(imageUrls)), postLinks: Array.from(new Set(postLinks)),
                            caption, likes, comments: comments.slice(0, 50)
                        };
                    }
                """)

                md_parts = []
                title_name = content.get("fullName") or content.get("headerH2") or content.get("pageTitle", "")
                if title_name:
                    md_parts.append(f"# Instagram Profile: {title_name}\n")
                if content.get("metaDesc"):
                    md_parts.append(f"**Overview:** {content['metaDesc']}\n")
                if content.get("stats"):
                    md_parts.append(f"**Metrics:** {content['stats']}\n")
                if content.get("bio"):
                    md_parts.append(f"**Biography:**\n{content['bio']}\n")
                if content.get("caption"):
                    md_parts.append(f"\n## Post Content\n{content['caption']}\n")
                if content.get("likes"):
                    md_parts.append(f"**Likes:** {content['likes']}\n")
                if content.get("comments"):
                    md_parts.append("\n## Top Comments\n")
                    for c in content["comments"][:25]:
                        md_parts.append(f"- {c}\n")
                if content.get("postLinks"):
                    md_parts.append(f"\n## Recent Posts ({len(content['postLinks'])} links)\n")
                    for pl in content["postLinks"][:15]:
                        md_parts.append(f"- {pl}\n")

                result_data["raw_markdown"] = "".join(md_parts) or await page.evaluate(
                    "() => document.body.innerText"
                )

                images = list(content.get("imageUrls", []))
                if content.get("metaImage") and content["metaImage"] not in images:
                    images.insert(0, content["metaImage"])
                result_data["raw_media"]["images"] = images

                if config.SCREENSHOT_ENABLED:
                    screenshot_bytes = await page.screenshot(full_page=False)
                    result_data["screenshot_b64"] = base64.b64encode(screenshot_bytes).decode()

            finally:
                await browser.close()

    except Exception as e:
        result_data["crawl_metadata"]["playwright_error"] = str(e)

    # ─── Authenticated REST Fallback ──────────────────────────────────────────
    # If Playwright yielded limited content or faced a login wall, query Instagram web API with cookies
    if not result_data["raw_markdown"] or "Login • Instagram" in result_data["raw_markdown"] or len(result_data["raw_markdown"].strip()) < 50:
        try:
            from app.scrapers.social.authenticated_fleet import instagram_scraper
            profile = await instagram_scraper.get_user_profile(url)
            if profile:
                md_parts = [
                    f"# Instagram Profile: {profile.get('full_name') or profile.get('username')}\n",
                    f"**Username:** @{profile.get('username')}\n",
                    f"**Bio:** {profile.get('biography', '')}\n",
                    f"**Followers:** {profile.get('edge_followed_by', {}).get('count', 0):,} | **Following:** {profile.get('edge_follow', {}).get('count', 0):,}\n",
                    f"**External URL:** {profile.get('external_url') or 'None'}\n",
                    f"**Is Private:** {profile.get('is_private', False)}\n",
                ]
                edges = profile.get("edge_owner_to_timeline_media", {}).get("edges", [])
                if edges:
                    md_parts.append(f"\n---\n## Recent Timeline Posts ({len(edges)} items)\n")
                    for edge in edges[:15]:
                        node = edge.get("node", {})
                        captions = node.get("edge_media_to_caption", {}).get("edges", [])
                        caption = captions[0].get("node", {}).get("text", "") if captions else ""
                        likes = node.get("edge_liked_by", {}).get("count", 0)
                        comments = node.get("edge_media_to_comment", {}).get("count", 0)
                        shortcode = node.get("shortcode", "")
                        md_parts.append(f"\n### Post (Likes: {likes:,} | Comments: {comments:,})\n{caption}\n")
                        if shortcode:
                            md_parts.append(f"Post URL: https://www.instagram.com/p/{shortcode}/\n")
                        disp = node.get("display_url")
                        if disp and disp not in result_data["raw_media"]["images"]:
                            result_data["raw_media"]["images"].append(disp)

                pic = profile.get("profile_pic_url_hd") or profile.get("profile_pic_url")
                if pic and pic not in result_data["raw_media"]["images"]:
                    result_data["raw_media"]["images"].insert(0, pic)

                result_data["raw_markdown"] = "".join(md_parts)
                result_data["crawl_metadata"]["method"] = "authenticated_rest_api"
                result_data["crawl_metadata"]["authenticated"] = True
                print(f"[CRAWLER - Instagram] Authenticated REST API fetched profile @{profile.get('username')}")
        except Exception as rest_err:
            result_data["crawl_metadata"]["rest_fallback_error"] = str(rest_err)

    result_data["crawl_metadata"]["duration_ms"] = int((time.time() - start) * 1000)
    return result_data


# ─── X / Twitter Scraper (Playwright Authenticated Fleet) ────────────────────

async def crawl_twitter(url: str) -> dict:
    """
    Scrape X / Twitter profile or tweet timeline using Playwright with session cookies.
    Bypasses anti-bot login prompts using authenticated session rotation.
    """
    result_data = {
        "raw_html": "",
        "raw_markdown": "",
        "screenshot_b64": "",
        "raw_media": {"images": [], "videos": [], "audio": []},
        "crawl_metadata": {"platform": "twitter"},
    }
    start = time.time()

    # Standardize URL
    target_url = url.replace("twitter.com", "x.com")

    try:
        async with async_playwright() as p:
            browser, context = await create_stealth_context(p)
            page = await context.new_page()
            await apply_stealth_to_page(page)

            # Inject Twitter/X cookies for both .x.com and .twitter.com
            from app.scrapers.social.cookie_loader import get_twitter_playwright_cookies
            x_cookies = get_twitter_playwright_cookies()
            if x_cookies:
                extra_cookies = []
                for c in x_cookies:
                    c_copy = dict(c)
                    dom = c_copy.get("domain", "")
                    if "x.com" in dom:
                        c_copy["domain"] = dom.replace("x.com", "twitter.com")
                        extra_cookies.append(c_copy)
                    elif "twitter.com" in dom:
                        c_copy["domain"] = dom.replace("twitter.com", "x.com")
                        extra_cookies.append(c_copy)
                try:
                    await context.add_cookies(x_cookies + extra_cookies)
                    result_data["crawl_metadata"]["authenticated"] = True
                    print(f"[CRAWLER - X/Twitter] Injected {len(x_cookies)} authenticated session cookies.")
                except Exception as c_err:
                    print(f"[CRAWLER - X/Twitter] [WARN] Cookie injection error: {c_err}")
            else:
                print("[CRAWLER - X/Twitter] [WARN] No Twitter/X cookies available in cookie pool.")

            try:
                await page.goto(target_url, timeout=config.CRAWL_TIMEOUT_MS, wait_until="domcontentloaded")
                await human_delay(3000, 5000)

                # Dismiss login popups or overlays if any
                try:
                    for selector in ['[aria-label="Close"]', '[data-testid="app-bar-close"]', 'button:has-text("Not now")']:
                        btn = page.locator(selector).first
                        if await btn.is_visible(timeout=1500):
                            await btn.click()
                            await human_delay(500, 800)
                except Exception:
                    pass

                await human_scroll(page, steps=4)
                result_data["raw_html"] = await page.content()

                # Extract Twitter profile or tweets
                content = await page.evaluate("""
                    () => {
                        const userNameEl = document.querySelector('[data-testid="UserName"]');
                        const fullName = userNameEl?.querySelector('span')?.textContent?.trim() || '';
                        const handle = Array.from(userNameEl?.querySelectorAll('span') || [])
                            .map(s => s.textContent.trim())
                            .find(t => t.startsWith('@')) || '';

                        const bio = document.querySelector('[data-testid="UserDescription"]')?.textContent?.trim() || '';
                        const headerItems = document.querySelector('[data-testid="UserProfileHeader_Items"]')?.textContent?.trim() || '';

                        const following = document.querySelector('a[href*="/following"]')?.textContent?.trim() || '';
                        const followers = document.querySelector('a[href*="/verified_followers"], a[href*="/followers"]')?.textContent?.trim() || '';
                        const avatarImg = document.querySelector('img[src*="profile_images"]')?.src || '';

                        const tweetArticles = document.querySelectorAll('article[data-testid="tweet"]');
                        const tweets = Array.from(tweetArticles).slice(0, 20).map(art => {
                            const text = art.querySelector('[data-testid="tweetText"]')?.textContent?.trim() || '';
                            const timeEl = art.querySelector('time');
                            const time = timeEl?.getAttribute('datetime') || timeEl?.textContent || '';
                            const tweetLink = art.querySelector('a[href*="/status/"]')?.href || '';
                            const photos = Array.from(art.querySelectorAll('[data-testid="tweetPhoto"] img')).map(img => img.src).filter(Boolean);
                            const replyCount = art.querySelector('[data-testid="reply"]')?.textContent?.trim() || '0';
                            const retweetCount = art.querySelector('[data-testid="retweet"]')?.textContent?.trim() || '0';
                            const likeCount = art.querySelector('[data-testid="like"]')?.textContent?.trim() || '0';
                            return { text, time, tweetLink, photos, replyCount, retweetCount, likeCount };
                        }).filter(t => t.text || t.photos.length > 0);

                        return { fullName, handle, bio, headerItems, following, followers, avatarImg, tweets };
                    }
                """)

                md_parts = []
                name_display = content.get("fullName") or content.get("handle") or "X Profile"
                md_parts.append(f"# {name_display} {content.get('handle', '')}\n")
                if content.get("bio"):
                    md_parts.append(f"**Biography:** {content['bio']}\n")
                if content.get("followers") or content.get("following"):
                    md_parts.append(f"**Metrics:** {content.get('followers', '')} | {content.get('following', '')}\n")
                if content.get("headerItems"):
                    md_parts.append(f"**Location / Details:** {content['headerItems']}\n")

                if content.get("tweets"):
                    md_parts.append("\n---\n## Recent Tweets & Timeline\n")
                    for tw in content["tweets"]:
                        md_parts.append(f"\n### Post ({tw.get('time', 'recent')})\n{tw.get('text', '')}\n")
                        md_parts.append(f"*(Replies: {tw.get('replyCount', 0)} | Reposts: {tw.get('retweetCount', 0)} | Likes: {tw.get('likeCount', 0)})*\n")
                        if tw.get("tweetLink"):
                            md_parts.append(f"Link: {tw['tweetLink']}\n")

                result_data["raw_markdown"] = "".join(md_parts) or await page.evaluate("() => document.body.innerText")

                images = []
                if content.get("avatarImg"):
                    images.append(content["avatarImg"])
                for tw in content.get("tweets", []):
                    images.extend(tw.get("photos", []))
                result_data["raw_media"]["images"] = images

                if config.SCREENSHOT_ENABLED:
                    screenshot_bytes = await page.screenshot(full_page=False)
                    result_data["screenshot_b64"] = base64.b64encode(screenshot_bytes).decode()

            finally:
                await browser.close()

    except Exception as e:
        result_data["crawl_metadata"]["error"] = str(e)

    result_data["crawl_metadata"]["duration_ms"] = int((time.time() - start) * 1000)
    return result_data


# ─── Facebook Scraper (No API — Playwright Session Cookie) ───────────────────

async def crawl_facebook(url: str) -> dict:
    """
    Scrape Facebook page/post/group content using Playwright with session cookies.
    Requires FACEBOOK_C_USER and FACEBOOK_XS env vars or session cookies for authenticated access.
    Without cookies: very limited public content only.
    """
    result_data = {
        "raw_html": "",
        "raw_markdown": "",
        "screenshot_b64": "",
        "raw_media": {"images": [], "videos": [], "audio": []},
        "crawl_metadata": {"platform": "facebook"},
    }
    start = time.time()

    # Use mobile facebook for lighter pages
    url = url.replace("www.facebook.com", "m.facebook.com")
    url = url.replace("facebook.com", "m.facebook.com")
    url = url.replace("m.m.facebook.com", "m.facebook.com")  # fix double replace

    try:
        async with async_playwright() as p:
            browser, context = await create_stealth_context(p)
            page = await context.new_page()
            await apply_stealth_to_page(page)

            # Inject session cookies from pool
            from app.scrapers.social.cookie_loader import get_facebook_playwright_cookies
            fb_cookies = get_facebook_playwright_cookies()
            if fb_cookies:
                try:
                    await context.add_cookies(fb_cookies)
                    result_data["crawl_metadata"]["authenticated"] = True
                    print(f"[CRAWLER - Facebook] Injected {len(fb_cookies)} authenticated session cookies.")
                except Exception as c_err:
                    print(f"[CRAWLER - Facebook] [WARN] Error injecting cookies: {c_err}")

            try:
                await page.goto(url, timeout=config.CRAWL_TIMEOUT_MS, wait_until="domcontentloaded")
                await human_delay(3000, 5000)

                # Dismiss cookie/login banners
                try:
                    for selector in ['[data-cookiebanner="accept_button"]', '[aria-label="Close"]']:
                        btn = page.locator(selector).first
                        if await btn.is_visible(timeout=1500):
                            await btn.click()
                            await human_delay(500, 800)
                except Exception:
                    pass

                await human_scroll(page, steps=5)
                result_data["raw_html"] = await page.content()

                # Extract post content
                result_data["raw_markdown"] = await page.evaluate("""
                    () => {
                        const posts = document.querySelectorAll('[data-ft], .story_body_container, article');
                        if (posts.length > 0) {
                            return Array.from(posts).map(p => p.innerText).join('\\n\\n---\\n\\n');
                        }
                        return document.body.innerText;
                    }
                """)

                if config.SCREENSHOT_ENABLED:
                    screenshot_bytes = await page.screenshot(full_page=False)
                    result_data["screenshot_b64"] = base64.b64encode(screenshot_bytes).decode()

            finally:
                await browser.close()

    except Exception as e:
        result_data["crawl_metadata"]["error"] = str(e)

    result_data["crawl_metadata"]["duration_ms"] = int((time.time() - start) * 1000)
    return result_data


# ─── Utility Functions ───────────────────────────────────────────────────────

def _extract_media_urls(html_content: str, pattern: str) -> list[str]:
    """Extract media URLs from HTML using regex pattern."""
    try:
        matches = re.findall(pattern, html_content, re.IGNORECASE)
        return [m for m in matches if m.startswith(("http", "//", "/"))][:50]
    except Exception:
        return []


# ─── Platform Router ─────────────────────────────────────────────────────────

PLATFORM_CRAWLERS = {
    "web": crawl_web,
    "discord": crawl_discord,
    "telegram": crawl_telegram,
    "reddit": crawl_reddit,
    "youtube": crawl_youtube,
    "instagram": crawl_instagram,
    "facebook": crawl_facebook,
    "twitter": crawl_twitter,
}


# ─── LangGraph Node Function ─────────────────────────────────────────────────

async def crawler_node(state: PipelineState) -> dict:
    """
    LangGraph node: Crawl the target URL using the appropriate platform scraper.
    Runs network intel gathering concurrently with crawling.
    """
    url = state.get("current_url", "")
    if not url:
        return {"errors": ["No URL provided to crawler node"]}

    platform = detect_platform(url)
    crawl_fn = PLATFORM_CRAWLERS.get(platform, crawl_web)

    print(f"[Crawler] Platform: {platform} | URL: {url}")

    start = time.time()
    
    # ─── Proxy Swarm Override ────────────────────────────────────────────────
    # Ensure every parallel task gets a UNIQUE Tor IP circuit
    # Use a hash of the URL to keep the circuit stable for this specific page, 
    # but unique compared to others in the same swarm.
    circuit_id = f"swarm_{hash(url) % 10000}"
    swarm_proxy = get_swarm_proxy(circuit_id)
    print(f"[Crawler] [CIRCUIT] Assigning unique circuit: {circuit_id}")

    # Run crawling + network intel concurrently
    loop = asyncio.get_running_loop()

    try:
        # Pass the override if it exists
        crawl_coro = crawl_fn(url, proxy_override=swarm_proxy) if platform == "web" else crawl_fn(url)
        
        net_future = loop.run_in_executor(None, gather_network_intel, url)

        crawl_result, network_data = await asyncio.gather(crawl_coro, net_future)

        # ─── Spidering Link Extraction ──────────────────────────────────────────
        child_urls = []
        raw_html = crawl_result.get("raw_html", "")
        if raw_html:
            soup = BeautifulSoup(raw_html, "html.parser")
            base_parse = urlparse(url)
            base_domain = base_parse.netloc

            for a_tag in soup.find_all("a", href=True):
                href = a_tag["href"]
                abs_url = urljoin(url, href).split("#")[0]  # Standardize and strip fragments
                parsed = urlparse(abs_url)

                if parsed.scheme not in ("http", "https"):
                    continue

                if config.DOMAIN_RESTRICT and parsed.netloc != base_domain:
                    continue

                child_urls.append(abs_url)
                
        # Deduplicate locally
        child_urls = list(set(child_urls))

        duration_ms = int((time.time() - start) * 1000)

        # Retrieve state fields to update appropriately
        visited_urls = state.get("visited_urls", [])
        if url not in visited_urls:
            visited_urls.append(url)
            
        # Recursive trace mappings
        current_depth = state.get("current_depth", 0)
        spider_tree = state.get("spider_tree", {}).copy()
        if child_urls:
            spider_tree[url] = child_urls
            
        max_depth = max(state.get("max_depth_reached", 0), current_depth)

        return {
            "platform_type": platform,
            "raw_html": raw_html,
            "raw_markdown": crawl_result.get("raw_markdown", ""),
            "screenshot_b64": crawl_result.get("screenshot_b64", ""),
            "raw_media": crawl_result.get("raw_media", {}),
            "crawl_metadata": crawl_result.get("crawl_metadata", {}),
            "network_intel": network_data,
            "child_urls": child_urls,
            "visited_urls": visited_urls,
            "spider_tree": spider_tree,
            "max_depth_reached": max_depth,
            "current_depth": current_depth,
            "processing_times": {"crawler": duration_ms},
            "logs": [{
                "node": "crawler",
                "status": "completed",
                "platform": platform,
                "duration_ms": duration_ms,
                "message": f"Verified Tor IP: {crawl_result.get('crawl_metadata', {}).get('outbound_ip', 'Unknown')}"
            }],
        }

    except Exception as e:
        return {
            "platform_type": platform,
            "errors": [f"Crawler error: {str(e)}"],
            "logs": [{"node": "crawler", "status": "failed", "error": str(e)}],
        }
