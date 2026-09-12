"""
LangGraph Conditional Routing — Determines which parser node to invoke
based on the LLM classification result, handles dispatcher mapping, and guides spider recursion.
"""
from langgraph.graph import END
from langgraph.types import Send
import config
from app.graph.state import PipelineState

def route_by_content_type(state: PipelineState) -> str:
    """
    Conditional edge function: routes to the appropriate parser node
    based on the classifier's routing_decision.

    Returns the name of the next node to execute.
    """
    routing = state.get("routing_decision", "parse_html")
    valid_routes = {"parse_html", "parse_ocr", "parse_video"}

    if routing in valid_routes:
        return routing

    # Fallback: route based on content_type if routing_decision is invalid
    content_type = state.get("content_type", "html")
    content_type_map = {
        "html": "parse_html",
        "image": "parse_ocr",
        "pdf": "parse_ocr",
        "video": "parse_video",
        "audio": "parse_video",
        "mixed": "parse_html",  # Mixed content starts with HTML parsing
    }
    return content_type_map.get(content_type, "parse_html")


def should_continue_or_end(state: PipelineState) -> str:
    """
    Conditional edge: checks if the pipeline should continue to normalization
    or terminate early due to critical errors.
    """
    errors = state.get("errors", [])
    extracted_text = state.get("extracted_text", "")
    raw_html = state.get("raw_html", "")
    raw_markdown = state.get("raw_markdown", "")

    # If we have absolutely no content and multiple errors, abort
    if not extracted_text and not raw_html and not raw_markdown and len(errors) > 2:
        return "end"

    return "normalize"


def continue_spidering_edge(state: PipelineState):
    """
    Map-Reduce Edge: Conditionally spawns downstream crawler nodes if there are
    unprocessed child_urls and the recursion depth is acceptable.
    """
    child_urls = state.get("child_urls", [])
    visited_urls = state.get("visited_urls", [])
    current_depth = state.get("current_depth", 0)
    scan_id = state.get("scan_id")
    
    # Social media profiles should not recursively spider links
    if current_depth >= config.MAX_SPIDER_DEPTH or not child_urls or state.get("platform_type", "web") != "web":
        return END

    sends = []
    for url in child_urls:
        if url not in visited_urls:
            sends.append(
                Send("crawl", {
                    "current_url": url,
                    "target_urls": [url],
                    "current_depth": current_depth + 1,
                    # We pass the parent spider_tree and visited so children share context
                    "visited_urls": visited_urls + [url],
                    "scan_id": scan_id,
                    "platform_type": state.get("platform_type", "web")
                })
            )

    # Limit sends to avoid spawning too many parallel crawls in a single step
    limited_sends = sends[:3]
    return limited_sends if limited_sends else END


def dispatch_swarm(state: PipelineState):
    """
    Dispatcher: Maps approved target URLs to parallel worker nodes.
    Each worker will execute with its own isolated Tor circuit.
    """
    approved_urls = state.get("approved_urls", [])
    scan_id = state.get("scan_id")
    
    if not approved_urls:
        print("[DISPATCHER] No approved URLs found. Terminating swarm.")
        return []

    print(f"[DISPATCHER] Dispatching {len(approved_urls)} parallel workers...")
    
    sends = []
    seen = set()
    for url in approved_urls[:config.SWARM_MAX_PARALLEL]:
        if url not in seen:
            seen.add(url)
            sends.append(
                Send("crawl", {
                    "current_url": url,
                    "scan_id": scan_id,
                    "visited_urls": [url],
                    "current_depth": state.get("current_depth", 0) + 1,
                    "triggered_by": state.get("triggered_by", "")
                })
            )
            
    return sends
