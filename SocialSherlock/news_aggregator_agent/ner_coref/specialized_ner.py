"""
Specialized Layer NER Engine.
Extracts domain-specific composite entities: LEGISLATION_BILL, PROTEST_EVENT,
LEGAL_CASE, REGULATORY_EVENT, and POLITICAL_PARTY.
Uses LLM structured output (Groq / Ollama) with fallback to regex pattern matchers.
"""

from __future__ import annotations
import json
import re
import logging
from typing import List, Dict, Optional, Any
import httpx

from news_aggregator_agent.config import config
from news_aggregator_agent.models.entity import EntityType, EntityMention

logger = logging.getLogger(__name__)


class SpecializedNER:
    """
    Specialized entity recognizer for complex and domain-specific entities.
    """

    # Domain-specific regex patterns for fallback
    BILL_PATTERNS = [
        r"\b(?:H\.R\.|S\.|H\.J\.Res\.|S\.J\.Res\.|H\.Con\.Res\.|S\.Con\.Res\.|H\.Res\.|S\.Res\.)\s*\d+\b",
        r"\b(?:[A-Z][A-Za-z0-9\s]+(?:Act|Bill|Statute|Resolution|Directive|Treaty))\b",
        r"\b(?:EU AI Act|GDPR|Section 230|Section 702|PATRIOT Act|Dodd-Frank Act|Clean Air Act)\b",
    ]

    LEGAL_CASE_PATTERNS = [
        r"\b([A-Z][A-Za-z0-9\s,\.]+\s+v\.\s+[A-Z][A-Za-z0-9\s,\.]+)\b",
        r"\b(?:In\s+re\s+[A-Z][A-Za-z0-9\s,\.]+)\b",
        r"\b(?:State\s+of\s+[A-Z][a-z]+\s+v\.\s+[A-Z][A-Za-z0-9\s,\.]+)\b",
        r"\b(?:United\s+States\s+v\.\s+[A-Z][A-Za-z0-9\s,\.]+)\b",
    ]

    PROTEST_PATTERNS = [
        r"\b([A-Z][A-Za-z0-9\s]+(?:Protest|Rally|March|Strike|Demonstration|Movement|Uprising))\b",
    ]

    REGULATORY_PATTERNS = [
        r"\b([A-Z][A-Za-z0-9\s]+(?:Investigation|Hearing|Antitrust Review|Sanction|Enforcement Action|Inquiry))\b",
    ]

    POLITICAL_PARTY_PATTERNS = [
        r"\b(?:Democratic Party|Republican Party|GOP|Democrats|Republicans|Labour Party|Conservative Party|Tories|Green Party|Libertarian Party|Bharatiya Janata Party|BJP|Indian National Congress|Communist Party)\b"
    ]

    def __init__(self):
        self.groq_api_key = config.groq_api_key

    async def extract_specialized(self, text: str, article_id: str = "") -> List[EntityMention]:
        """
        Extract domain-specific entities.
        Attempts LLM structured extraction if Groq API key is set; otherwise uses heuristic regex engine.
        """
        if self.groq_api_key:
            try:
                llm_mentions = await self._extract_via_groq(text, article_id)
                if llm_mentions:
                    return llm_mentions
            except Exception as e:
                logger.warning(f"Groq specialized extraction failed: {e}; falling back to patterns.")

        # Fallback to high-precision domain regex
        return self.extract_via_patterns(text, article_id)

    async def _extract_via_groq(self, text: str, article_id: str) -> List[EntityMention]:
        """Extract composite entities using Groq LLM with JSON schema mode."""
        mentions: List[EntityMention] = []
        truncated_text = text[:4000]  # Bound tokens

        prompt = f"""You are a specialized OSINT knowledge graph entity extraction engine.
Analyze the following news text and extract all instances of domain-specific entities matching these exact categories:
- LEGISLATION_BILL (named bills, laws, acts, resolutions, regulations e.g. "EU AI Act", "H.R. 1234")
- PROTEST_EVENT (named protests, strikes, rallies, demonstrations)
- LEGAL_CASE (court cases, lawsuits, litigation e.g. "US v. Google")
- REGULATORY_EVENT (regulatory hearings, fines, enforcement actions, antitrust inquiries)
- POLITICAL_PARTY (political organizations, parties e.g. "GOP", "Labour Party")

Return ONLY valid JSON matching this schema:
{{
  "entities": [
    {{
      "text": "EU AI Act",
      "entity_type": "LEGISLATION_BILL",
      "sentence": "The EU AI Act takes effect next month.",
      "confidence": 0.95
    }}
  ]
}}

News Text:
\"\"\"{truncated_text}\"\"\"
"""

        headers = {
            "Authorization": f"Bearer {self.groq_api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": config.ner_coref.groq_model,
            "messages": [{"role": "user", "content": prompt}],
            "response_format": {"type": "json_object"},
            "temperature": 0.0
        }

        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post("https://api.groq.com/openai/v1/chat/completions", headers=headers, json=payload)
            if resp.status_code == 200:
                data = resp.json()
                raw_json = data["choices"][0]["message"]["content"]
                parsed = json.loads(raw_json)

                for item in parsed.get("entities", []):
                    ent_str = item.get("text", "").strip()
                    type_str = item.get("entity_type", "MISC")
                    
                    if not ent_str:
                        continue

                    # Validate entity type
                    try:
                        etype = EntityType(type_str)
                    except ValueError:
                        etype = EntityType.MISC

                    # Find position in text
                    pos = text.find(ent_str)
                    start = pos if pos != -1 else 0
                    end = start + len(ent_str)

                    mentions.append(
                        EntityMention(
                            mention_id=EntityMention.generate_id(article_id, start, end, ent_str),
                            text=ent_str,
                            entity_type=etype,
                            start_char=start,
                            end_char=end,
                            sentence=item.get("sentence", ""),
                            confidence=float(item.get("confidence", 0.90)),
                            source_article_id=article_id,
                            extraction_layer="specialized_llm"
                        )
                    )

        return mentions

    def extract_via_patterns(self, text: str, article_id: str = "") -> List[EntityMention]:
        """Extract domain-specific entities using compiled regex patterns."""
        mentions: List[EntityMention] = []

        # 1. LEGISLATION_BILL
        for p in self.BILL_PATTERNS:
            for m in re.finditer(p, text, re.IGNORECASE):
                t = m.group(0).strip()
                start, end = m.span()
                mentions.append(
                    EntityMention(
                        mention_id=EntityMention.generate_id(article_id, start, end, t),
                        text=t,
                        entity_type=EntityType.LEGISLATION_BILL,
                        start_char=start,
                        end_char=end,
                        sentence=text[max(0, start - 40): min(len(text), end + 40)],
                        confidence=0.88,
                        source_article_id=article_id,
                        extraction_layer="specialized_rule"
                    )
                )

        # 2. LEGAL_CASE
        for p in self.LEGAL_CASE_PATTERNS:
            for m in re.finditer(p, text):
                t = m.group(1) if m.groups() else m.group(0)
                t = t.strip()
                start, end = m.span()
                mentions.append(
                    EntityMention(
                        mention_id=EntityMention.generate_id(article_id, start, end, t),
                        text=t,
                        entity_type=EntityType.LEGAL_CASE,
                        start_char=start,
                        end_char=end,
                        sentence=text[max(0, start - 40): min(len(text), end + 40)],
                        confidence=0.91,
                        source_article_id=article_id,
                        extraction_layer="specialized_rule"
                    )
                )

        # 3. PROTEST_EVENT
        for p in self.PROTEST_PATTERNS:
            for m in re.finditer(p, text):
                t = m.group(0).strip()
                start, end = m.span()
                mentions.append(
                    EntityMention(
                        mention_id=EntityMention.generate_id(article_id, start, end, t),
                        text=t,
                        entity_type=EntityType.PROTEST_EVENT,
                        start_char=start,
                        end_char=end,
                        sentence=text[max(0, start - 40): min(len(text), end + 40)],
                        confidence=0.85,
                        source_article_id=article_id,
                        extraction_layer="specialized_rule"
                    )
                )

        # 4. POLITICAL_PARTY
        for p in self.POLITICAL_PARTY_PATTERNS:
            for m in re.finditer(p, text, re.IGNORECASE):
                t = m.group(0).strip()
                start, end = m.span()
                mentions.append(
                    EntityMention(
                        mention_id=EntityMention.generate_id(article_id, start, end, t),
                        text=t,
                        entity_type=EntityType.POLITICAL_PARTY,
                        start_char=start,
                        end_char=end,
                        sentence=text[max(0, start - 40): min(len(text), end + 40)],
                        confidence=0.92,
                        source_article_id=article_id,
                        extraction_layer="specialized_rule"
                    )
                )

        return mentions
