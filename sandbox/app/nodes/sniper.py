"""
Sniper Filter Node — Intelligence Gatekeeper.
Evaluates discovered links against the Keyword Matrix to drop irrelevant noise.
"""
import os
import sys
import time
import re
from typing import List
from urllib.parse import urlparse

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import config
from app.graph.state import PipelineState

async def sniper_filter(state: PipelineState) -> dict:
    """
    PHASE 2: Intelligent Filtering.
    Evaluates discovered URLs for relevance to Geopolitics, India, and Tech.
    """
    start = time.time()
    raw_links = state.get("child_urls", [])
    
    if not raw_links:
        return {"approved_urls": [], "logs": [{"node": "sniper", "status": "skipped"}]}

    print(f"[SNIPER] [TARGET] Evaluating {len(raw_links)} discovered targets...")
    
    approved_targets = []
    
    # ─── Target Matrix Logic ───────────────────────────────────────────
    keywords = [k.lower() for k in config.KEYWORD_MATRIX]
    
    for url in raw_links:
        # Direct Social Media Target Bypass: Always approve targeted social profiles
        from app.nodes.crawler import detect_platform
        if detect_platform(url) != "web":
            print(f"[SNIPER] [TARGET] Direct social media target approved: {url}")
            approved_targets.append(url)
            continue

        url_lower = url.lower()
        
        # Heuristic 1: URL Slug contains high-value keywords
        matches = [kw for kw in keywords if kw in url_lower]
        if matches:
            print(f"[SNIPER] [MATCH] Match found ({matches[0]}) for: {url}")
            approved_targets.append(url)
            continue
            
        # Heuristic 2: Reject obvious noise
        noise_patterns = [r"/cricket", r"/sports", r"/entertainment", r"/movie", r"/bollywood", r"/horoscope", r"/ads/"]
        if any(re.search(p, url_lower) for p in noise_patterns):
            print(f"[SNIPER] [NOISE] Rejected (Noise): {url}")
            continue
            
        # Heuristic 3: Permissive Fallback
        # If the URL looks like an article/post (has multiple slashes or dates) 
        # and isn't noise, give it a chance!
        path_parts = [p for p in urlparse(url).path.split('/') if p]
        if len(path_parts) >= 2:
            print(f"[SNIPER] [PERMISSIVE] Permissive Pass (Article Structure): {url}")
            approved_targets.append(url)
    
    duration_ms = int((time.time() - start) * 1000)
    print(f"[SNIPER] Approved {len(approved_targets)} high-value targets. Dropped {len(raw_links) - len(approved_targets)} noise URLs.")

    return {
        "approved_urls": approved_targets,
        "processing_times": {"sniper": duration_ms},
        "logs": [{
            "node": "sniper",
            "status": "completed",
            "total_evaluated": len(raw_links),
            "approved_count": len(approved_targets),
            "duration_ms": duration_ms,
        }],
    }
