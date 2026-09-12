"""
Data Normalization Node — Formats all parsed outputs into a standardized JSON schema
with forensic sanitization applied before database storage.
Includes automatic language detection and translation to English.
"""
import os
import sys
import time
import hashlib
import logging
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import config
from app.graph.state import PipelineState
from app.utils.sanitizer import (
    sanitize_text, sanitize_html, sanitize_url,
    sanitize_json_value, compute_content_hash,
    detect_sql_injection, full_sanitize,
)

logger = logging.getLogger("normalizer")


# ─── Language Detection & Translation ────────────────────────────────────────

def detect_language(text: str) -> str:
    """Detect the language of a text string. Returns ISO 639-1 code."""
    try:
        from langdetect import detect
        # Need a reasonable sample to detect language
        sample = text[:3000]
        if len(sample.strip()) < 50:
            return "en"
        return detect(sample)
    except Exception:
        return "en"  # Default to English on failure


async def translate_to_english(text: str, source_lang: str) -> str:
    """
    Translate non-English text to English using the local LLM.
    Falls back to the original text if translation fails.
    """
    try:
        from langchain_openai import ChatOpenAI
        from langchain_core.messages import SystemMessage, HumanMessage

        llm = ChatOpenAI(
            base_url=config.LLM_BASE_URL,
            api_key=config.LLM_API_KEY,
            model=config.LLM_PIPELINE_MODEL,
            temperature=0.1,
            max_tokens=config.LLM_MAX_TOKENS,
            timeout=10.0,
        )

        # Chunk text if too long (LLM context limits)
        max_chunk = 6000  # ~1500 tokens
        chunks = [text[i:i + max_chunk] for i in range(0, len(text), max_chunk)]
        translated_parts = []

        for chunk in chunks[:5]:  # Max 5 chunks to avoid timeout
            messages = [
                SystemMessage(content=(
                    "You are a professional translator. Translate the following text "
                    f"from {source_lang} to English. Preserve all names, numbers, "
                    "dates, and factual details exactly. Output ONLY the translation, "
                    "no commentary or explanation."
                )),
                HumanMessage(content=chunk),
            ]
            response = await llm.ainvoke(messages)
            translated_parts.append(response.content)

        translated = "\n".join(translated_parts)
        logger.info("[Normalizer] Translated %d chars from %s to English", len(text), source_lang)
        return translated

    except Exception as e:
        logger.warning("[Normalizer] Translation failed (%s), keeping original: %s", source_lang, str(e))
        return text


async def detect_and_translate(text: str) -> tuple[str, str, bool]:
    """
    Detect language and translate if non-English.
    Returns: (text, detected_language, was_translated)
    """
    if not text or len(text.strip()) < 50:
        return text, "en", False

    lang = detect_language(text)
    if lang == "en":
        return text, "en", False

    logger.info("[Normalizer] Detected language: %s — translating to English", lang)
    translated = await translate_to_english(text, lang)
    return translated, lang, True



# ─── Normalized Output Schema ────────────────────────────────────────────────

