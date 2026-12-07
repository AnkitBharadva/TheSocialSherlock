"""
Trinetra // Tier 3 Cognitive LLM Sentiment Arbiter.
Uses local Qwen 3.5 via OpenAI-compatible endpoint (LM Studio / Ollama)
for high-order cognitive arbitration, socio-political subtext, subtle satire,
and resolving severe conflicts between Tier 1 and Tier 2.
"""
import asyncio
import json
import logging
import os
import re
import sys
from typing import Dict, Any, Optional

import httpx

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import config

logger = logging.getLogger("trinetra.llm_arbiter")

ARBITER_SYSTEM_PROMPT = """You are an expert Social Media Intelligence & Narrative Analyst specializing in psychological sentiment, sarcasm, and ideological framing.
Your task is to analyze the provided social media post or comment and return a strictly formatted JSON object with calibrated emotion scores.

Emotion Dimensions to evaluate (all values 0.0 to 1.0):
1. sarcasm: Irony, mockery, cynicism, satirical praise
2. anxiety: Fear, panic, threat perception, crisis warning
3. excitement: Hype, enthusiasm, triumph, viral celebration
4. supportive: Endorsement, loyalty, constructive praise, solidarity
5. against: Dissent, opposition, boycott, hostility, criticism

Return ONLY a valid JSON object matching this schema:
{
  "sentiment_score": <float between -1.0 and 1.0>,
  "primary_emotion": "<sarcasm|anxiety|excitement|supportive|against|neutral>",
  "emotion_scores": {
    "sarcasm": <float 0.0-1.0>,
    "anxiety": <float 0.0-1.0>,
    "excitement": <float 0.0-1.0>,
    "supportive": <float 0.0-1.0>,
    "against": <float 0.0-1.0>
  },
  "rationale": "<brief 1-sentence explanation of subtext or irony>"
}
Do NOT include markdown formatting, code blocks, or extra text."""


class LLMSentimentArbiter:
    """Tier 3 Cognitive Arbiter for nuanced text and tier conflict resolution."""

    def __init__(self):
        self.semaphore = asyncio.Semaphore(2)  # Prevent overloading local LLM
        self._cache: Dict[str, Dict[str, Any]] = {}

    async def arbitrate(
        self,
        text: str,
        tier1_result: Optional[Dict[str, Any]] = None,
        tier2_result: Optional[Dict[str, Any]] = None,
        context: str = "",
    ) -> Optional[Dict[str, Any]]:
        """
        Arbitrate ambiguous or conflicting sentiment using local LLM.
        Returns parsed sentiment dict or None on failure/offline.
        """
        if not text or not text.strip():
            return None

        # Check if Tier 3 is enabled
        if not getattr(config, "LLM_SENTIMENT_ENABLED", True):
            return None

        # Simple prompt cache key
        cache_key = f"{text.strip()[:150]}_{context[:50]}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        user_content = f"Text to analyze: \"{text.strip()}\"\n"
        if context:
            user_content += f"Context / Discussion Topic: \"{context.strip()}\"\n"
        if tier1_result:
            user_content += f"Rule Engine Signal: Sentiment={tier1_result.get('sentiment_score')}, Primary={tier1_result.get('primary_emotion')}\n"
        if tier2_result:
            user_content += f"Neural Transformer Signal: Sentiment={tier2_result.get('sentiment_score')}, Primary={tier2_result.get('primary_emotion')}\n"

        messages = [
            {"role": "system", "content": ARBITER_SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ]

        async with self.semaphore:
            try:
                base_url = config.LLM_BASE_URL.rstrip("/")
                if not base_url:
                    return None

                async with httpx.AsyncClient(timeout=4.5) as client:
                    resp = await client.post(
                        f"{base_url}/chat/completions",
                        json={
                            "model": config.LLM_CHAT_MODEL,
                            "messages": messages,
                            "temperature": 0.15,
                            "max_tokens": 250,
                        },
                        headers={"Authorization": f"Bearer {config.LLM_API_KEY}"} if config.LLM_API_KEY else {},
                    )

                    if resp.status_code != 200:
                        return None

                    raw_content = resp.json()["choices"][0]["message"]["content"].strip()
                    # Clean think tags if reasoning model
                    cleaned = re.sub(r"<think>.*?</think>", "", raw_content, flags=re.DOTALL).strip()

                    # Extract JSON substring
                    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
                    if not match:
                        return None

                    parsed = json.loads(match.group(0))

                    result = {
                        "sentiment_score": round(max(min(float(parsed.get("sentiment_score", 0.0)), 1.0), -1.0), 3),
                        "primary_emotion": str(parsed.get("primary_emotion", "neutral")).lower(),
                        "emotion_scores": {
                            "sarcasm": round(float(parsed.get("emotion_scores", {}).get("sarcasm", 0.0)), 3),
                            "anxiety": round(float(parsed.get("emotion_scores", {}).get("anxiety", 0.0)), 3),
                            "excitement": round(float(parsed.get("emotion_scores", {}).get("excitement", 0.0)), 3),
                            "supportive": round(float(parsed.get("emotion_scores", {}).get("supportive", 0.0)), 3),
                            "against": round(float(parsed.get("emotion_scores", {}).get("against", 0.0)), 3),
                        },
                        "confidence": 0.95,
                        "tier_provenance": "TIER_3_LLM",
                        "rationale": parsed.get("rationale", ""),
                    }

                    # Cache result (LRU-lite: limit cache to 200 entries)
                    if len(self._cache) > 200:
                        self._cache.pop(next(iter(self._cache)))
                    self._cache[cache_key] = result
                    return result

            except Exception as e:
                logger.debug("[Tier 3 LLM] Arbitration unavailable (%s). Falling back gracefully.", e)
                return None


# Singleton instance
llm_sentiment_arbiter = LLMSentimentArbiter()
