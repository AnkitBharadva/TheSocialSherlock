"""
Guest Scanner — Thin CLI wrapper for backward compatibility.
Now delegates to the LangGraph pipeline for full OSINT processing,
or runs standalone for quick single-target scans.
"""
import sys
import os
import asyncio
import json
import base64

# Ensure our app package is importable
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

OUTPUT_DIR = os.getenv("OUTPUT_DIR", "/app/output")


async def run_standalone(url: str):
    """
    Standalone mode: quick scan without LangGraph pipeline.
    Preserves original guest_scanner.py behavior for Docker CLI usage.
    """
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Cleanup old output files
    for f in ["page.html", "content.md", "screenshot.png", "network_intel.json", "scan_result.json"]:
        p = os.path.join(OUTPUT_DIR, f)
        if os.path.exists(p):
            try:
                os.remove(p)
            except Exception:
                pass

    print(f"--- OSINT Scanner: Processing {url} ---")

    # Import our modules
    from app.utils.network_intel import gather_network_intel
    from app.nodes.crawler import crawl_web, detect_platform, PLATFORM_CRAWLERS

    # Detect platform and run appropriate crawler
    platform = detect_platform(url)
    crawl_fn = PLATFORM_CRAWLERS.get(platform, crawl_web)

    # Run network recon + crawl concurrently
    loop = asyncio.get_running_loop()
    network_task = loop.run_in_executor(None, gather_network_intel, url)
    crawl_task = crawl_fn(url)

    network_data, crawl_result = await asyncio.gather(network_task, crawl_task)

    # Save HTML
    if crawl_result.get("raw_html"):
        with open(os.path.join(OUTPUT_DIR, "page.html"), "w", encoding="utf-8") as f:
            f.write(crawl_result["raw_html"])
        print("--- OSINT: page.html saved ---")

    # Save Markdown
    if crawl_result.get("raw_markdown"):
        with open(os.path.join(OUTPUT_DIR, "content.md"), "w", encoding="utf-8") as f:
            f.write(crawl_result["raw_markdown"])
        print("--- OSINT: content.md saved ---")

    # Save Screenshot
    if crawl_result.get("screenshot_b64"):
        try:
            with open(os.path.join(OUTPUT_DIR, "screenshot.png"), "wb") as f:
                f.write(base64.b64decode(crawl_result["screenshot_b64"]))
            print("--- OSINT: screenshot.png saved ---")
        except Exception as e:
            print(f"--- OSINT: Screenshot save error: {e} ---")

    # Save Network Intel
    with open(os.path.join(OUTPUT_DIR, "network_intel.json"), "w", encoding="utf-8") as f:
        json.dump(network_data, f, indent=4, default=str)
    print("--- OSINT: network_intel.json saved ---")

    # Save summary
    summary = {
        "url": url,
        "platform": platform,
        "crawl_metadata": crawl_result.get("crawl_metadata", {}),
        "network_intel": network_data,
        "media_found": {
            "images": len(crawl_result.get("raw_media", {}).get("images", [])),
            "videos": len(crawl_result.get("raw_media", {}).get("videos", [])),
        },
    }
    with open(os.path.join(OUTPUT_DIR, "scan_result.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=4, default=str)

    print("--- OSINT: Scan Complete ---")
    return summary


async def run_full_pipeline(url: str):
    """
    Full mode: run the complete LangGraph pipeline.
    Requires PostgreSQL, Qdrant, and LLM to be available.
    """
    from app.graph.workflow import run_pipeline

    print(f"--- OSINT Pipeline: Starting full analysis for {url} ---")
    result = await run_pipeline(url)

    errors = result.get("errors", [])
    if errors:
        print(f"--- Pipeline completed with {len(errors)} errors ---")
        for err in errors:
            print(f"  ⚠️  {err}")
    else:
        print("--- Pipeline completed successfully ---")

    # Save result summary to output dir
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    summary = {
        "scan_id": result.get("scan_id", ""),
        "url": url,
        "platform": result.get("platform_type", ""),
        "content_type": result.get("content_type", ""),
        "threat_score": result.get("normalized_output", {}).get("threat_score", 0),
        "vector_ids": result.get("vector_ids", []),
        "errors": errors,
        "processing_times": result.get("processing_times", {}),
    }
    with open(os.path.join(OUTPUT_DIR, "pipeline_result.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=4, default=str)

    return result


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python guest_scanner.py <URL> [--full]")
        print("  --full: Run complete LangGraph pipeline (requires all services)")
        sys.exit(1)

    target_url = sys.argv[1]
    full_mode = "--full" in sys.argv

    if full_mode:
        asyncio.run(run_full_pipeline(target_url))
    else:
        asyncio.run(run_standalone(target_url))