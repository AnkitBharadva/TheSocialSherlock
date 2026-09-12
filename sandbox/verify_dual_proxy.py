import asyncio
import sys
import os
from playwright.async_api import async_playwright
from crawl4ai import AsyncWebCrawler, CacheMode
from app.utils.stealth_proxy import get_swarm_proxy

async def test_playwright_proxy(proxy_url):
    print(f"\n--- Testing Playwright with Proxy: {proxy_url} ---")
    try:
        async with async_playwright() as p:
            import re
            proxy_match = re.match(r"(https?|socks5)://([^:]+):([^@]+)@([^:]+):(\d+)", proxy_url)
            
            launch_args = {"headless": True}
            if proxy_match:
                proto, user, password, host, port = proxy_match.groups()
                launch_args["proxy"] = {
                    "server": f"{proto}://{host}:{port}",
                    "username": user,
                    "password": password
                }
            else:
                launch_args["proxy"] = {"server": proxy_url}
                
            browser = await p.chromium.launch(**launch_args)
            page = await browser.new_page()
            await page.goto("https://api.ipify.org", timeout=30000)
            ip = await page.content()
            # Content will be <html><head></head><body><pre>IP</pre></body></html>
            import re
            ip_match = re.search(r'>([\d\.]+)<', ip)
            print(f"Playwright Outbound IP: {ip_match.group(1) if ip_match else ip}")
            await browser.close()
    except Exception as e:
        print(f"Playwright Error: {e}")

async def test_crawl4ai_proxy(proxy_url):
    print(f"\n--- Testing Crawl4AI with Proxy: {proxy_url} ---")
    try:
        async with AsyncWebCrawler(verbose=True, proxy=proxy_url) as crawler:
            result = await crawler.arun(url="https://api.ipify.org", cache_mode=CacheMode.BYPASS)
            if result.success:
                print(f"Crawl4AI Outbound IP: {result.markdown.strip()}")
            else:
                print(f"Crawl4AI Failed (Status {result.status_code})")
    except Exception as e:
        print(f"Crawl4AI Error: {e}")

async def main():
    circuit_id = "final_verify_1"
    proxy_url = get_swarm_proxy(circuit_id)
    
    # Test Playwright first (our fallback)
    await test_playwright_proxy(proxy_url)
    
    # Test Crawl4AI (our primary)
    await test_crawl4ai_proxy(proxy_url)

if __name__ == "__main__":
    asyncio.run(main())
