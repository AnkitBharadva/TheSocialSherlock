import os
import uuid
import html
import asyncio
import ipaddress
import socket
import httpx
import aiofiles
import mimetypes
import logging
from urllib.parse import urlparse, parse_qs

logger = logging.getLogger("social_scraper.media")

SAFE_MEDIA_EXTENSIONS = {"jpg", "jpeg", "png", "webp", "gif", "mp4", "webm", "m4v", "mov", "avif"}

def is_safe_media_url(url: str) -> bool:
    """Validate that a URL uses http/https and does not resolve to private/internal/cloud metadata IP ranges (IPv4 & IPv6)."""
    if not url or not isinstance(url, str):
        return False
    try:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            return False
        hostname = parsed.hostname
        if not hostname:
            return False
            
        hostname_clean = hostname.lower().strip("[]")
        
        # Block known local and cloud metadata identifiers
        if hostname_clean in ("localhost", "127.0.0.1", "::1", "0.0.0.0", "metadata.google.internal", "instance-data"):
            return False

        # Attempt dual-stack DNS resolution across IPv4 and IPv6
        try:
            addr_info = socket.getaddrinfo(hostname_clean, None, socket.AF_UNSPEC, socket.SOCK_STREAM)
        except (socket.gaierror, socket.herror, ValueError):
            return False  # Fail-closed: if address cannot be resolved, reject it
            
        if not addr_info:
            return False

        for family, _, _, _, sockaddr in addr_info:
            ip_str = sockaddr[0]
            try:
                ip = ipaddress.ip_address(ip_str)
                if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified:
                    return False
            except ValueError:
                return False
                
        return True
    except Exception:
        return False

async def download_file(url: str, dest_path: str, proxy: str = None) -> bool:
    """Download a file from a URL to a destination path asynchronously with robust retry logic."""
    if not url:
        logger.debug(f"Skipping download to {dest_path}: URL is None")
        return False
        
    clean_url = html.unescape(url)
    if not is_safe_media_url(clean_url):
        logger.warning(f"Rejecting unsafe or private media URL: {clean_url}")
        return False
        
    parent = os.path.dirname(dest_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    temp_path = f"{dest_path}.{uuid.uuid4().hex[:8]}.tmp"
    
    # Determine appropriate Referer based on domain
    url_lower = clean_url.lower()
    if "twimg.com" in url_lower or "x.com" in url_lower or "twitter.com" in url_lower:
        referer = "https://x.com/"
    elif "instagram.com" in url_lower or "cdninstagram.com" in url_lower:
        referer = "https://www.instagram.com/"
    elif "telegram" in url_lower or "t.me" in url_lower:
        referer = "https://t.me/"
    elif "redd.it" in url_lower or "reddit" in url_lower:
        referer = "https://www.reddit.com/"
    else:
        referer = "https://www.facebook.com/"

    is_video = any(ext in url_lower for ext in (".mp4", ".m4v", ".webm", "dash"))
    dl_timeout = 180.0 if is_video else 60.0

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Referer": referer,
        "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,video/*,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9"
    }
    
    max_retries = 5
    backoff_delays = [2, 5, 8, 12, 16]
    
    for attempt in range(1, max_retries + 1):
        transport = httpx.AsyncHTTPTransport(proxy=proxy, retries=1) if proxy else httpx.AsyncHTTPTransport(retries=1)
        mounts = {"all://": transport}
        limits = httpx.Limits(max_keepalive_connections=5, max_connections=10)
        try:
            async with httpx.AsyncClient(headers=headers, limits=limits, mounts=mounts, timeout=dl_timeout, follow_redirects=True) as client:
                async with client.stream("GET", clean_url) as response:
                    if response.status_code in (404, 410):
                        logger.error(f"Media not found: {clean_url} (HTTP {response.status_code})")
                        return False
                    elif response.status_code in (401, 403):
                        logger.warning(f"Media access denied: {clean_url} (HTTP {response.status_code}) - skipping retries")
                        return False
                    elif 400 <= response.status_code < 500:
                        logger.warning(f"Media client error: {clean_url} (HTTP {response.status_code}) - skipping retries")
                        return False
                    elif response.status_code not in (200, 206):
                        raise httpx.HTTPStatusError(f"HTTP {response.status_code}", request=response.request, response=response)
                    
                    content_length = response.headers.get("content-length")
                    expected_bytes = int(content_length) if content_length and content_length.isdigit() else None
                    received_bytes = 0
                    
                    async with aiofiles.open(temp_path, "wb") as f:
                        async for chunk in response.aiter_bytes(chunk_size=65536):
                            await f.write(chunk)
                            received_bytes += len(chunk)
                            
                    if received_bytes == 0:
                        raise httpx.RemoteProtocolError(f"Received 0 bytes from {clean_url}")
                    if expected_bytes and received_bytes < expected_bytes:
                        raise httpx.RemoteProtocolError(f"Incomplete download: received {received_bytes} bytes, expected {expected_bytes}")
                        
            if os.path.exists(temp_path):
                if os.path.exists(dest_path):
                    try:
                        os.remove(dest_path)
                    except Exception:
                        pass
                os.replace(temp_path, dest_path)
            logger.info(f"Successfully downloaded {clean_url} -> {dest_path}")
            return True
        except Exception as e:
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except Exception:
                    pass
            if isinstance(e, httpx.HTTPStatusError) and 400 <= e.response.status_code < 500:
                logger.warning(f"Download for {clean_url} rejected with HTTP {e.response.status_code} - aborting retries.")
                return False
            if attempt < max_retries:
                wait_secs = backoff_delays[attempt - 1] if attempt - 1 < len(backoff_delays) else attempt * 3
                logger.warning(f"Download attempt {attempt}/{max_retries} failed for {dest_path}: {e}. Retrying in {wait_secs}s...")
                await asyncio.sleep(wait_secs)
            else:
                logger.error(f"Error downloading {clean_url} to {dest_path} after {max_retries} attempts: {e}")
                return False
    return False

