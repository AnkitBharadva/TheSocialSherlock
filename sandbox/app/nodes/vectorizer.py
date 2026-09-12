"""
Vectorization Node — Embeds normalized text into Qdrant for semantic search.
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from app.graph.state import PipelineState
from app.db.qdrant_client import qdrant_manager


# ─── LangGraph Node Function ─────────────────────────────────────────────────

async def vectorizer_node(state: PipelineState) -> dict:
    """
    LangGraph node: Embed normalized content into Qdrant vector store.
    """
    start = time.time()

    try:
        normalized = state.get("normalized_output", {})
        
        # 🚨 THE FIX: If body_text is missing, grab the markdown directly from the spider!
        body_text = normalized.get("body_text", "") or state.get("raw_markdown", "") or state.get("raw_html", "")
        
        # 🚨 Fallback for URL too!
        source_url = normalized.get("source_url", "") or state.get("current_url", "")

        if not body_text or len(body_text.strip()) < 20:
            return {
                "vector_ids": [],
                "processing_times": {"vectorizer": 0},
                "logs": [{
                    "node": "vectorizer",
                    "status": "skipped",
                    "reason": "No significant text to embed",
                }],
            }

        # Build metadata payload for Qdrant
        metadata = {
            "source_url": source_url,  # <--- Using the fallback URL
            "platform": normalized.get("platform", state.get("platform_type", "web")),
            "content_type": normalized.get("content_type", state.get("content_type", "html")),
            "title": normalized.get("title", "")[:200],
            "threat_score": normalized.get("threat_score", 0.0),
            "timestamp_scraped": normalized.get("timestamp_scraped", ""),
            "scan_id": state.get("scan_id", ""),
            "domain": normalized.get("network_intel", {}).get("domain", ""),
            "country": normalized.get("network_intel", {}).get("geolocation", {}).get("country", ""),
            "entity_count": len(normalized.get("extracted_entities", [])),
        }

        # Upsert into Qdrant
        vector_ids = qdrant_manager.upsert_document(
            text=body_text,
            metadata=metadata,
            doc_id=state.get("scan_id", ""),
        )

        duration_ms = int((time.time() - start) * 1000)

        return {
            "vector_ids": vector_ids,
            "processing_times": {"vectorizer": duration_ms},
            "logs": [{
                "node": "vectorizer",
                "status": "completed",
                "chunks_embedded": len(vector_ids),
                "text_length": len(body_text),
                "duration_ms": duration_ms,
            }],
        }

    except Exception as e:
        duration_ms = int((time.time() - start) * 1000)
        return {
            "vector_ids": [],
            "errors": [f"Vectorizer error: {str(e)}"],
            "processing_times": {"vectorizer": duration_ms},
            "logs": [{"node": "vectorizer", "status": "failed", "error": str(e)}],
        }
