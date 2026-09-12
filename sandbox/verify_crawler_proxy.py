import asyncio
import sys
import os
import re

sys.path.insert(0, os.getcwd())

from crawl4ai import AsyncWebCrawler, CacheMode
from app.utils.stealth_proxy import get_swarm_proxy

async def verify_crawl4ai_proxy():
    circuit_id = "proxy_test_99"
    proxy_url = get_swarm_proxy(circuit_id)
    
    # Try converting to standard socks5 string
    # socks5h://user:pass@host:port -> socks5://user:pass@host:port
    standard_proxy = proxy_url.replace("socks5h://", "socks5://")
    
    print(f"Testing Crawl4AI with Proxy: {standard_proxy}")
    
    try:
        async with AsyncWebCrawler(verbose=True, proxy=standard_proxy) as crawler:
            result = await crawler.arun(
                url="https://api.ipify.org",
                cache_mode=CacheMode.BYPASS
            )
            
            if result.success:
                print(f"Crawl4AI HTML: {result.html.strip()}")
            else:
                print(f"Crawl4AI Failed (Status {result.status_code})")
    except Exception as e:
        print(f"Crawl4AI Error: {e}")

if __name__ == "__main__":
    asyncio.run(verify_crawl4ai_proxy())