def download_file_sync(url: str, dest_path: str, proxy: str = None) -> bool:
    """Download a file from a URL to a destination path synchronously with robust retry logic."""
    if not url:
        logger.debug(f"Skipping download to {dest_path}: URL is None")
        return False
        
    clean_url = html.unescape(url)
    if not is_safe_media_url(clean_url):
        logger.warning(f"Rejecting unsafe or private media URL: {clean_url}")
        return False
        
    parent = os.path.dirname(dest_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    temp_path = f"{dest_path}.{uuid.uuid4().hex[:8]}.tmp"
    
    url_lower = clean_url.lower()
    if "twimg.com" in url_lower or "x.com" in url_lower or "twitter.com" in url_lower:
        referer = "https://x.com/"
    elif "instagram.com" in url_lower or "cdninstagram.com" in url_lower:
        referer = "https://www.instagram.com/"
    elif "telegram" in url_lower or "t.me" in url_lower:
        referer = "https://t.me/"
    elif "redd.it" in url_lower or "reddit" in url_lower:
        referer = "https://www.reddit.com/"
    else:
        referer = "https://www.facebook.com/"

    is_video = any(ext in url_lower for ext in (".mp4", ".m4v", ".webm", "dash"))
    dl_timeout = 180.0 if is_video else 60.0

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Referer": referer,
        "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,video/*,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9"
    }
    
    max_retries = 5
    backoff_delays = [2, 5, 8, 12, 16]
    
    for attempt in range(1, max_retries + 1):
        transport = httpx.HTTPTransport(proxy=proxy, retries=1) if proxy else httpx.HTTPTransport(retries=1)
        mounts = {"all://": transport}
        try:
            with httpx.Client(headers=headers, mounts=mounts, timeout=dl_timeout, follow_redirects=True) as client:
                with client.stream("GET", clean_url) as response:
                    if response.status_code in (404, 410):
                        logger.error(f"Media not found: {clean_url} (HTTP {response.status_code})")
                        return False
                    elif response.status_code in (401, 403):
                        logger.warning(f"Media access denied: {clean_url} (HTTP {response.status_code}) - skipping retries")
                        return False
                    elif 400 <= response.status_code < 500:
                        logger.warning(f"Media client error: {clean_url} (HTTP {response.status_code}) - skipping retries")
                        return False
                    elif response.status_code not in (200, 206):
                        raise httpx.HTTPStatusError(f"HTTP {response.status_code}", request=response.request, response=response)
                        
                    content_length = response.headers.get("content-length")
                    expected_bytes = int(content_length) if content_length and content_length.isdigit() else None
                    received_bytes = 0
                    
                    with open(temp_path, "wb") as f:
                        for chunk in response.iter_bytes(chunk_size=65536):
                            f.write(chunk)
                            received_bytes += len(chunk)
                            
                    if received_bytes == 0:
                        raise httpx.RemoteProtocolError(f"Received 0 bytes from {clean_url}")
                    if expected_bytes and received_bytes < expected_bytes:
                        raise httpx.RemoteProtocolError(f"Incomplete download: received {received_bytes} bytes, expected {expected_bytes}")
                        
            if os.path.exists(temp_path):
                if os.path.exists(dest_path):
                    try:
                        os.remove(dest_path)
                    except Exception:
                        pass
                os.replace(temp_path, dest_path)
            logger.info(f"Successfully downloaded {clean_url} -> {dest_path}")
            return True
        except Exception as e:
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except Exception:
                    pass
            if isinstance(e, httpx.HTTPStatusError) and 400 <= e.response.status_code < 500:
                logger.warning(f"Download for {clean_url} rejected with HTTP {e.response.status_code} - aborting retries.")
                return False
            if attempt < max_retries:
                import time
                wait_secs = backoff_delays[attempt - 1] if attempt - 1 < len(backoff_delays) else attempt * 3
                logger.warning(f"Download attempt {attempt}/{max_retries} failed for {dest_path}: {e}. Retrying in {wait_secs}s...")
                time.sleep(wait_secs)
            else:
                logger.error(f"Error downloading {clean_url} to {dest_path} after {max_retries} attempts: {e}")
                return False
    return False

