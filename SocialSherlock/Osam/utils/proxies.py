import os
import re
import json
import time
import uuid
import asyncio
import logging
from typing import List, Dict, Any, Optional
from urllib.parse import urlparse
import httpx
import threading

logger = logging.getLogger("social_scraper.proxies")

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
PROXIES_FILE = os.path.join(DATA_DIR, "proxies.json")


def normalize_proxy_url(raw: str) -> Optional[Dict[str, Any]]:
    """Parse and normalize raw proxy string in various formats into a standardized proxy record.
    Supported formats:
      - host:port
      - user:pass@host:port
      - host:port:user:pass
      - http://host:port
      - http://user:pass@host:port
      - socks5://user:pass@host:port
    """
    line = raw.strip()
    if not line or line.startswith("#"):
        return None

    protocol = "http"
    if "://" in line:
        parts = line.split("://", 1)
        protocol = parts[0].lower()
        rest = parts[1]
    else:
        rest = line

    # Check for host:port:user:pass pattern
    colon_parts = rest.split(":")
    if len(colon_parts) == 4 and "@" not in rest:
        host, port, user, password = colon_parts
        auth = f"{user}:{password}"
        netloc = f"{auth}@{host}:{port}"
    else:
        netloc = rest

    full_url = f"{protocol}://{netloc}"
    try:
        parsed = urlparse(full_url)
        host = parsed.hostname
        port = parsed.port
        if not host or not port:
            return None
        
        proxy_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{protocol}://{host}:{port}"))[:8]
        return {
            "id": proxy_id,
            "url": full_url,
            "protocol": protocol,
            "host": host,
            "port": port,
            "auth_user": parsed.username or None,
            "status": "untested",
            "latency_ms": None,
            "exit_ip": None,
            "last_checked": None,
        }
    except Exception as e:
        logger.warning(f"Failed to parse proxy string '{raw}': {e}")
        return None


