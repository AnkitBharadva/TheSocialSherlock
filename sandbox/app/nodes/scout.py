"""
Scout Agent Node — Deep mapping of website structure.
Identifies category sub-pages (/news, /politics, /tech) and extracts all article links.
"""
import os
import sys
import asyncio
import time
import re
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
import httpx

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import config
from app.graph.state import PipelineState
from app.utils.stealth_proxy import get_swarm_proxy

# High-value category patterns
CATEGORY_PATTERNS = [
    r"/news/?$", r"/politics/?$", r"/tech(nology)?/?$", r"/business/?$", 
    r"/world/?$", r"/india/?$", r"/defense/?$", r"/cyber/?$", r"/security/?$"
]

async def scout_agent(state: PipelineState) -> dict:
    """
    PHASE 1: Deep Mapping.
    Fetches home page, identifies category links, then scans categories for articles.
    For direct social media profiles (Instagram, Twitter/X, Telegram, YouTube, etc.),
    bypasses website mapping and forwards the target directly to the specialized crawler.
    """
    base_url = state.get("current_url", "")
    if not base_url:
        return {"errors": ["No URL provided to scout agent"]}

    # --- Direct Social Media Target Bypass ---
    from app.nodes.crawler import detect_platform
    platform = detect_platform(base_url)
    if platform != "web":
        print(f"[SCOUT] [TARGET] Direct social media target detected ({platform}): {base_url}. Forwarding to crawler.")
        return {
            "child_urls": [base_url],
            "category_urls": [],
            "logs": [{
                "node": "scout",
                "status": "completed",
                "message": f"Direct social platform target detected ({platform}): {base_url}"
            }]
        }

    print(f"[SCOUT] Mapping terrain for: {base_url}")
    start = time.time()
    
    discovered_urls = set()
    category_urls = set()
    
    # --- Mapping Strategy (Direct for maximum speed) ---
    print(f"[SCOUT] Requesting home page (Direct Mapping)...")
    
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=30.0) as client:
            resp = await client.get(base_url)
            if resp.status_code == 200:
                print(f"[SCOUT] Success! HTML Length: {len(resp.text)} bytes")
                soup = BeautifulSoup(resp.text, 'html.parser')
                base_domain = urlparse(base_url).netloc
                
                all_links = soup.find_all('a', href=True)
                print(f"[SCOUT] Found {len(all_links)} raw links on home page.")
                
                # Identify Category Pages & Direct Article Links
                for a in all_links:
                    href = a['href']
                    full_url = urljoin(base_url, href).split('?')[0].rstrip('/')
                    parsed_url = urlparse(full_url)
                    
                    if parsed_url.netloc != base_domain: 
                        continue
                    
                    path = parsed_url.path.lower()
                    if any(re.search(p, path) for p in CATEGORY_PATTERNS):
                        category_urls.add(full_url)
                    
                    if len(path.split('/')) >= 2 and len(path) > 10:
                        discovered_urls.add(full_url)
            else:
                print(f"[SCOUT] [WARN] Failed to fetch home page. Status: {resp.status_code}")
                return {"child_urls": [], "errors": [f"Scout failed: {resp.status_code}"]}

            # Scan Categories for Articles (Limit to 5 categories)
            for i, cat_url in enumerate(list(category_urls)[:5]):
                try:
                    print(f"[SCOUT] Mapping category: {cat_url} (Direct)")
                    cat_resp = await client.get(cat_url, timeout=15.0)
                    if cat_resp.status_code == 200:
                        cat_soup = BeautifulSoup(cat_resp.text, 'html.parser')
                        for a in cat_soup.find_all('a', href=True):
                            link = urljoin(cat_url, a['href']).split('?')[0].rstrip('/')
                            path = urlparse(link).path
                            if len(path.split('/')) > 2 and urlparse(link).netloc == base_domain:
                                discovered_urls.add(link)
                except Exception as cat_err:
                    print(f"[SCOUT] [WARN] Failed to scan category {cat_url}: {cat_err}")

    except Exception as e:
        print(f"[SCOUT] [ERROR] Mapping failed: {e}")
        return {"child_urls": [], "errors": [f"Scout core error: {str(e)}"]}

    duration_ms = int((time.time() - start) * 1000)
    print(f"[SCOUT] Total discovered articles: {len(discovered_urls)}")

    return {
        "child_urls": list(discovered_urls),
        "visited_urls": [base_url],
        "processing_times": {"scout": duration_ms},
        "logs": [{
            "node": "scout",
            "status": "completed",
            "categories_found": len(category_urls),
            "articles_found": len(discovered_urls),
            "duration_ms": duration_ms,
        }],
    }
