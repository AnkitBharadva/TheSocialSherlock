"""
Multi-Dimensional Deep Entity & Role Attribution Extractor.
Extracts personalities with explicit roles/titles, stances, parent organizations, and regions.
"""

from __future__ import annotations
import json
import logging
import re
from typing import List, Dict, Optional, Any
import httpx

from news_aggregator_agent.config import config
from news_aggregator_agent.models.entity import EntityType

logger = logging.getLogger(__name__)


class DeepEntityRoleExtractor:
    """
    Extracts structured personality dossiers and institutional roles from news text.
    Uses local Ollama Qwen 8B / 2.5 7B, Groq, and regex/NLP heuristic fallbacks.
    """

    def __init__(self):
        self.ollama_url = f"{config.deep_dive.ollama_base_url}/api/generate"
        self.ollama_model = config.deep_dive.ollama_model
        self.groq_api_key = config.groq_api_key
        self.groq_model = config.deep_dive.groq_model

    async def extract_deep_actors(self, text: str, article_title: str) -> Dict[str, Any]:
        """
        Extract detailed actor profiles:
        - persons: [{name, role, organization, country, region, stance_or_action, aliases}]
        - organizations: [{name, org_type, parent_org, jurisdiction}]
        - locations: [countries, states, cities]
        """
        # 1. Try Groq Cloud LLM (Priority)
        if self.groq_api_key:
            result = await self._extract_with_groq(text, article_title)
            if result:
                return result

        # 2. Try local Ollama (Fallback)
        result = await self._extract_with_ollama(text, article_title)
        if result:
            return result

        # 3. Heuristic Pattern Fallback
        return self._extract_heuristics(text, article_title)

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

    async def _extract_with_ollama(self, text: str, title: str) -> Optional[Dict[str, Any]]:
        """Extract deep roles using local Ollama instance."""
        prompt = f"""You are a defense-grade entity extraction engine. Read the news article and extract all prominent figures and organizations with their exact official roles, parent entities, and geographic regions.

Article Title: {title}
Article Body:
{text[:1500]}

Return ONLY a JSON object matching this schema:
{{
  "persons": [
    {{
      "name": "Full Name",
      "role": "Official Title / Role, e.g. Union Minister / General Secretary",
      "organization": "Primary affiliated organization or party",
      "country": "Country e.g. India or USA",
      "region": "State or city",
      "stance_or_action": "Key action taken or statement made in the article",
      "aliases": ["Alternative names or initials"]
    }}
  ],
  "organizations": [
    {{
      "name": "Organization Name",
      "org_type": "POLITICAL_PARTY / MINISTRY / NGO / CORPORATION",
      "parent_org": "Parent ministry or holding group if any",
      "jurisdiction": "Country or state"
    }}
  ],
  "locations": ["Country, State, or City names mentioned"]
}}"""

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
                    if isinstance(parsed, dict) and ("persons" in parsed or "organizations" in parsed):
                        return self._sanitize_result(parsed)
        except Exception as exc:
            logger.debug(f"Ollama deep extraction skipped or offline: {exc}")
        return None

    async def _extract_with_groq(self, text: str, title: str) -> Optional[Dict[str, Any]]:
        """Extract deep roles using Groq Cloud LLM."""
        try:
            from groq import AsyncGroq
            client = AsyncGroq(api_key=self.groq_api_key)

            prompt = f"""Headline: {title}
Article Text:
{text[:1500]}

Extract detailed actors: persons (with roles, affiliations, stances), organizations, and regions.
Return JSON strictly adhering to schema:
{{
  "persons": [
    {{
      "name": "Full Name",
      "role": "Official Title",
      "organization": "Affiliated Org",
      "country": "Country",
      "region": "Region",
      "stance_or_action": "Summary of statement/action",
      "aliases": ["Alias"]
    }}
  ],
  "organizations": [
    {{
      "name": "Org Name",
      "org_type": "ORG_TYPE",
      "parent_org": "Parent",
      "jurisdiction": "Country/Region"
    }}
  ],
  "locations": ["Location"]
}}"""

            chat_completion = await client.chat.completions.create(
                messages=[
                    {"role": "system", "content": "You are an intelligence entity extraction system. Output JSON only."},
                    {"role": "user", "content": prompt}
                ],
                model=self.groq_model,
                response_format={"type": "json_object"},
                temperature=0.1,
            )
            raw = chat_completion.choices[0].message.content
            parsed = json.loads(raw)
            return self._sanitize_result(parsed)
        except Exception as exc:
            logger.debug(f"Groq deep extraction skipped: {exc}")
        return None

    def _extract_heuristics(self, text: str, title: str) -> Dict[str, Any]:
        """Heuristic rule-based extractor for roles and entities."""
        persons = []
        organizations = []
        locations = []

        # Role pattern matching: "Title Name", e.g. "Prime Minister Narendra Modi", "President Biden"
        role_patterns = [
            (r"\b(Prime Minister|President|Minister|Secretary|Chief Minister|Senator|Governor|Director|General Secretary|Spokesperson|CEO|Judge)\s+([A-Z][a-zA-Z.-]+(?:\s+[A-Z][a-zA-Z.-]+){0,2})", 1, 2),
            (r"\b([A-Z][a-zA-Z.-]+(?:\s+[A-Z][a-zA-Z.-]+){0,2}),?\s+(?:the\s+)?(Prime Minister|President|Minister|Chief Minister|Secretary|General Secretary|Director|CEO)", 2, 1)
        ]

        seen_names = set()
        for pat, role_idx, name_idx in role_patterns:
            for m in re.finditer(pat, text):
                role = m.group(role_idx).strip()
                name = m.group(name_idx).strip()
                if name not in seen_names and len(name) >= 3 and name.lower() not in {"the", "this", "that", "said", "will", "have", "with"}:
                    seen_names.add(name)
                    persons.append({
                        "name": name,
                        "role": role,
                        "organization": "Government / Political Entity",
                        "country": "India" if "delhi" in text.lower() or "india" in text.lower() else "Unknown",
                        "region": "National",
                        "stance_or_action": f"Referenced in relation to {title[:60]}",
                        "aliases": [name.split()[-1]] if len(name.split()) > 1 else [name]
                    })

        # Known Org patterns
        org_patterns = [
            "Bharatiya Janata Party", "BJP", "Congress", "INC", "Supreme Court", "High Court",
            "Ministry of Home Affairs", "MHA", "Ministry of External Affairs", "MEA",
            "Federal Bureau of Investigation", "FBI", "Reserve Bank of India", "RBI", "NDTV", "The Hindu", "Reuters", "Associated Press"
        ]
        for org in org_patterns:
            if re.search(r"\b" + re.escape(org) + r"\b", text, re.IGNORECASE):
                if not any(o["name"].lower() == org.lower() for o in organizations):
                    organizations.append({
                        "name": org,
                        "org_type": "POLITICAL_PARTY" if "party" in org.lower() or org in {"BJP", "Congress", "INC"} else "INSTITUTION",
                        "parent_org": None,
                        "jurisdiction": "National"
                    })

        # Known GPE / Locs
        loc_patterns = ["India", "United States", "New Delhi", "Washington", "Uttar Pradesh", "Maharashtra", "Assam", "Kashmir", "Beijing", "London"]
        for loc in loc_patterns:
            if re.search(r"\b" + re.escape(loc) + r"\b", text, re.IGNORECASE):
                if loc not in locations:
                    locations.append(loc)

        return {
            "persons": persons,
            "organizations": organizations,
            "locations": locations
        }

    def _sanitize_result(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Ensure clean types and list structures."""
        persons = data.get("persons") or []
        organizations = data.get("organizations") or []
        locations = data.get("locations") or []

        clean_persons = []
        for p in persons:
            if isinstance(p, dict) and p.get("name"):
                clean_persons.append({
                    "name": str(p["name"]).strip(),
                    "role": str(p.get("role", "Public Figure")).strip(),
                    "organization": str(p.get("organization", "")).strip(),
                    "country": str(p.get("country", "")).strip(),
                    "region": str(p.get("region", "")).strip(),
                    "stance_or_action": str(p.get("stance_or_action", "")).strip(),
                    "aliases": [str(a).strip() for a in p.get("aliases", []) if isinstance(a, str)]
                })

        clean_orgs = []
        for o in organizations:
            if isinstance(o, dict) and o.get("name"):
                clean_orgs.append({
                    "name": str(o["name"]).strip(),
                    "org_type": str(o.get("org_type", "ORG")).strip(),
                    "parent_org": str(o.get("parent_org", "")).strip() if o.get("parent_org") else None,
                    "jurisdiction": str(o.get("jurisdiction", "")).strip()
                })

        clean_locs = [str(l).strip() for l in locations if isinstance(l, str)]

        return {
            "persons": clean_persons,
            "organizations": clean_orgs,
            "locations": clean_locs
        }