def get_file_extension(url: str, content_type: str = None) -> str:
    """Determine clean file extension from URL or content-type with strict whitelist validation."""
    if content_type:
        ext = mimetypes.guess_extension(content_type.split(";")[0].strip())
        if ext:
            ext_clean = ext.lstrip(".").lower()
            ext_norm = "jpg" if ext_clean == "jpeg" else ext_clean
            if ext_norm in SAFE_MEDIA_EXTENSIONS:
                return ext_norm
            
    if not url:
        return "jpg"
        
    try:
        parsed = urlparse(url)
        path = parsed.path.rstrip("/")
        ext = os.path.splitext(path)[1]
        if ext:
            ext_clean = ext.lstrip(".").lower()
            if ext_clean in ("jpg", "jpeg", "png", "webp", "gif", "mp4", "webm", "m4v", "mov"):
                return "jpg" if ext_clean == "jpeg" else ext_clean

        # Check query parameters like format=jpg, ext=png
        qs = parse_qs(parsed.query)
        for param in ("format", "ext", "auto"):
            val = qs.get(param, [None])[0]
            if val:
                val_clean = val.lower().strip()
                if val_clean in ("jpg", "jpeg", "png", "webp", "gif", "mp4", "webm"):
                    return "jpg" if val_clean == "jpeg" else val_clean
    except Exception:
        pass
        
    url_lower = url.lower()
    if any(ext in url_lower for ext in (".mp4", ".m4v", ".webm")):
        return "mp4"
    if ".gif" in url_lower or "giphy" in url_lower:
        return "gif"
    if ".webp" in url_lower:
        return "webp"
    if ".png" in url_lower:
        return "png"
        
    return "jpg"
