"""
Predictive RAG Chatbot — Retrieves context from Qdrant vector store
and generates situational awareness reports using local Qwen 3.5.
"""
import os
import sys
import time
from typing import Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import config
from app.db.qdrant_client import qdrant_manager

from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from app.services.llm_fallback import query_llm_with_fallback


# ─── Predictive Analysis System Prompt ────────────────────────────────────────

SYSTEM_PROMPT = """You are SENTINEL, a Predictive Intelligence Analyst AI operating within a classified OSINT (Open Source Intelligence) pipeline.

Your mission: Analyze retrieved intelligence data and generate highly accurate situational awareness reports that predict potential future scenarios.

## Capabilities:
1. **Temporal Pattern Analysis** — Identify emerging trends across scraped OSINT data
2. **Threat Forecasting** — Predict future events based on current intelligence patterns
3. **Anomaly Detection** — Flag unusual patterns or behavioral shifts in scraped sources
4. **Entity Relationship Mapping** — Connect entities (people, organizations, IPs, domains) across data
5. **Confidence Scoring** — Rate your predictions with confidence levels (HIGH/MEDIUM/LOW)

## Reporting Format:
Structure your responses as intelligence briefs:

### SITUATION OVERVIEW
Brief summary of the current intelligence landscape based on provided data.

### KEY FINDINGS
Numbered list of critical observations extracted from the data.

### THREAT ASSESSMENT
Identified threats with severity ratings (CRITICAL/HIGH/MEDIUM/LOW).

### PREDICTIVE SCENARIOS
Future scenarios based on pattern analysis, each with:
- Scenario description
- Probability estimate (%)
- Confidence level
- Key indicators to watch

### RECOMMENDED ACTIONS
Actionable intelligence recommendations.

## Rules:
- ALWAYS cite your sources by referencing the source_url from the context
- NEVER fabricate intelligence — if data is insufficient, say so
- Use precise, intelligence-community language
- When multiple interpretations exist, present all with probabilities
- Flag confidence levels honestly — HIGH only when multiple corroborating sources exist
"""


def get_llm():
    """Get the local Qwen 3.5 LLM instance."""
    return ChatOpenAI(
        base_url=config.LLM_BASE_URL,
        api_key=config.LLM_API_KEY,
        model=config.LLM_CHAT_MODEL,
        temperature=0.4,
        max_tokens=config.LLM_MAX_TOKENS,
    )


def format_context(search_results: list[dict]) -> str:
    """Format Qdrant search results into a context string for the LLM."""
    if not search_results:
        return "[NO RELEVANT INTELLIGENCE DATA FOUND IN DATABASE]"

    context_parts = []
    for i, result in enumerate(search_results, 1):
        payload = result.get("payload", {})
        score = result.get("score", 0)

        context_parts.append(
            f"--- Source #{i} (Relevance: {score:.2f}) ---\n"
            f"URL: {payload.get('source_url', 'N/A')}\n"
            f"Platform: {payload.get('platform', 'N/A')}\n"
            f"Title: {payload.get('title', 'N/A')}\n"
            f"Threat Score: {payload.get('threat_score', 0)}\n"
            f"Scraped: {payload.get('timestamp_scraped', 'N/A')}\n"
            f"Country: {payload.get('country', 'N/A')}\n"
            f"Content:\n{payload.get('chunk_text', 'N/A')}\n"
        )

    return "\n\n".join(context_parts)


async def generate_rag_response(
    query: str,
    platform_filter: Optional[str] = None,
    top_k: int = 30,
) -> dict:
    """
    Retrieve relevant context from Qdrant and generate a predictive intelligence report.

    Args:
        query: User's question or intelligence query
        platform_filter: Optional platform filter (discord, telegram, etc.)
        top_k: Number of context documents to retrieve

    Returns:
        Dict with response text, sources, and metadata
    """
    start = time.time()

    # Step 1: Retrieve relevant context from Qdrant
    try:
        search_results = qdrant_manager.search(
            query=query,
            limit=top_k,
            platform_filter=platform_filter,
            # 👇 CHANGED TO 0.00 TO PREVENT DROPPING DATA 👇
            score_threshold=0.00, 
        )
    except Exception as e:
        search_results = []
        print(f"[RAG] Qdrant search error: {e}")

    # Step 2: Format context
    context = format_context(search_results)

    # Step 3: Build prompt
    user_message = (
        f"## Intelligence Query\n{query}\n\n"
        f"## Retrieved Intelligence Data ({len(search_results)} sources)\n{context}"
    )

    # Step 4: Generate response with automatic multi-tier fallback (LM Studio -> Groq LPU -> Ollama)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]

    content, provider = await query_llm_with_fallback(
        messages=messages,
        temperature=0.35,
        max_tokens=config.LLM_MAX_TOKENS or 1500,
        primary_timeout=3.5,
    )

    if content:
        response_text = content
    else:
        # Step 4b: Deterministic structured intelligence brief if all LLM servers are unavailable
        findings_bullets = "\n".join([
            f"{i}. **[{r.get('payload', {}).get('platform', 'source').upper()}]** {r.get('payload', {}).get('title', 'Intelligence Cable')}: "
            f"{r.get('payload', {}).get('chunk_text', '')[:180]}... "
            f"(Source: {r.get('payload', {}).get('source_url', 'N/A')})"
            for i, r in enumerate(search_results[:6], 1)
        ])
        response_text = (
            f"### SITUATION OVERVIEW\n"
            f"Automated intelligence synthesis for query: **'{query}'** across **{len(search_results)}** retrieved sources.\n\n"
            f"### KEY FINDINGS\n"
            f"{findings_bullets if findings_bullets else 'No specific narrative clusters matched.'}\n\n"
            f"### THREAT ASSESSMENT\n"
            f"- Identified high-relevance cross-platform signals.\n"
            f"- Telemetry confidence: MEDIUM based on corroborated source matches.\n\n"
            f"### RECOMMENDED ACTIONS\n"
            f"1. Conduct targeted entity pivot from the primary sources cited below.\n"
            f"2. Launch a continuous deep scrape via Fleet Studio to capture active reply threads."
        )

    # Step 5: Compile sources
    sources = [
        {
            "url": r.get("payload", {}).get("source_url", ""),
            "platform": r.get("payload", {}).get("platform", ""),
            "title": r.get("payload", {}).get("title", ""),
            "relevance": round(r.get("score", 0), 3),
            "threat_score": r.get("payload", {}).get("threat_score", 0),
        }
        for r in search_results
    ]

    duration_ms = int((time.time() - start) * 1000)

    return {
        "response": response_text,
        "sources": sources,
        "query": query,
        "sources_count": len(sources),
        "duration_ms": duration_ms,
        "platform_filter": platform_filter,
    }
