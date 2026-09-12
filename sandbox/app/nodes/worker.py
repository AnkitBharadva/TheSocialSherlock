"""
Worker Agent Node — Parallel Scraper using Self-Healing Proxies.
Executes individual scrapes injecting a verified proxy.
"""
import os
import sys
import time
import random
import logging
import httpx

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from app.graph.state import PipelineState

logger = logging.getLogger(__name__)

async def worker_agent(state: PipelineState) -> dict:
    """
    PHASE 4: Parallel Worker.
    Executes a standard network request using a securely selected verified proxy.
    """
    url = state.get("current_url", "")
    proxies = state.get("verified_proxies", [])
    
    if not url:
        return {"errors": ["Worker received empty URL."]}
        
    if not proxies:
        logger.warning("[WORKER] No verified proxies available! Falling back to direct connection.")
        proxy_url = None
    else:
        # Securely select a random proxy from the verified state
        proxy_url = random.choice(proxies)
        logger.info(f"[WORKER] 🚀 Scraping {url} via proxy: {proxy_url}")
        
    start = time.time()
    
    # Construct the proxy mount for httpx
    mounts = {}
    if proxy_url:
        mounts = {
            "http://": httpx.AsyncHTTPTransport(proxy=proxy_url),
            "https://": httpx.AsyncHTTPTransport(proxy=proxy_url),
        }
    
    try:
        # Execute network request using httpx and the injected proxy
        async with httpx.AsyncClient(mounts=mounts, timeout=10.0, verify=False) as client:
            response = await client.get(url)
            response.raise_for_status()
            raw_html = response.text
            
        duration_ms = int((time.time() - start) * 1000)
        
        # In a full crawler, we'd process the raw_html further. 
        # Here we return the updated state dict for LangGraph.
        return {
            "raw_html": raw_html,
            "crawl_metadata": {
                "status": response.status_code,
                "proxy_used": proxy_url,
                "duration_ms": duration_ms
            },
            "logs": [{
                "node": "worker", 
                "status": "completed", 
                "proxy_used": proxy_url, 
                "duration_ms": duration_ms
            }]
        }

    except Exception as e:
        logger.error(f"[WORKER] Request failed for {url} via {proxy_url}: {e}")
        # Silently absorb network exceptions and log to the graph state
        return {
            "errors": [f"Worker network error on {url}: {str(e)}"],
            "logs": [{"node": "worker", "status": "failed", "error": str(e), "url": url}]
        }
