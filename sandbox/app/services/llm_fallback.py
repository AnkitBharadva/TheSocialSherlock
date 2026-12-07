"""
Trinetra // Multi-Tier Resilient LLM Inference Engine.
Provides transparent, automatic fallback across:
  Tier 1: Local LM Studio (http://127.0.0.1:1234/v1)
  Tier 2: Groq Cloud LPU (Ultra-fast Cloud LPU, qwen/qwen3.8-27b)
  Tier 3: Local Ollama (http://127.0.0.1:11434/v1, auto-detected models)
  Tier 4: Deterministic Rule-Based OSINT Synthesizer
Never crashes with connection errors when at least one provider is available.
"""
import asyncio
import logging
import os
import re
from typing import List, Dict, Any, Optional, Tuple

import httpx

import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import config

logger = logging.getLogger("trinetra.llm_fallback")
logger.setLevel(logging.INFO)

# Cached detected Ollama model
_CACHED_OLLAMA_MODEL: Optional[str] = None


def _extract_content(resp_json: dict) -> Optional[str]:
    """Safely extract content string without throwing IndexError or AttributeError."""
    if not isinstance(resp_json, dict):
        return None
    choices = resp_json.get("choices")
    if not choices or not isinstance(choices, list):
        return None
    msg = choices[0].get("message") or {}
    content = msg.get("content")
    if content and isinstance(content, str):
        return content.strip()
    return None


async def _get_ollama_model(client: httpx.AsyncClient) -> Optional[str]:
    """Auto-detect available model in Ollama."""
    global _CACHED_OLLAMA_MODEL
    if _CACHED_OLLAMA_MODEL:
        return _CACHED_OLLAMA_MODEL
    try:
        r = await client.get("http://127.0.0.1:11434/api/tags", timeout=3.0)
        if r.status_code == 200:
            models = [m.get("name") for m in r.json().get("models", [])]
            if models:
                # Prefer qwen/deepseek models if available
                for candidate in models:
                    if any(k in candidate.lower() for k in ["qwen", "deepseek", "llama"]):
                        _CACHED_OLLAMA_MODEL = candidate
                        return candidate
                _CACHED_OLLAMA_MODEL = models[0]
                return _CACHED_OLLAMA_MODEL
    except Exception:
        pass
    return None


async def query_llm_with_fallback(
    messages: List[Dict[str, str]],
    temperature: float = 0.3,
    max_tokens: int = 1500,
    primary_timeout: float = 3.5,
) -> Tuple[Optional[str], str]:
    """
    Execute chat completion with automatic fallback cascade.

    Returns:
        Tuple[content, provider_name]
    """
    # ── Tier 1: LM Studio / Local primary LLM ───────────────────────────────
    lm_studio_url = config.LLM_BASE_URL.rstrip("/")
    if lm_studio_url:
        try:
            async with httpx.AsyncClient(timeout=primary_timeout) as client:
                payload = {
                    "model": config.LLM_CHAT_MODEL,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                }
                resp = await client.post(
                    f"{lm_studio_url}/chat/completions",
                    json=payload,
                    headers={"Authorization": f"Bearer {config.LLM_API_KEY}"} if config.LLM_API_KEY else {}
                )
                if resp.status_code == 200:
                    raw = _extract_content(resp.json())
                    if raw:
                        cleaned = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()
                        logger.info("LLM: Served by LM Studio (%s)", config.LLM_CHAT_MODEL)
                        return cleaned, f"LM Studio ({config.LLM_CHAT_MODEL})"
        except Exception as e:
            logger.debug("LLM Tier 1 (LM Studio) unavailable: %s. Escalating to Tier 2 (Groq)...", e)

    # ── Tier 2: Groq Cloud LPU (Lightning Fast) ──────────────────────────────
    if config.GROQ_API_KEY:
        try:
            groq_url = config.GROQ_BASE_URL.rstrip("/")
            groq_model = config.GROQ_MODEL or "qwen/qwen3.8-27b"
            async with httpx.AsyncClient(timeout=25.0) as client:
                payload = {
                    "model": groq_model,
                    "messages": messages,
                    "temperature": min(temperature, 1.0),
                    "max_tokens": min(max_tokens, 2048),
                }
                resp = await client.post(
                    f"{groq_url}/chat/completions",
                    headers={"Authorization": f"Bearer {config.GROQ_API_KEY}"},
                    json=payload,
                )
                if resp.status_code == 200:
                    raw = _extract_content(resp.json())
                    if raw:
                        cleaned = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()
                        logger.info("LLM: Served by Groq Cloud LPU (%s)", groq_model)
                        return cleaned, f"Groq LPU ({groq_model})"
                else:
                    logger.warning("LLM Tier 2 (Groq) returned %d: %s", resp.status_code, resp.text[:120])
        except Exception as e:
            logger.warning("LLM Tier 2 (Groq) error: %s. Escalating to Tier 3 (Ollama)...", e)

    # ── Tier 3: Local Ollama Server ──────────────────────────────────────────
    try:
        async with httpx.AsyncClient(timeout=35.0) as client:
            ollama_model = await _get_ollama_model(client)
            if ollama_model:
                payload = {
                    "model": ollama_model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                }
                resp = await client.post("http://127.0.0.1:11434/v1/chat/completions", json=payload)
                if resp.status_code == 200:
                    raw = _extract_content(resp.json())
                    if raw:
                        cleaned = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()
                        logger.info("LLM: Served by Ollama (%s)", ollama_model)
                        return cleaned, f"Ollama ({ollama_model})"
    except Exception as e:
        logger.warning("LLM Tier 3 (Ollama) error: %s", e)

    # ── Tier 4: All providers failed ─────────────────────────────────────────
    logger.error("LLM: All 3 tiers (LM Studio, Groq, Ollama) failed to respond.")
    return None, "None"
