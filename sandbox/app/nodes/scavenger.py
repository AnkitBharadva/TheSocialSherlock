"""
Scavenger Agent Node — Self-Healing Proxy Hunter
Aggressively hunts for free proxies, validates them through 'The Forge', 
and updates the LangGraph state.
"""
import asyncio
import aiohttp
import re
import logging
from typing import Set

from app.graph.state import PipelineState

logger = logging.getLogger(__name__)

# Fallback/Seed sources for raw proxies
PROXY_SOURCES = [
    "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt",
    "https://api.proxyscrape.com/v2/?request=getproxies&protocol=http&timeout=10000&country=all&ssl=all&anonymity=all",
    "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt",
]

async def fetch_raw_proxies(session: aiohttp.ClientSession, url: str) -> Set[str]:
    """Fetch proxy lists from raw URLs."""
    try:
        async with session.get(url, timeout=5) as response:
            if response.status == 200:
                text = await response.text()
                # Extract IP:PORT using Regex
                matches = re.findall(r'[0-9]+(?:\.[0-9]+){3}:[0-9]+', text)
                return set(matches)
    except Exception as e:
        logger.warning(f"[SCAVENGER] Failed to fetch source {url}: {e}")
    return set()

async def verify_proxy(session: aiohttp.ClientSession, proxy_host: str) -> str | None:
    """The Forge: Concurrently test a proxy against httpbin with a ruthless timeout."""
    proxy_url = f"http://{proxy_host}"
    try:
        # Ruthless 3-second timeout constraint
        async with session.get("http://httpbin.org/ip", proxy=proxy_url, timeout=3) as response:
            if response.status == 200:
                return proxy_url
    except Exception:
        # Silently drop slow or dead proxies
        pass
    return None

async def scavenger_node(state: PipelineState) -> dict:
    """
    PHASE: Scavenger
    Autonomously hunts for free proxies, verifies them concurrently, and meets the quota.
    """
    logger.info("[SCAVENGER] Starting aggressive proxy hunt...")
    
    raw_proxies: Set[str] = set()
    
    # 1. Source Aggregation (Async)
    async with aiohttp.ClientSession() as session:
        tasks = [fetch_raw_proxies(session, url) for url in PROXY_SOURCES]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for res in results:
            if isinstance(res, set):
                raw_proxies.update(res)
                
    if not raw_proxies:
        logger.error("[SCAVENGER] Critical Failure: Could not fetch raw proxies.")
        return {"verified_proxies": []}
        
    logger.info(f"[SCAVENGER] Sourced {len(raw_proxies)} raw proxies. Entering The Forge...")
    
    # 2. The Forge (Async Validation) & 3. The Quota
    verified_proxies = []
    
    # We slice the first 500 to avoid blasting the local network/sockets
    raw_proxy_list = list(raw_proxies)[:500]
    
    # Custom TCPConnector to avoid hitting system socket limits
    connector = aiohttp.TCPConnector(limit=100)
    async with aiohttp.ClientSession(connector=connector) as session:
        # Create all verification tasks
        verification_tasks = [verify_proxy(session, p) for p in raw_proxy_list]
        
        # Process as they complete to break early when quota is reached
        for f in asyncio.as_completed(verification_tasks):
            result = await f
            if result:
                verified_proxies.append(result)
                # Quota: 20 working proxies
                if len(verified_proxies) >= 20:
                    logger.info("[SCAVENGER] Quota reached (20). Stopping The Forge early.")
                    break
                    
    logger.info(f"[SCAVENGER] Survived The Forge: {len(verified_proxies)} operational proxies.")
    
    # 4. State Update
    return {"verified_proxies": verified_proxies}
