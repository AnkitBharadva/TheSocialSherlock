import sys
sys.stdout.reconfigure(line_buffering=True)
print("[START] Python script started", flush=True)

import time
t0 = time.time()
print("[IMPORT] Importing crawler...", flush=True)
from app.nodes.crawler import crawl_telegram, detect_platform
print(f"[IMPORT] Crawler imported in {time.time()-t0:.2f}s", flush=True)

from app.nodes.scout import scout_agent
from app.nodes.sniper import sniper_filter
from app.graph.routing import dispatch_swarm
import asyncio

async def test_nodes():
    url = "https://t.me/durov"
    print(f"[DETECT] Platform: {detect_platform(url)}", flush=True)
    
    # Test scout
    state = {
        "current_url": url,
        "target_urls": [url],
        "visited_urls": [],
        "current_depth": 0,
        "scan_id": "test-123"
    }
    print("[SCOUT] Running scout...", flush=True)
    scout_res = await scout_agent(state)
    print(f"[SCOUT] Result: {scout_res}", flush=True)
    state.update(scout_res)
    
    # Test sniper
    print("[SNIPER] Running sniper...", flush=True)
    sniper_res = await sniper_filter(state)
    print(f"[SNIPER] Result: {sniper_res}", flush=True)
    state.update(sniper_res)
    
    # Test dispatcher
    print("[DISPATCHER] Running dispatcher...", flush=True)
    dispatch_res = dispatch_swarm(state)
    print(f"[DISPATCHER] Result: {dispatch_res}", flush=True)
    
    # Test crawl_telegram directly with a 30s timeout
    print("[CRAWL] Running crawl_telegram directly (30s timeout)...", flush=True)
    t_crawl = time.time()
    try:
        crawl_res = await asyncio.wait_for(crawl_telegram(url), timeout=30.0)
        print(f"[CRAWL] Finished in {time.time() - t_crawl:.2f}s!", flush=True)
        print(f"[CRAWL] Markdown length: {len(crawl_res.get('raw_markdown', ''))}", flush=True)
        print(f"[CRAWL] Markdown preview: {crawl_res.get('raw_markdown', '')[:200]}...", flush=True)
    except asyncio.TimeoutError:
        print(f"[CRAWL] TIMED OUT after {time.time() - t_crawl:.2f}s!", flush=True)
    except Exception as e:
        print(f"[CRAWL] Error: {e}", flush=True)

if __name__ == "__main__":
    asyncio.run(test_nodes())
