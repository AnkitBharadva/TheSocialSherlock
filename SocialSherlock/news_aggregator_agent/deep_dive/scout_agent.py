"""
LLM Deep-Dive Scout & Autonomous Query Expansion Engine.
Assesses journalistic depth and generates targeted investigative search pivots.
"""

from __future__ import annotations
import json
import logging
import re
from typing import List, Dict, Optional, Any
import httpx

from news_aggregator_agent.config import config
from news_aggregator_agent.models.article import StoryCluster, ProcessedArticle

logger = logging.getLogger(__name__)


class DeepDiveScout:
    """
    Scout Agent: Evaluates story significance and generates specialized follow-up queries.
    Uses local Ollama (Qwen 8B / Qwen 2.5 7B) with Groq cloud LLM and heuristic fallbacks.
    """

    def __init__(self):
        self.ollama_url = f"{config.deep_dive.ollama_base_url}/api/generate"
        self.ollama_model = config.deep_dive.ollama_model
        self.groq_api_key = config.groq_api_key
        self.groq_model = config.deep_dive.groq_model

    def evaluate_story_depth(self, text: str, title: str) -> float:
        """
        Heuristic depth evaluation score [0.0 - 1.0] based on text volume,
        policy/legal vocabulary, institutional entities, and quote density.
        """
        if not text or len(text.strip()) < 100:
            return 0.20

        words = len(text.split())
        depth_score = 0.0

        # 1. Word count depth
        if words > 500:
            depth_score += 0.35
        elif words > 250:
            depth_score += 0.20
        else:
            depth_score += 0.10

        # 2. Institutional / policy keywords
        policy_signals = [
            "amendment", "bill", "court", "verdict", "investigation", "gazette",
            "enforcement", "ministry", "secretary", "summons", "affidavit", "fara",
            "fcra", "sanction", "parliament", "congress", "directorate", "policy"
        ]
        text_lower = text.lower()
        signal_count = sum(1 for s in policy_signals if s in text_lower)
        depth_score += min(0.35, signal_count * 0.07)

        # 3. Direct quotes & citations
        quotes_count = text.count('"') + text.count('“') + text.count('”')
        if quotes_count >= 4:
            depth_score += 0.15

        # 4. Multi-entity density
        named_entity_patterns = len(re.findall(r"\b[A-Z][a-z]+ [A-Z][a-z]+\b", text))
        if named_entity_patterns >= 3:
            depth_score += 0.15

        return round(min(1.0, depth_score), 2)

    async def generate_investigative_pivots(
        self,
        cluster: StoryCluster,
        sample_article_text: str
    ) -> List[str]:
        """
        Generate 3-5 specialized search queries to pull long-form investigative analysis,
        court filings, gazette notifications, and key personality statements.
        """
        title = cluster.canonical_title
        logger.info(f"Generating deep-dive investigative pivots for: '{title}'")

        # 1. Try Groq Cloud LLM (Priority)
        if self.groq_api_key:
            queries = await self._generate_with_groq(title, sample_article_text)
            if queries:
                return queries

        # 2. Try local Ollama (Fallback)
        queries = await self._generate_with_ollama(title, sample_article_text)
        if queries:
            return queries

        # 3. Heuristic / Deterministic Query Generator Fallback
        return self._generate_heuristic_pivots(title, sample_article_text)

    async def _resolve_active_model(self, client: httpx.AsyncClient) -> str:
        """Dynamically detect available model in Ollama if configured model fails."""
        try:
            r = await client.get(f"{config.deep_dive.ollama_base_url}/api/tags")
            if r.status_code == 200:
                models = r.json().get("models", [])
                if models:
                    names = [m.get("name") for m in models if m.get("name")]
                    if self.ollama_model in names:
                        return self.ollama_model
                    return names[0]
        except Exception:
            pass
        return self.ollama_model

    async def _generate_with_ollama(self, title: str, text: str) -> Optional[List[str]]:
        """Query local Ollama instance for structured JSON queries."""
        prompt = f"""You are a defense-grade intelligence analyst. Given the news headline and summary, generate 4 distinct, highly targeted web search queries to find deep investigative reports, government gazettes, regulatory filings, and statements from key personalities.

Headline: {title}
Summary excerpt: {text[:400]}

Return ONLY a JSON array of 4 search queries.
Example format:
["query 1", "query 2", "query 3", "query 4"]"""

        try:
            async with httpx.AsyncClient(timeout=35.0) as client:
                model_to_use = await self._resolve_active_model(client)
                resp = await client.post(
                    self.ollama_url,
                    json={
                        "model": model_to_use,
                        "prompt": prompt,
                        "stream": False,
                        "format": "json"
                    }
                )
                if resp.status_code == 200:
                    raw = resp.json().get("response", "")
                    parsed = json.loads(raw)
                    if isinstance(parsed, list) and len(parsed) >= 2:
                        return [q.strip() for q in parsed[:config.deep_dive.max_expansion_queries] if isinstance(q, str)]
                    elif isinstance(parsed, dict):
                        for k in ["queries", "search_queries", "pivots", "results"]:
                            if k in parsed and isinstance(parsed[k], list):
                                return [q.strip() for q in parsed[k][:config.deep_dive.max_expansion_queries] if isinstance(q, str) and q.strip()]
        except Exception as exc:
            logger.debug(f"Ollama Scout generation skipped or offline: {exc}")
        return None

    async def _generate_with_groq(self, title: str, text: str) -> Optional[List[str]]:
        """Query Groq Cloud LLM for JSON search queries."""
        try:
            from groq import AsyncGroq
            client = AsyncGroq(api_key=self.groq_api_key)

            prompt = f"""Headline: {title}
Context: {text[:400]}

Generate 4 specialized follow-up search queries to discover in-depth investigative reports, official gazettes, key actor statements, and legal filings.
Return JSON format: {{"queries": ["query 1", "query 2", "query 3", "query 4"]}}"""

            chat_completion = await client.chat.completions.create(
                messages=[
                    {"role": "system", "content": "You are an OSINT intelligence analyst assistant. Output JSON only."},
                    {"role": "user", "content": prompt}
                ],
                model=self.groq_model,
                response_format={"type": "json_object"},
                temperature=0.2,
            )
            raw = chat_completion.choices[0].message.content or "{}"
            data = json.loads(raw)
            if "queries" in data and isinstance(data["queries"], list):
                return [q.strip() for q in data["queries"][:config.deep_dive.max_expansion_queries]]
        except Exception as exc:
            logger.debug(f"Groq Scout generation skipped: {exc}")
        return None

    def _generate_heuristic_pivots(self, title: str, text: str) -> List[str]:
        """Deterministic heuristic query generation based on extracted keywords."""
        clean_title = re.sub(r"[^\w\s-]", "", title).strip()
        words = [
            w for w in clean_title.split()
            if len(w) > 2 and w.lower() not in {"this", "that", "with", "from", "after", "says", "gets", "google", "news", "home", "latest", "breaking"}
        ]
        core_topic = " ".join(words[:5]) if words else clean_title

        return [
            f"{core_topic} full text gazette notification legal analysis",
            f"{core_topic} official statements ministry spokesperson response",
            f"{core_topic} investigative report background analysis",
            f"{core_topic} court petition high court supreme court"
        ][:config.deep_dive.max_expansion_queries]
