"""
LLM Classification Node — Uses local Qwen 3.5 to analyze raw crawled content
and determine the appropriate parsing strategy via LangGraph conditional routing.
"""
import os
import sys
import time
import json
from typing import Literal

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import config
from app.graph.state import PipelineState

from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage


# ─── Local LLM Client ────────────────────────────────────────────────────────

def get_llm():
    """Get a ChatOpenAI instance pointed at the local Qwen 3.5 server."""
    return ChatOpenAI(
        base_url=config.LLM_BASE_URL,
        api_key=config.LLM_API_KEY,
        model=config.LLM_PIPELINE_MODEL,
        temperature=config.LLM_TEMPERATURE,
        max_tokens=config.LLM_MAX_TOKENS,
        timeout=8.0,
    )


# ─── Classification Prompt ───────────────────────────────────────────────────

CLASSIFICATION_SYSTEM_PROMPT = """You are a content classification agent in an OSINT intelligence pipeline.
Your job is to analyze raw scraped content and classify it to route it to the correct parsing node.

Respond ONLY with valid JSON — no markdown, no explanation, no wrapping.

JSON Schema:
{
    "content_type": "html" | "image" | "video" | "audio" | "pdf" | "mixed",
    "confidence": 0.0 to 1.0,
    "routing_decision": "parse_html" | "parse_ocr" | "parse_video",
    "threat_indicators": ["list of suspicious patterns found"],
    "summary": "One-line description of what this content is"
}

Rules:
- "html": Standard web pages, articles, forum posts, social media text content → route to "parse_html"
- "image": Content dominated by images, screenshots, infographics → route to "parse_ocr"
- "video": Pages with embedded video/audio as primary content (YouTube, etc.) → route to "parse_video"
- "audio": Audio-only content (podcasts, voice messages) → route to "parse_video"
- "pdf": PDF documents → route to "parse_ocr"
- "mixed": Pages with significant amounts of both text AND media → route to "parse_html" (text first, media later)

Threat indicators to look for:
- Phishing patterns (login forms on non-standard domains, urgency language)
- Malware distribution (suspicious downloads, obfuscated scripts)
- Data leaks (exposed credentials, PII patterns)
- Propaganda / disinformation markers
- Dark web marketplace patterns
"""


def _build_classification_input(state: PipelineState) -> str:
    """Build the input text for classification from state."""
    parts = []

    url = state.get("current_url", "unknown")
    platform = state.get("platform_type", "unknown")
    parts.append(f"URL: {url}")
    parts.append(f"Platform: {platform}")

    # Include a sample of the HTML (truncated to avoid token limits)
    raw_html = state.get("raw_html", "")
    if raw_html:
        # Truncate to ~2000 chars for classification
        html_sample = raw_html[:2000]
        parts.append(f"\n--- RAW HTML SAMPLE (first 2000 chars) ---\n{html_sample}")

    # Include markdown content
    raw_md = state.get("raw_markdown", "")
    if raw_md:
        md_sample = raw_md[:1500]
        parts.append(f"\n--- MARKDOWN CONTENT (first 1500 chars) ---\n{md_sample}")

    # Media info
    raw_media = state.get("raw_media", {})
    if raw_media:
        img_count = len(raw_media.get("images", []))
        vid_count = len(raw_media.get("videos", []))
        aud_count = len(raw_media.get("audio", []))
        parts.append(f"\nMedia found: {img_count} images, {vid_count} videos, {aud_count} audio files")

    # Network intel summary
    net_intel = state.get("network_intel", {})
    if net_intel:
        parts.append(f"\nDomain: {net_intel.get('domain', 'N/A')}")
        parts.append(f"IP: {net_intel.get('ip', 'N/A')}")
        geo = net_intel.get("geolocation", {})
        if geo:
            parts.append(f"Geo: {geo.get('country', 'N/A')}, {geo.get('city', 'N/A')}")

    return "\n".join(parts)


# ─── LangGraph Node Function ─────────────────────────────────────────────────

async def classifier_node(state: PipelineState) -> dict:
    """
    LangGraph node: Classify content type using local Qwen 3.5 LLM.
    Determines routing to the appropriate parser node.
    """
    start = time.time()
    platform = state.get("platform_type", "web")

    # Fast bypass for direct social platforms: social content always routes to parse_html
    if platform in ("telegram", "instagram", "twitter", "reddit", "facebook"):
        return {
            "content_type": "html",
            "classification_confidence": 1.0,
            "routing_decision": "parse_html",
            "threat_indicators": [],
            "processing_times": {"classifier": 1},
            "logs": [{
                "node": "classifier",
                "status": "completed",
                "content_type": "html",
                "confidence": 1.0,
                "routing": "parse_html",
                "duration_ms": 1,
                "message": f"Direct social platform ({platform}) fast-routed to parse_html"
            }],
        }

    try:
        llm = get_llm()
        input_text = _build_classification_input(state)

        messages = [
            SystemMessage(content=CLASSIFICATION_SYSTEM_PROMPT),
            HumanMessage(content=input_text),
        ]

        response = await llm.ainvoke(messages)
        response_text = response.content.strip()

        # Parse JSON response (handle potential markdown wrapping)
        if response_text.startswith("```"):
            response_text = response_text.split("```")[1]
            if response_text.startswith("json"):
                response_text = response_text[4:]
            response_text = response_text.strip()

        classification = json.loads(response_text)

        duration_ms = int((time.time() - start) * 1000)

        return {
            "content_type": classification.get("content_type", "html"),
            "classification_confidence": classification.get("confidence", 0.5),
            "routing_decision": classification.get("routing_decision", "parse_html"),
            "threat_indicators": classification.get("threat_indicators", []),
            "processing_times": {"classifier": duration_ms},
            "logs": [{
                "node": "classifier",
                "status": "completed",
                "content_type": classification.get("content_type"),
                "confidence": classification.get("confidence"),
                "routing": classification.get("routing_decision"),
                "duration_ms": duration_ms,
            }],
        }

    except json.JSONDecodeError as e:
        # LLM returned non-JSON; fall back to HTML parsing
        duration_ms = int((time.time() - start) * 1000)
        return {
            "content_type": "html",
            "classification_confidence": 0.3,
            "routing_decision": "parse_html",
            "threat_indicators": [],
            "errors": [f"Classifier JSON parse error: {str(e)}. Defaulting to HTML."],
            "processing_times": {"classifier": duration_ms},
            "logs": [{"node": "classifier", "status": "fallback", "error": str(e)}],
        }

    except Exception as e:
        # LLM unreachable or other error; fall back to HTML parsing
        duration_ms = int((time.time() - start) * 1000)
        return {
            "content_type": "html",
            "classification_confidence": 0.1,
            "routing_decision": "parse_html",
            "threat_indicators": [],
            "errors": [f"Classifier error: {str(e)}. Is LM Studio running? Defaulting to HTML."],
            "processing_times": {"classifier": duration_ms},
            "logs": [{"node": "classifier", "status": "failed", "error": str(e)}],
        }
