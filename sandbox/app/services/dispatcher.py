"""
Trinetra // AI Query Dispatcher & Target Expander.
Uses LM Studio (Qwen 3.5) to expand any user prompt into a high-precision
multi-platform OSINT collection matrix (News queries, subreddits, hashtags,
entities to track, and temporal search windows).
"""
import json
import logging
import re
from typing import Dict, List, Any, Optional

import httpx

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import config

logger = logging.getLogger("trinetra.dispatcher")

DISPATCHER_PROMPT = """You are SHERLOCK-DISPATCH, a senior social media and defense intelligence mission planner.
Given a raw user query or intelligence prompt, analyze it and expand it into an actionable multi-platform data collection matrix.
CRITICAL INSTRUCTION: If the raw query describes a relationship, connection, or nexus between multiple entities (e.g. "X connection with Y", "A and B nexus", "C meeting with D"), you MUST extract ALL distinct individuals or organizations as separate key_entities, and create targeted search queries for each individual entity as well as their combined nexus. NEVER drop one of the entities!

Respond ONLY with a valid JSON object with EXACTLY the following structure (no markdown fences, no explanatory text):
{
  "summary": "Brief 1-sentence mission objective",
  "news_queries": ["2-4 precise Google News / RSS search query strings"],
  "reddit_subreddits": ["3-5 relevant subreddit names without r/ prefix, e.g. technology, geopolitics, india, pakistan"],
  "reddit_queries": ["2-3 search terms for Reddit, containing full names of entities"],
  "x_hashtags": ["3-5 relevant hashtags with #, e.g. #ShahzadBhatti, #AbidJutt"],
  "x_accounts": ["2-4 relevant authority/journalist/agency handles with @ if known"],
  "target_accounts": {
    "x_handle": "exact X/Twitter username without @ if entity is a person (e.g. narendramodi, elonmusk)",
    "instagram_handle": "exact Instagram username without @ if entity is a person"
  },
  "youtube_queries": ["2-3 video search terms"],
  "key_entities": [
    {"name": "Entity Name", "type": "person|organization|location|technology"}
  ],
  "threat_keywords": ["3-5 high-urgency keywords for anomaly/hostility detection"],
  "dork_queries": ["3-5 advanced Google OSINT search operators, e.g. site:gov.in filetype:pdf \"query\", filetype:pdf \"internal report\" \"query\", site:pastebin.com \"query\""]
}

Raw User Query: {query}
"""


def generate_person_handles(name: str) -> Dict[str, str]:
    """Generate candidate social media username slugs for a person."""
    clean = re.sub(r'[^a-zA-Z0-9\s]', '', name).strip().lower()
    words = clean.split()
    if not words:
        return {}
    slug_joined = "".join(words)
    slug_underscore = "_".join(words)
    return {
        "x_handle": slug_joined,
        "instagram_handle": slug_joined,
        "facebook_handle": slug_joined,
        "reddit_user": slug_underscore or slug_joined,
        "x_handle_alt": slug_underscore,
    }


def extract_entities_from_query(raw_query: str) -> List[str]:
    """
    Extract meaningful multi-word entity search terms from a natural language query.
    e.g. 'abid jutt connection with shahzad bhatti' -> ['abid jutt', 'shahzad bhatti']
    """
    cleaned = raw_query.strip()
    if not cleaned:
        return []

    # Split on common relational connector phrases
    split_pattern = re.compile(
        r'\b(?:connection\s+(?:with|between)|nexus\s+(?:between|with)|relationship\s+(?:with|between)|'
        r'relations\s+(?:with|between)|links?\s+(?:with|to)|meeting\s+with|associated\s+with|'
        r'versus|vs\.?|against|and|with)\b',
        re.IGNORECASE
    )
    segments = [s.strip() for s in split_pattern.split(cleaned) if s.strip()]

    entities: List[str] = []
    stopwords = {
        'connection', 'between', 'relationship', 'relations', 'nexus', 'with', 'from',
        'about', 'news', 'update', 'scandal', 'case', 'probe', 'arrest', 'who', 'what',
        'details', 'report', 'exposed', 'investigation'
    }

    for seg in segments:
        seg_clean = re.sub(r'^[^\w]+|[^\w]+$', '', seg).strip()
        seg_words = [w for w in seg_clean.split() if w.lower() not in stopwords and len(w) > 1]
        if seg_words:
            candidate = " ".join(seg_words)
            if len(candidate) > 2 and candidate not in entities:
                entities.append(candidate)

    # If splitting didn't yield multiple entities, extract pairs of words
    words = [w for w in re.findall(r'\b[a-zA-Z0-9_\-]{3,}\b', cleaned) if w.lower() not in stopwords]
    if len(entities) <= 1 and len(words) >= 4:
        # e.g., words = ['abid', 'jutt', 'shahzad', 'bhatti']
        p1 = f"{words[0]} {words[1]}"
        p2 = f"{words[-2]} {words[-1]}"
        if p1 not in entities:
            entities.append(p1)
        if p2 not in entities and p2 != p1:
            entities.append(p2)

    if not entities:
        entities = [cleaned]

    # Remove duplicates while preserving order
    return list(dict.fromkeys(entities))


