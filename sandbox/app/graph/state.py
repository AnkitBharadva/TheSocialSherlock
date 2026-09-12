"""
LangGraph pipeline state schema.
This TypedDict defines all data passed between nodes in the OSINT pipeline.
"""
from typing import TypedDict, Any
from typing_extensions import Annotated

# 🚦 The Traffic Cop for Strings/Dicts (Overwrites with newest)
def take_newest(left: Any, right: Any) -> Any:
    return right

def merge_lists(left: list, right: list) -> list:
    """Reducer: merge two lists (used for accumulating errors, logs, etc.)."""
    return left + right

def merge_dicts(left: dict, right: dict) -> dict:
    """Reducer: merge two dicts (right overwrites left on conflicts)."""
    return {**left, **right}

class PipelineState(TypedDict, total=False):
    """
    Complete state object flowing through the LangGraph pipeline.
    Each node reads/writes specific fields.
    """

    # ─── Input ────────────────────────────────────────────────────────────
    target_urls: list[str]              
    current_url: Annotated[str, take_newest]  
    scan_id: str                        
    triggered_by: str                   

    # ─── Platform Detection ───────────────────────────────────────────────
    platform_type: Annotated[str, take_newest] 

    # ─── Crawler Output ───────────────────────────────────────────────────
    raw_html: Annotated[str, take_newest]      
    raw_markdown: Annotated[str, take_newest]  
    screenshot_b64: Annotated[str, take_newest] 
    raw_media: Annotated[dict, take_newest]    
    crawl_metadata: Annotated[dict, take_newest] 

    # ─── Network Intelligence ─────────────────────────────────────────────
    network_intel: Annotated[dict, take_newest] 

    # ─── Classification Output ────────────────────────────────────────────
    content_type: Annotated[str, take_newest]  
    classification_confidence: Annotated[float, take_newest] 
    routing_decision: Annotated[str, take_newest] 
    
    # ─── Parser Output ────────────────────────────────────────────────────
    parsed_data: Annotated[dict, merge_dicts]                   
    extracted_entities: Annotated[list[dict], merge_lists]      
    extracted_text: Annotated[str, take_newest]                 

    # ─── Normalized Output ────────────────────────────────────────────────
    normalized_output: Annotated[dict, merge_dicts]             
    content_hash: Annotated[str, take_newest]                   

    # ─── Vector Store ─────────────────────────────────────────────────────
    vector_ids: Annotated[list[str], merge_lists]               

    # 🚨 THE FIX: These are LISTS. We must ADD them together, not overwrite! 🚨
    threat_indicators: Annotated[list[str], merge_lists]
    child_urls: Annotated[list[str], merge_lists]
    approved_urls: Annotated[list[str], merge_lists]
    visited_urls: Annotated[list[str], merge_lists]
    current_depth: Annotated[int, take_newest]
    spider_tree: Annotated[dict, merge_dicts]        
    max_depth_reached: Annotated[int, take_newest]   
    
    # 🛡️ Self-Healing Proxy Architecture
    verified_proxies: Annotated[list[str], merge_lists]

    # ─── Accumulator Fields ───────────────────────────────────────────────
    errors: Annotated[list[str], merge_lists]        
    logs: Annotated[list[dict], merge_lists]         
    processing_times: Annotated[dict, merge_dicts]   
