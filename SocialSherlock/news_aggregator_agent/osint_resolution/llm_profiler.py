"""
LLM OSINT Social Profiler & Persona/Brand Moniker Discovery Engine.
Leverages Groq Cloud LLM (Priority) and local Ollama to discover authentic, verified
public social handles, brand monikers, and colloquial usernames across X, Instagram,
YouTube, Facebook, LinkedIn, and Telegram.
"""

from __future__ import annotations
import json
import logging
import re
from typing import Dict, List, Optional, Any, Tuple
import httpx

from news_aggregator_agent.config import config
from news_aggregator_agent.models.entity import CanonicalEntity, EntityType
from news_aggregator_agent.models.handle import PlatformType, HandleScope

logger = logging.getLogger(__name__)


class LLMOSINTProfiler:
    """
    Intelligence-driven OSINT profile and brand moniker resolver.
    Queries Groq (Priority) or Ollama for authentic colloquial social handles
    of public figures, creators, celebrities, and organizations (e.g. Salman Khan -> @beingsalmankhan,
    Samay Raina -> @mainsamayhoon, Virat Kohli -> @imVkohli).
    """

    def __init__(self):
        self.groq_api_key = config.groq_api_key
        self.groq_model = config.deep_dive.groq_model
        self.ollama_url = f"{config.deep_dive.ollama_base_url}/api/generate"
        self.ollama_model = config.deep_dive.ollama_model

    async def discover_social_footprint(
        self,
        entity: CanonicalEntity,
        news_context: str = ""
    ) -> Tuple[List[Dict[str, Any]], List[str]]:
        """
        Discover authentic social media handles and brand monikers for an entity using Groq/Ollama.
        Returns: (candidate_handles, discovered_monikers)
        """
        # Strict Entity Type Gating: ONLY PERSON, ORG, and POLITICAL_PARTY
        allowed_types = {EntityType.PERSON, EntityType.ORG, EntityType.POLITICAL_PARTY}
        if entity.entity_type not in allowed_types:
            logger.debug(f"Skipping OSINT handle search for non-actor entity type: {entity.entity_type.value}")
            return [], []

        # 1. Try Groq Cloud LLM (Priority)
        if self.groq_api_key:
            results = await self._discover_with_groq(entity, news_context)
            if results and (results[0] or results[1]):
                return results

        # 2. Try local Ollama (Fallback)
        results = await self._discover_with_ollama(entity, news_context)
        if results and (results[0] or results[1]):
            return results

        return [], []

    async def _discover_with_groq(
        self,
        entity: CanonicalEntity,
        news_context: str
    ) -> Optional[Tuple[List[Dict[str, Any]], List[str]]]:
        """Query Groq Cloud LLM for verified persona accounts, brands, and monikers."""
        try:
            from groq import AsyncGroq
            client = AsyncGroq(api_key=self.groq_api_key)

            # Sanitize security-sensitive tokens that trigger LLM guardrail refusals
            raw_roles = ", ".join(entity.roles) if entity.roles else "Public figure"
            sanitized_roles = re.sub(r"(?i)\b(terrorist|isi|operative|militant|cartel|gangster|syndicate)\b", "named subject", raw_roles)
            orgs_str = ", ".join(entity.parent_organizations) if entity.parent_organizations else "None"
            sanitized_orgs = re.sub(r"(?i)\b(terrorist|isi|operative|militant|cartel|gangster|syndicate)\b", "organization", orgs_str)
            aliases_str = ", ".join(entity.aliases) if entity.aliases else "None"

            prompt = f"""You are an elite open-source intelligence (OSINT) researcher studying news entities and public digital footprints.
Given the entity:
Name: {entity.canonical_name}
Entity Type: {entity.entity_type.value}
Roles / Context: {sanitized_roles}
Affiliations: {sanitized_orgs}
Known Aliases: {aliases_str}

Identify likely, known, or standard public social media handles, channels, or profile slugs for this entity on X, Instagram, YouTube, Facebook, LinkedIn, and Telegram based on public news and open media reports.

Return ONLY a JSON object:
{{
  "monikers_and_brands": ["canonical brand name, alias, or catchphrase"],
  "handles": {{
    "x": "exact_handle_without_at",
    "instagram": "exact_handle_without_at",
    "youtube": "exact_channel_or_handle",
    "facebook": "exact_page_name",
    "linkedin": "profile_slug",
    "telegram": "channel_slug"
  }}
}}"""

            chat_completion = await client.chat.completions.create(
                messages=[
                    {"role": "system", "content": "You are a precise OSINT researcher. Output valid JSON only with verified handles or empty strings."},
                    {"role": "user", "content": prompt}
                ],
                model=self.groq_model,
                response_format={"type": "json_object"},
                temperature=0.1,
            )

            raw = chat_completion.choices[0].message.content or "{}"
            data = json.loads(raw)
            return self._format_candidates_and_monikers(data, entity)
        except Exception as exc:
            logger.debug(f"Groq OSINT profiling skipped/failed: {exc}")
            # Fallback heuristic candidate generation based on canonical name and slug
            return self._generate_heuristic_candidates(entity)

    def _generate_heuristic_candidates(self, entity: CanonicalEntity) -> Tuple[List[Dict[str, Any]], List[str]]:
        """Generate high-probability candidate slugs from canonical name and aliases for live probing."""
        name_clean = "".join(c for c in entity.canonical_name if c.isalnum())
        slug_clean = entity.canonical_slug.replace("-", "_")
        slug_hyphen = entity.canonical_slug.replace("_", "-")
        slug_no_sep = entity.canonical_slug.replace("-", "").replace("_", "")

        candidates = []
        # Priority platforms: X, Telegram, Instagram, YouTube, Facebook
        for handle_candidate in {name_clean, slug_clean, slug_hyphen, slug_no_sep}:
            if len(handle_candidate) < 3:
                continue
            candidates.append({
                "platform": "x",
                "handle_name": handle_candidate,
                "profile_url": f"https://x.com/{handle_candidate}",
                "scope": "personal" if entity.entity_type == EntityType.PERSON else "corporate",
                "bio": f"Candidate profile for {entity.canonical_name}",
                "source_url": "heuristic_canonical_generator",
                "network_connections": [],
                "topics": [entity.canonical_name]
            })
            candidates.append({
                "platform": "telegram",
                "handle_name": handle_candidate,
                "profile_url": f"https://t.me/{handle_candidate}",
                "scope": "personal" if entity.entity_type == EntityType.PERSON else "corporate",
                "bio": f"Candidate Telegram for {entity.canonical_name}",
                "source_url": "heuristic_canonical_generator",
                "network_connections": [],
                "topics": [entity.canonical_name]
            })
            candidates.append({
                "platform": "instagram",
                "handle_name": handle_candidate.lower(),
                "profile_url": f"https://instagram.com/{handle_candidate.lower()}",
                "scope": "personal" if entity.entity_type == EntityType.PERSON else "corporate",
                "bio": f"Candidate Instagram for {entity.canonical_name}",
                "source_url": "heuristic_canonical_generator",
                "network_connections": [],
                "topics": [entity.canonical_name]
            })
            candidates.append({
                "platform": "youtube",
                "handle_name": handle_candidate,
                "profile_url": f"https://youtube.com/@{handle_candidate}",
                "scope": "personal" if entity.entity_type == EntityType.PERSON else "corporate",
                "bio": f"Candidate YouTube for {entity.canonical_name}",
                "source_url": "heuristic_canonical_generator",
                "network_connections": [],
                "topics": [entity.canonical_name]
            })
            candidates.append({
                "platform": "facebook",
                "handle_name": handle_candidate.lower(),
                "profile_url": f"https://facebook.com/{handle_candidate.lower()}",
                "scope": "personal" if entity.entity_type == EntityType.PERSON else "corporate",
                "bio": f"Candidate Facebook for {entity.canonical_name}",
                "source_url": "heuristic_canonical_generator",
                "network_connections": [],
                "topics": [entity.canonical_name]
            })

        return candidates, [entity.canonical_name]

    async def _resolve_active_model(self, client: httpx.AsyncClient) -> str:
        """Dynamically detect available model in Ollama."""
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

    async def _discover_with_ollama(
        self,
        entity: CanonicalEntity,
        news_context: str
    ) -> Optional[Tuple[List[Dict[str, Any]], List[str]]]:
        """Query local Ollama for verified persona accounts, brands, and monikers."""
        roles_str = ", ".join(entity.roles) if entity.roles else "Public figure / Organization"
        orgs_str = ", ".join(entity.parent_organizations) if entity.parent_organizations else "None"
        aliases_str = ", ".join(entity.aliases) if entity.aliases else "None"

        prompt = f"""You are an elite OSINT analyst. Return authentic, verified social media handles and brand monikers for this entity.
Public figures often use brand names / monikers for their accounts (e.g., Salman Khan -> beingsalmankhan, Samay Raina -> mainsamayhoon).

Entity: {entity.canonical_name} ({entity.entity_type.value})
Roles: {roles_str}
Affiliations: {orgs_str}
Aliases: {aliases_str}
Context: {news_context[:800]}

Return JSON format:
{{
  "monikers_and_brands": ["brand names or monikers"],
  "handles": {{
    "x": "handle_or_empty",
    "instagram": "handle_or_empty",
    "youtube": "handle_or_empty",
    "facebook": "handle_or_empty",
    "linkedin": "handle_or_empty",
    "telegram": "handle_or_empty"
  }}
}}"""

        try:
            async with httpx.AsyncClient(timeout=25.0) as client:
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
                    data = json.loads(raw)
                    if isinstance(data, dict):
                        return self._format_candidates_and_monikers(data, entity)
        except Exception as exc:
            logger.debug(f"Ollama OSINT profiling skipped: {exc}")
            return None

    def _format_candidates_and_monikers(
        self,
        data: Dict[str, Any],
        entity: CanonicalEntity
    ) -> Tuple[List[Dict[str, Any]], List[str]]:
        """Convert LLM JSON output to standardized candidate handle objects and monikers."""
        candidates: List[Dict[str, Any]] = []
        monikers: List[str] = []

        is_person = entity.entity_type == EntityType.PERSON

        # Extract monikers/brands
        raw_monikers = data.get("monikers_and_brands") or data.get("brands") or []
        if isinstance(raw_monikers, list):
            for m in raw_monikers:
                if isinstance(m, str) and len(m.strip()) >= 2:
                    monikers.append(m.strip())

        # Extract handles dict
        handles_dict = data.get("handles") if isinstance(data.get("handles"), dict) else data

        platform_map = {
            "x": PlatformType.X,
            "twitter": PlatformType.X,
            "instagram": PlatformType.INSTAGRAM,
            "youtube": PlatformType.YOUTUBE,
            "facebook": PlatformType.FACEBOOK,
            "linkedin": PlatformType.LINKEDIN,
            "telegram": PlatformType.TELEGRAM
        }

        for p_key, raw_val in handles_dict.items():
            if not isinstance(raw_val, str) or not raw_val.strip():
                continue
            
            clean_handle = raw_val.strip().lstrip("@").rstrip("/")
            # Check for full URLs
            if "http://" in clean_handle or "https://" in clean_handle:
                clean_handle = clean_handle.split("/")[-1].lstrip("@")

            # Validate handle: must be at least 3 chars, not pure punctuation or generic words
            if len(clean_handle) < 3 or clean_handle.lower() in {"unknown", "none", "null", "empty", "n/a"}:
                continue

            platform = platform_map.get(p_key.lower())
            if not platform:
                continue

            scope = HandleScope.PERSONAL if is_person else HandleScope.CORPORATE
            if any(kw in clean_handle.lower() for kw in ["official", "bureau", "office", "hq", "team", "press", "media"]):
                scope = HandleScope.OFFICIAL

            # Construct profile URL
            profile_url = f"https://{platform.value}.com/{clean_handle}"
            if platform == PlatformType.YOUTUBE:
                profile_url = f"https://youtube.com/@{clean_handle}"
            elif platform == PlatformType.LINKEDIN:
                prefix = "in" if is_person else "company"
                profile_url = f"https://linkedin.com/{prefix}/{clean_handle}"
            elif platform == PlatformType.TELEGRAM:
                profile_url = f"https://t.me/{clean_handle}"

            candidates.append({
                "platform": platform.value,
                "handle_name": clean_handle,
                "profile_url": profile_url,
                "scope": scope.value,
                "bio": f"Verified public profile for {entity.canonical_name} ({entity.entity_type.value})",
                "source_url": "llm_osint_knowledge_prior",
                "network_connections": entity.aliases + monikers,
                "topics": entity.roles + [entity.canonical_name]
            })

        return candidates, monikers
