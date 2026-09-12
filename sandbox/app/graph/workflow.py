"""
LangGraph Workflow Definition — Parallel Intelligence Swarm.

Pipeline flow:
  Phase 1: scout (Terrain Mapping)
  Phase 2: sniper (Filtering)
  Phase 3: dispatcher -(Parallel)-> crawl (Worker) → classify → [parse] → normalize → store → vectorize → continue_spidering_edge -> crawl / END
"""
import uuid
from langgraph.graph import StateGraph, END
from app.graph.state import PipelineState
from app.graph.routing import route_by_content_type, should_continue_or_end, continue_spidering_edge, dispatch_swarm
from app.nodes.scout import scout_agent
from app.nodes.sniper import sniper_filter
from app.nodes.crawler import crawler_node
from app.nodes.classifier import classifier_node
from app.nodes.parser_html import html_parser_node
from app.nodes.parser_ocr import ocr_parser_node
from app.nodes.parser_video import video_parser_node
from app.nodes.normalizer import normalizer_node
from app.nodes.storage import storage_node
from app.nodes.vectorizer import vectorizer_node


def build_osint_graph() -> StateGraph:
    """
    Build and compile the Swarm OSINT pipeline.
    """
    graph = StateGraph(PipelineState)

    # ─── Register Nodes ───────────────────────────────────────────────────
    graph.add_node("scout", scout_agent)
    graph.add_node("sniper", sniper_filter)
    graph.add_node("crawl", crawler_node)
    graph.add_node("classify", classifier_node)
    graph.add_node("parse_html", html_parser_node)
    graph.add_node("parse_ocr", ocr_parser_node)
    graph.add_node("parse_video", video_parser_node)
    graph.add_node("normalize", normalizer_node)
    graph.add_node("store", storage_node)
    graph.add_node("vectorize", vectorizer_node)

    # ─── Phase 1 & 2: Mapping & Filtering ────────────────────────────────
    graph.set_entry_point("scout")
    graph.add_edge("scout", "sniper")

    # ─── Phase 3: Parallel Dispatch ──────────────────────────────────────
    graph.add_conditional_edges(
        "sniper",
        dispatch_swarm,
        ["crawl"]
    )

    # ─── Individual Worker Pipeline ──────────────────────────────────────
    graph.add_edge("crawl", "classify")

    graph.add_conditional_edges(
        "classify",
        route_by_content_type,
        {
            "parse_html": "parse_html",
            "parse_ocr": "parse_ocr",
            "parse_video": "parse_video",
        },
    )

    graph.add_conditional_edges(
        "parse_html",
        should_continue_or_end,
        {"normalize": "normalize", "end": END},
    )
    graph.add_conditional_edges(
        "parse_ocr",
        should_continue_or_end,
        {"normalize": "normalize", "end": END},
    )
    graph.add_conditional_edges(
        "parse_video",
        should_continue_or_end,
        {"normalize": "normalize", "end": END},
    )

    graph.add_edge("normalize", "store")
    graph.add_edge("store", "vectorize")
    
    # Check if we need to spider recursive links
    graph.add_conditional_edges(
        "vectorize", 
        continue_spidering_edge, 
        ["crawl", END]
    )

    return graph


def compile_osint_graph():
    """Build and compile the graph for execution."""
    graph = build_osint_graph()
    return graph.compile()


async def run_pipeline(
    url: str,
    triggered_by: str = None,
    scan_id: str = None,
) -> dict:
    """
    Run the full OSINT pipeline for a single URL.

    Args:
        url: Target URL to scan
        triggered_by: User ID who triggered the scan
        scan_id: Optional pre-assigned scan ID

    Returns:
        Final pipeline state dict
    """
    compiled_graph = compile_osint_graph()

    # Initialize state
    initial_state = {
        "target_urls": [url],
        "current_url": url,
        "scan_id": scan_id or str(uuid.uuid4()),
        "triggered_by": triggered_by or "",
        "errors": [],
        "logs": [],
        "processing_times": {},
        "current_depth": 0,
        "visited_urls": [],
        "child_urls": [],
        "spider_tree": {},
        "max_depth_reached": 0
    }

    # Execute the pipeline
    final_state = await compiled_graph.ainvoke(initial_state)

    return final_state


async def run_pipeline_batch(
    urls: list[str],
    triggered_by: str = None,
    max_concurrent: int = 3,
) -> list[dict]:
    """
    Run the OSINT pipeline for multiple URLs concurrently.

    Args:
        urls: List of target URLs
        triggered_by: User ID
        max_concurrent: Max simultaneous pipeline executions

    Returns:
        List of final states
    """
    import asyncio

    semaphore = asyncio.Semaphore(max_concurrent)
    results = []

    async def _run_with_semaphore(url: str):
        async with semaphore:
            return await run_pipeline(url, triggered_by=triggered_by)

    tasks = [_run_with_semaphore(url) for url in urls]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    # Convert exceptions to error dicts
    final_results = []
    for i, result in enumerate(results):
        if isinstance(result, Exception):
            final_results.append({
                "current_url": urls[i],
                "errors": [str(result)],
                "status": "failed",
            })
        else:
            final_results.append(result)

    return final_results
