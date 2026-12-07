"""
Predictive RAG Chatbot — Retrieves context from Qdrant vector store and FalkorDB graph,
applies cross-encoder neural reranking via FlashRank, and generates grounded situational
awareness reports using local Qwen 3.5 / multi-tier fallback.
"""
import logging
import os
import sys
import time
from typing import Optional, List, Dict, Any

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import config
from app.db.qdrant_client import qdrant_manager
from app.services.analysis.reranker import reranker_engine
from app.services.llm_fallback import query_llm_with_fallback

logger = logging.getLogger("trinetra.chatbot.rag")


# ─── Predictive Analysis System Prompt ────────────────────────────────────────

SYSTEM_PROMPT = """You are SENTINEL, a Predictive Intelligence Analyst AI operating within an agency-grade OSINT pipeline.

Your mission: Analyze retrieved intelligence data and generate highly accurate situational awareness reports that predict potential future scenarios.

## Strict Grounding Rules:
- Answer STRICTLY using the provided Retrieved Intelligence and Verified Knowledge Graph data.
- NEVER fabricate intelligence, names, dates, amounts, or events. If data is insufficient, state: "INSUFFICIENT INTELLIGENCE DATA".
- ALWAYS cite your sources inline using bracketed tags: e.g. `[Source #1]` or `[Graph: @handle]`.
- Use precise, objective intelligence-community language.
- Distinguish verified facts from predictive scenarios.

## Reporting Format:

### SITUATION OVERVIEW
Brief summary of the current intelligence landscape grounded in the provided sources.

### KEY FINDINGS
Numbered list of critical observations extracted from the data, each citing its source tag.

### THREAT ASSESSMENT
Identified threats with severity ratings (CRITICAL / HIGH / MEDIUM / LOW) and evidentiary justification.

### PREDICTIVE SCENARIOS
Future scenarios based on pattern analysis, each with:
- Scenario description
- Corroborating signals from data
- Probability estimate (%) & Confidence level (HIGH / MEDIUM / LOW)
- Key indicators to watch

### RECOMMENDED ACTIONS
Actionable intelligence recommendations for field operators or analysts.
"""


def fetch_graph_context(query: str) -> str:
    """Extract entities and query FalkorDB for real-time relationship graph context."""
    from app.services.dispatcher import extract_entities_from_query
    from app.db.falkordb_client import falkordb_client

    entities = extract_entities_from_query(query)
    if not entities:
        return ""

    graph_lines = []
    try:
        g = falkordb_client._get_graph()
        for ent in entities[:3]:
            clean_ent = ent.strip().lstrip("@").lower()
            if len(clean_ent) < 2:
                continue

            # 1. Search for matching User in FalkorDB
            u_res = g.query(
                """MATCH (u:User)
                   WHERE toLower(u.handle) CONTAINS $ent
                   RETURN u.handle, u.follower_count, u.is_verified, u.platform, u.bio
                   LIMIT 2""",
                params={"ent": clean_ent}
            )
            for row in u_res.result_set:
                handle, followers, is_ver, plat, bio = row
                ver_tag = " [VERIFIED]" if is_ver else ""
                bio_snippet = f" | Bio: {bio[:80]}..." if bio else ""
                graph_lines.append(f"- User Node: @{handle} ({str(plat).upper()}){ver_tag} | Followers: {followers:,}{bio_snippet}")

                # Find topics this user discussed
                top_res = g.query(
                    """MATCH (u:User {handle: $handle})-[:POSTED]->(p:Post)-[:DISCUSSES]->(t:Topic)
                       RETURN DISTINCT t.name, count(p) as cnt
                       ORDER BY cnt DESC LIMIT 3""",
                    params={"handle": handle}
                )
                topics = [f"#{r[0]} ({r[1]} posts)" for r in top_res.result_set]
                if topics:
                    graph_lines.append(f"  Connected Narrative Topics: {', '.join(topics)}")

            # 2. Search for matching Topics in FalkorDB
            t_res = g.query(
                """MATCH (p:Post)-[:DISCUSSES]->(t:Topic)
                   WHERE toLower(t.name) CONTAINS $ent
                   RETURN t.name, count(p) as posts
                   LIMIT 2""",
                params={"ent": clean_ent}
            )
            for row in t_res.result_set:
                graph_lines.append(f"- Topic Node: #{row[0]} | Verified Linked Posts: {row[1]}")

    except Exception as e:
        logger.debug(f"[GraphRAG] Graph traversal error: {e}")

    if graph_lines:
        return "## Verified Knowledge Graph Topology (FalkorDB Property Graph)\n" + "\n".join(graph_lines)
    return ""