async def expand_query(query: str) -> Dict[str, Any]:
    """
    Call local LM Studio to generate the OSINT collection matrix.
    Falls back to deterministic rule-based expansion if LLM is offline.
    """
    prompt = DISPATCHER_PROMPT.replace("{query}", query)
    extracted_entities = extract_entities_from_query(query)

    try:
        async with httpx.AsyncClient(timeout=25.0) as client:
            payload = {
                "model": config.LLM_PIPELINE_MODEL,
                "messages": [
                    {"role": "system", "content": "You are a specialized OSINT mission planning system that outputs only valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.2,
                "max_tokens": 1024,
            }
            resp = await client.post(f"{config.LLM_BASE_URL}/chat/completions", json=payload)
            if resp.status_code == 200:
                raw_text = resp.json()["choices"][0]["message"]["content"].strip()
                raw_text = re.sub(r"^```(?:json)?\s*", "", raw_text)
                raw_text = re.sub(r"\s*```$", "", raw_text)
                matrix = json.loads(raw_text)

                # Ensure extracted entities are present in key_entities and queries
                existing_ent_names = [e.get("name", "").lower() for e in matrix.get("key_entities", [])]
                for ent in extracted_entities:
                    if ent.lower() not in existing_ent_names:
                        matrix.setdefault("key_entities", []).append({"name": ent, "type": "person"})
                    if ent not in matrix.get("reddit_queries", []):
                        matrix.setdefault("reddit_queries", []).insert(0, ent)

                if not matrix.get("target_accounts") and extracted_entities:
                    matrix["target_accounts"] = generate_person_handles(extracted_entities[0])

                logger.info(f"LLM successfully expanded query '{query}' into {len(matrix.get('news_queries', []))} news queries")
                return matrix
    except Exception as exc:
        logger.warning(f"LLM query expansion failed ({exc}), falling back to heuristic matrix")

    # Deterministic fallback matrix
    tokens = [t.strip() for t in query.split() if len(t.strip()) > 2]
    clean_q = " ".join(tokens)
    
    # Generate domain-adapted high-yield dorks using all entities
    dorks = []
    for ent in extracted_entities:
        dorks.append(f'"{ent}" filetype:pdf')
        dorks.append(f'site:gov.in "{ent}"')
    if len(extracted_entities) >= 2:
        dorks.append(f'"{extracted_entities[0]}" "{extracted_entities[1]}"')
    else:
        dorks.append(f'"{clean_q}" ("report" OR "official" OR "investigation")')

    # Tailored subreddits for South Asia / Security / OSINT
    subreddits = ["news", "worldnews", "india", "geopolitics", "pakistan", "pakcrimes"]
    target_accounts = generate_person_handles(extracted_entities[0]) if extracted_entities else {}

    return {
        "summary": f"OSINT collection mission targeting: {clean_q}",
        "news_queries": [f'"{e}"' for e in extracted_entities] + [clean_q, f"{clean_q} news"],
        "reddit_subreddits": subreddits,
        "reddit_queries": extracted_entities + [clean_q],
        "x_hashtags": [f"#{e.replace(' ', '').capitalize()}" for e in extracted_entities],
        "x_accounts": [f"@{target_accounts['x_handle']}"] if target_accounts.get("x_handle") else [],
        "target_accounts": target_accounts,
        "youtube_queries": [f"{e} news" for e in extracted_entities] + [f"{clean_q} analysis"],
        "key_entities": [{"name": e, "type": "person"} for e in extracted_entities],
        "threat_keywords": ["investigation", "controversy", "nexus", "probe", "arrest", "isi", "gangster"],
        "dork_queries": dorks,
    }