class ProxyPool:
    """Thread-safe and async-friendly Proxy Pool Manager with latency testing and round-robin rotation."""

    def __init__(self, storage_file: str = PROXIES_FILE):
        self.storage_file = storage_file
        self._index = 0
        self._lock = threading.Lock()
        os.makedirs(os.path.dirname(self.storage_file), exist_ok=True)
        self.proxies: List[Dict[str, Any]] = self._load()

    def _load(self) -> List[Dict[str, Any]]:
        if not os.path.exists(self.storage_file):
            return []
        try:
            with open(self.storage_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception as e:
            logger.warning(f"Could not load proxies file {self.storage_file}: {e}")
            return []

    def _save(self):
        tmp_file = f"{self.storage_file}.{uuid.uuid4().hex}.tmp"
        try:
            with open(tmp_file, "w", encoding="utf-8") as f:
                json.dump(self.proxies, f, indent=2)
            os.replace(tmp_file, self.storage_file)
        except Exception as e:
            if os.path.exists(tmp_file):
                try:
                    os.remove(tmp_file)
                except OSError:
                    pass
            logger.error(f"Failed to save proxies to {self.storage_file}: {e}")

    def list_proxies(self) -> List[Dict[str, Any]]:
        """Return a copy of the current proxy inventory with masked passwords.
        
        SECURITY: The raw 'url' field (which may contain cleartext credentials)
        is stripped from the returned copy. Use 'id' to reference proxies and
        resolve_proxy_url() to get the actual URL server-side only.
        """
        safe_list = []
        for p in self.proxies:
            p_copy = p.copy()
            # Mask credentials in URL for safety
            url = p_copy.pop("url", "")  # Remove raw URL from response
            if "@" in url:
                parsed = urlparse(url)
                masked_netloc = f"{parsed.username}:***@{parsed.hostname}:{parsed.port}"
                p_copy["display_url"] = f"{parsed.scheme}://{masked_netloc}"
            else:
                p_copy["display_url"] = url
            safe_list.append(p_copy)
        return safe_list

    def resolve_proxy_url(self, proxy_id: str) -> Optional[str]:
        """Resolve a proxy pool ID to its actual URL. Server-side only — never expose to frontend."""
        for p in self.proxies:
            if p.get("id") == proxy_id:
                return p.get("url")
        return None

    def add_raw_proxies(self, text_block: str) -> int:
        """Add multiple proxies from a multi-line string or comma-separated list."""
        lines = re.split(r'[\r\n,]+', text_block)
        added_count = 0
        existing_urls = {p["url"] for p in self.proxies}

        for line in lines:
            normalized = normalize_proxy_url(line)
            if normalized and normalized["url"] not in existing_urls:
                self.proxies.append(normalized)
                existing_urls.add(normalized["url"])
                added_count += 1

        if added_count > 0:
            self._save()
        return added_count

    def delete_proxy(self, proxy_id: str) -> bool:
        """Delete a proxy by its unique ID."""
        initial_len = len(self.proxies)
        self.proxies = [p for p in self.proxies if p["id"] != proxy_id]
        if len(self.proxies) < initial_len:
            self._save()
            return True
        return False

    async def test_single_proxy(self, proxy: Dict[str, Any], timeout_sec: float = 7.0) -> Dict[str, Any]:
        """Ping a proxy against a public IP detection endpoint to verify connectivity and measure latency."""
        url = proxy.get("url")
        
        # SSRF protection: reject private, loopback, or cloud metadata destinations
        from utils.media import is_safe_media_url
        if not url or not is_safe_media_url(url):
            proxy["status"] = "offline"
            proxy["latency_ms"] = None
            proxy["exit_ip"] = None
            proxy["last_checked"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            return proxy

        start_time = time.perf_counter()
        
        test_endpoints = [
            "https://api.ipify.org?format=json",
            "https://httpbin.org/ip"
        ]

        success = False
        exit_ip = None
        latency_ms = None

        for endpoint in test_endpoints:
            try:
                ep_start = time.perf_counter()
                transport = httpx.AsyncHTTPTransport(proxy=url, retries=0)
                async with httpx.AsyncClient(transport=transport, timeout=timeout_sec) as client:
                    resp = await client.get(endpoint)
                    if resp.status_code == 200:
                        latency_ms = round((time.perf_counter() - ep_start) * 1000, 1)
                        try:
                            data = resp.json()
                            exit_ip = data.get("ip") or data.get("origin")
                        except Exception:
                            exit_ip = resp.text.strip()[:40]
                        success = True
                        break
            except Exception:
                continue

        now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        proxy["last_checked"] = now_iso

        if success and latency_ms is not None:
            proxy["latency_ms"] = latency_ms
            proxy["exit_ip"] = exit_ip
            proxy["status"] = "online" if latency_ms < 800 else "slow"
        else:
            proxy["latency_ms"] = None
            proxy["exit_ip"] = None
            proxy["status"] = "offline"

        return proxy

    async def test_all(self, max_concurrency: int = 10) -> List[Dict[str, Any]]:
        """Concurrently test all proxies in the pool with bounded concurrency."""
        if not self.proxies:
            return []

        sem = asyncio.Semaphore(max_concurrency)

        async def _bounded_test(p):
            async with sem:
                return await self.test_single_proxy(p)

        tasks = [_bounded_test(p) for p in self.proxies]
        await asyncio.gather(*tasks, return_exceptions=True)
        self._save()
        return self.list_proxies()

    def get_next_proxy(self) -> Optional[str]:
        """Get the next active/tested proxy URL in round-robin sequence (thread-safe)."""
        with self._lock:
            if not self.proxies:
                return None
            
            # Prefer online or untested proxies over confirmed offline ones
            candidates = [p for p in self.proxies if p.get("status") in ("online", "slow", "untested")]
            if not candidates:
                candidates = self.proxies

            selected = candidates[self._index % len(candidates)]
            self._index += 1
            return selected["url"]


# Global Proxy Pool Singleton
global_proxy_pool = ProxyPool()