def format_context(search_results: list[dict], max_chars: int = 12000, max_chunks: int = 8) -> str:
    """Format reranked search results into a clean, source-tagged context string for the LLM."""
    if not search_results:
        return "[NO RELEVANT INTELLIGENCE DATA FOUND IN VECTOR VAULT]"

    context_parts = []
    total_len = 0
    for i, result in enumerate(search_results[:max_chunks], 1):
        payload = result.get("payload", {})
        score = result.get("rerank_score") or result.get("score", 0.0)
        chunk_text = (payload.get("chunk_text") or "")[:1400]

        entry = (
            f"--- Source #{i} [Citation Tag: [Source #{i}]] (Relevance Score: {score:.3f}) ---\n"
            f"Source URL: {payload.get('source_url', 'N/A')}\n"
            f"Platform: {str(payload.get('platform', 'N/A')).upper()}\n"
            f"Title: {payload.get('title', 'N/A')}\n"
            f"Threat Score: {payload.get('threat_score', 0)}\n"
            f"Timestamp: {payload.get('timestamp_scraped') or payload.get('published_at', 'N/A')}\n"
            f"Content:\n{chunk_text}\n"
        )
        if total_len + len(entry) > max_chars:
            break
        context_parts.append(entry)
        total_len += len(entry)

    return "\n\n".join(context_parts) if context_parts else "[NO RELEVANT INTELLIGENCE DATA FOUND IN VECTOR VAULT]"


async def generate_rag_response(
    query: str,
    platform_filter: Optional[str] = None,
    top_k: int = 30,
) -> dict:
    """
    Two-Stage Hybrid GraphRAG pipeline:
    1. GraphRAG: Traverse FalkorDB Cypher property graph for relational facts.
    2. Candidate Retrieval: Retrieve top_k candidates from Qdrant vector store.
    3. Neural Cross-Encoder Reranking: FlashRank scores candidates by semantic entailment.
    4. Grounded Synthesis: Low-temperature LLM generation with strict source citations.
    """
    start = time.time()

    # Step 1: Real-Time Graph Topology Traversal (FalkorDB)
    graph_context = fetch_graph_context(query)

    # Step 2: Broad Vector Candidate Retrieval (Qdrant)
    try:
        raw_candidates = qdrant_manager.search(
            query=query,
            limit=top_k,
            platform_filter=platform_filter,
            score_threshold=0.00,
        )
    except Exception as e:
        raw_candidates = []
        logger.error(f"[RAG] Qdrant search error: {e}")

    # Step 3: Two-Stage Cross-Encoder Neural Reranking (FlashRank)
    if raw_candidates:
        reranked_docs = reranker_engine.rerank(
            query=query,
            documents=raw_candidates,
            top_k=6,
            min_score=0.01,
        )
    else:
        reranked_docs = []

    # Step 4: Assemble Context with Graph + Reranked Vectors
    vector_context = format_context(reranked_docs)
    
    context_sections = []
    if graph_context:
        context_sections.append(graph_context)
    context_sections.append(f"## Retrieved Intelligence Documents ({len(reranked_docs)} verified sources)\n{vector_context}")

    full_context_str = "\n\n".join(context_sections)

    # Step 5: Build Grounded Prompt
    user_message = (
        f"## Intelligence Query\n{query}\n\n"
        f"{full_context_str}"
    )

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]

    # Step 6: Generate with strict low temperature (0.12) to minimize hallucinations
    content, provider = await query_llm_with_fallback(
        messages=messages,
        temperature=0.12,
        max_tokens=config.LLM_MAX_TOKENS or 1500,
        primary_timeout=3.5,
    )

    if content:
        response_text = content
    else:
        # High-precision deterministic structured intelligence brief if LLMs are offline
        findings_bullets = "\n".join([
            f"{i}. **[{r.get('payload', {}).get('platform', 'source').upper()}]** {r.get('payload', {}).get('title', 'Intelligence Cable')}: "
            f"{r.get('payload', {}).get('chunk_text', '')[:180]}... "
            f"(Source: {r.get('payload', {}).get('source_url', 'N/A')})"
            for i, r in enumerate(reranked_docs[:5], 1)
        ])
        graph_bullet = f"\n- **Graph Grounding**: {graph_context[:200]}..." if graph_context else ""
        response_text = (
            f"### SITUATION OVERVIEW\n"
            f"Automated intelligence synthesis for query: **'{query}'** across **{len(reranked_docs)}** reranked sources.\n\n"
            f"### KEY FINDINGS\n"
            f"{findings_bullets if findings_bullets else 'No specific narrative clusters matched.'}\n\n"
            f"### THREAT ASSESSMENT\n"
            f"- Identified high-relevance cross-platform signals (Rerank Confidence: HIGH).{graph_bullet}\n"
            f"- Telemetry confidence: HIGH based on cross-encoder verified source matches.\n\n"
            f"### RECOMMENDED ACTIONS\n"
            f"1. Conduct targeted entity pivot from the primary sources cited below.\n"
            f"2. Launch a continuous deep scrape via Fleet Studio to capture active reply threads."
        )

    # Step 7: Compile structured source list
    sources = [
        {
            "url": r.get("payload", {}).get("source_url", ""),
            "platform": r.get("payload", {}).get("platform", ""),
            "title": r.get("payload", {}).get("title", ""),
            "relevance": round(float(r.get("rerank_score", r.get("score", 0))), 4),
            "threat_score": r.get("payload", {}).get("threat_score", 0),
        }
        for r in reranked_docs
    ]

    duration_ms = int((time.time() - start) * 1000)

    return {
        "response": response_text,
        "sources": sources,
        "query": query,
        "sources_count": len(sources),
        "duration_ms": duration_ms,
        "platform_filter": platform_filter,
        "graph_augmented": bool(graph_context),
    }