async def build_normalized_output(state: PipelineState) -> dict:
    """
    Build the standardized JSON output from pipeline state.
    All fields are sanitized before inclusion.
    """
    current_url = state.get("current_url", "")
    platform = state.get("platform_type", "web")
    extracted_text = state.get("extracted_text", "")
    parsed_data = state.get("parsed_data", {})
    entities = state.get("extracted_entities", [])
    network_intel = state.get("network_intel", {})
    threat_indicators = state.get("threat_indicators", [])
    crawl_metadata = state.get("crawl_metadata", {})

    # ─── Language Detection & Translation ─────────────────────────────────
    detected_lang = "en"
    was_translated = False
    try:
        extracted_text, detected_lang, was_translated = await detect_and_translate(extracted_text)
    except Exception as e:
        logger.warning("[Normalizer] Translation step failed: %s", str(e))

    # ─── Sanitize all text fields ─────────────────────────────────────────
    sanitized_text = full_sanitize(extracted_text, "text")
    sanitized_url = sanitize_url(current_url) or current_url

    # Sanitize title
    title = ""
    if isinstance(parsed_data, dict):
        title = parsed_data.get("title", "")
    title = sanitize_text(title, max_length=500)

    # Sanitize entities
    sanitized_entities = []
    for entity in entities:
        sanitized_entities.append({
            "type": sanitize_text(str(entity.get("type", "")), max_length=50),
            "value": sanitize_text(str(entity.get("value", "")), max_length=2000),
        })

    # Sanitize network intel (remove potentially dangerous nested content)
    sanitized_net_intel = sanitize_json_value(network_intel) if network_intel else {}

    # ─── Compute threat score ─────────────────────────────────────────────
    threat_score = _compute_threat_score(
        threat_indicators, sanitized_entities, parsed_data, sanitized_text
    )

    # ─── Build media references ───────────────────────────────────────────
    raw_media = state.get("raw_media", {})
    media_refs = {
        "screenshot": bool(state.get("screenshot_b64")),
        "images": [sanitize_url(u) or u for u in raw_media.get("images", [])[:50]],
        "videos": [sanitize_url(u) or u for u in raw_media.get("videos", [])[:20]],
        "audio": [sanitize_url(u) or u for u in raw_media.get("audio", [])[:20]],
    }

    # ─── Assemble normalized output ───────────────────────────────────────
    normalized = {
        "source_url": sanitized_url,
        "platform": platform,
        "content_type": state.get("content_type", "html"),
        "title": title,
        "body_text": sanitized_text["content"],
        "extracted_entities": sanitized_entities,
        "media_refs": media_refs,
        "network_intel": sanitized_net_intel,
        "threat_indicators": threat_indicators,
        "threat_score": round(threat_score, 3),
        "content_hash": sanitized_text["hash"],
        "classification": {
            "content_type": state.get("content_type", "unknown"),
            "confidence": state.get("classification_confidence", 0.0),
        },
        "security_report": sanitized_text["security_report"],
        "timestamp_scraped": datetime.now(timezone.utc).isoformat(),
        "detected_language": detected_lang,
        "was_translated": was_translated,
        "crawl_metadata": {
            "method": crawl_metadata.get("method", "unknown"),
            "duration_ms": crawl_metadata.get("duration_ms", 0),
        },
        "processing_pipeline": {
            "nodes_executed": [log.get("node", "") for log in state.get("logs", [])],
            "total_errors": len(state.get("errors", [])),
            "processing_times": state.get("processing_times", {}),
        },
    }

    return normalized


def _compute_threat_score(
    threat_indicators: list,
    entities: list,
    parsed_data: dict,
    sanitized_text: dict,
) -> float:
    """
    Compute a 0.0–1.0 threat score based on multiple signals.
    Higher = more suspicious.
    """
    score = 0.0

    # Threat indicators from LLM
    score += min(len(threat_indicators) * 0.15, 0.5)

    # SQL injection detected
    sqli = sanitized_text.get("security_report", {}).get("sql_injection_detected", [])
    score += min(len(sqli) * 0.1, 0.3)

    # Suspicious entity types
    for entity in entities:
        etype = entity.get("type", "")
        if etype in ("btc_address", "eth_address"):
            score += 0.05
        if etype == "ip_address":
            score += 0.02

    # Forms on suspicious pages (phishing indicator)
    if isinstance(parsed_data, dict):
        forms = parsed_data.get("forms", [])
        for form in forms:
            inputs = form.get("inputs", [])
            password_fields = [i for i in inputs if i.get("type") == "password"]
            if password_fields:
                score += 0.2  # Login form = phishing risk

    return min(score, 1.0)


# ─── LangGraph Node Function ─────────────────────────────────────────────────

async def normalizer_node(state: PipelineState) -> dict:
    """
    LangGraph node: Normalize all parsed data into standardized JSON.
    Applies forensic sanitization and computes threat scores.
    """
    start = time.time()

    try:
        normalized = await build_normalized_output(state)
        content_hash = normalized.get("content_hash", "")

        duration_ms = int((time.time() - start) * 1000)

        return {
            "normalized_output": normalized,
            "content_hash": content_hash,
            "processing_times": {"normalizer": duration_ms},
            "logs": [{
                "node": "normalizer",
                "status": "completed",
                "threat_score": normalized.get("threat_score", 0),
                "entities_count": len(normalized.get("extracted_entities", [])),
                "duration_ms": duration_ms,
            }],
        }

    except Exception as e:
        duration_ms = int((time.time() - start) * 1000)
        return {
            "normalized_output": {},
            "content_hash": "",
            "errors": [f"Normalizer error: {str(e)}"],
            "processing_times": {"normalizer": duration_ms},
            "logs": [{"node": "normalizer", "status": "failed", "error": str(e)}],
        }
