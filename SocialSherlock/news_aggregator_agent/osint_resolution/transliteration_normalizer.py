"""
Indic Transliteration & Regional Script Normalization Engine.
Normalizes entity names across Devanagari, Tamil, Telugu, Bengali, Kannada, Malayalam, Gujarati, Punjabi
and standardizes Latin phonetic transliterations before dorking and moniker extraction.
"""

from __future__ import annotations
import logging
import re
import unicodedata
from typing import Dict, List, Optional, Set, Tuple

from news_aggregator_agent.config import config
from news_aggregator_agent.models.entity import CanonicalEntity

logger = logging.getLogger(__name__)


class IndicTransliterationNormalizer:
    """
    Normalizes Indian regional script names and generates Latin transliteration variants.
    """

    INDIC_UNICODE_RANGES = [
        (0x0900, 0x097F),  # Devanagari (Hindi, Marathi)
        (0x0980, 0x09FF),  # Bengali / Assamese
        (0x0A00, 0x0A7F),  # Gurmukhi (Punjabi)
        (0x0A80, 0x0AFF),  # Gujarati
        (0x0B00, 0x0B7F),  # Odia
        (0x0B80, 0x0BFF),  # Tamil
        (0x0C00, 0x0C7F),  # Telugu
        (0x0C80, 0x0CFF),  # Kannada
        (0x0D00, 0x0D7F),  # Malayalam
    ]

    INDIAN_HONORIFICS = [
        r"\b(?:shri|shree|sri|smt|shrimati|dr|prof|adv|pandit|pt|sardar|ji|sahab|saheb|bhai|ben|garu|anna|didi)\b"
    ]

    # Common transliteration mappings for key Indic characters
    DEVANAGARI_TO_LATIN = {
        'अ': 'a', 'आ': 'aa', 'इ': 'i', 'ई': 'ee', 'उ': 'u', 'ऊ': 'oo', 'ए': 'e', 'ऐ': 'ai', 'ओ': 'o', 'औ': 'au',
        'क': 'k', 'ख': 'kh', 'ग': 'g', 'घ': 'gh', 'ङ': 'ng',
        'च': 'ch', 'छ': 'chh', 'ज': 'j', 'झ': 'jh', 'ञ': 'ny',
        'ट': 't', 'ठ': 'th', 'ड': 'd', 'ढ': 'dh', 'ण': 'n',
        'त': 't', 'थ': 'th', 'द': 'd', 'ध': 'dh', 'न': 'n',
        'प': 'p', 'फ': 'ph', 'ब': 'b', 'भ': 'bh', 'म': 'm',
        'य': 'y', 'र': 'r', 'ल': 'l', 'व': 'v', 'श': 'sh', 'ष': 'sh', 'स': 's', 'ह': 'h',
        'ा': 'a', 'ि': 'i', 'ी': 'ee', 'ु': 'u', 'ू': 'oo', 'े': 'e', 'ै': 'ai', 'ो': 'o', 'ौ': 'au',
        '्': '', 'ं': 'n', 'ँ': 'n', 'ः': 'h'
    }

    def contains_indic_script(self, text: str) -> bool:
        """Check if string contains any Indic Unicode script characters."""
        for char in text:
            cp = ord(char)
            for start, end in self.INDIC_UNICODE_RANGES:
                if start <= cp <= end:
                    return True
        return False

    def strip_honorifics(self, name: str) -> str:
        """Remove common Indian honorifics and titles."""
        clean = name
        for pat in self.INDIAN_HONORIFICS:
            clean = re.sub(pat, "", clean, flags=re.IGNORECASE).strip()
        return re.sub(r"\s+", " ", clean).strip()

    def transliterate_devanagari(self, text: str) -> str:
        """Basic phonetic transliteration from Devanagari to Latin."""
        result = []
        for char in text:
            result.append(self.DEVANAGARI_TO_LATIN.get(char, char))
        return "".join(result)

    async def normalize_and_expand_variants(
        self,
        entity: CanonicalEntity
    ) -> List[str]:
        """
        Produce normalized Latin name and regional script / phonetic transliteration variants.
        Updates entity.transliteration_variants.
        """
        variants: Set[str] = set()
        clean_canonical = self.strip_honorifics(entity.canonical_name)
        if clean_canonical:
            variants.add(clean_canonical)

        # 1. If name is in Devanagari, produce Latin transliteration
        if self.contains_indic_script(entity.canonical_name):
            latin_version = self.transliterate_devanagari(entity.canonical_name)
            if latin_version:
                variants.add(latin_version.title())

        # 2. Check aliases for regional script or phonetic variants
        for alias in entity.aliases:
            clean_al = self.strip_honorifics(alias)
            if clean_al:
                variants.add(clean_al)
            if self.contains_indic_script(alias):
                trans_al = self.transliterate_devanagari(alias)
                if trans_al:
                    variants.add(trans_al.title())

        # 3. If Groq API key available, query for accurate Indic script names (Hindi / Regional)
        if config.groq_api_key and not any(self.contains_indic_script(v) for v in variants):
            llm_variants = await self._query_indic_variants_with_groq(entity.canonical_name)
            variants.update(llm_variants)

        final_list = [v for v in variants if v.lower() != entity.canonical_name.lower()]
        entity.transliteration_variants = final_list
        logger.info(f"Transliteration variants for '{entity.canonical_name}': {final_list}")
        return final_list

    async def _query_indic_variants_with_groq(self, name: str) -> List[str]:
        """Query Groq LLM for native Hindi / Devanagari / Regional script spellings."""
        try:
            from groq import AsyncGroq
            client = AsyncGroq(api_key=config.groq_api_key)
            prompt = f"Return the common Devanagari (Hindi) and standard alternative English transliteration spellings for the Indian name '{name}'. Return ONLY a JSON array of strings e.g. [\"नरेन्द्र मोदी\", \"Narendra Damodardas Modi\"]."
            
            chat_completion = await client.chat.completions.create(
                messages=[
                    {"role": "system", "content": "You are an Indian name linguistics expert. Output valid JSON array only."},
                    {"role": "user", "content": prompt}
                ],
                model=config.deep_dive.groq_model,
                response_format={"type": "json_object"},
                temperature=0.1,
            )
            raw = chat_completion.choices[0].message.content or "{}"
            import json
            data = json.loads(raw)
            if isinstance(data, list):
                return [s for s in data if isinstance(s, str)]
            elif isinstance(data, dict):
                for val in data.values():
                    if isinstance(val, list):
                        return [s for s in val if isinstance(s, str)]
        except Exception as exc:
            logger.debug(f"Groq Indic transliteration lookup skipped: {exc}")
        return []
