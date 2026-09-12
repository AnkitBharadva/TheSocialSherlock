"""
Public WhatsApp Number Cross-Bio Corroboration Matcher.
Extracts public WhatsApp links/numbers from collected social bios.
If the exact same public number appears across two different platforms for an entity,
emits a Tier B corroboration signal linking the two accounts.
Adheres strictly to Principle 3: No reverse lookups, only compares already-public numbers.
"""

from __future__ import annotations
import logging
import re
from typing import Dict, List, Optional, Any, Set, Tuple
from collections import defaultdict

from news_aggregator_agent.models.handle import PlatformType, PlatformEvidence

logger = logging.getLogger(__name__)


class WhatsAppNumberMatcher:
    """
    Corroborates public WhatsApp numbers appearing in social profile bios.
    """

    WA_REGEXES = [
        re.compile(r"wa\.me/([0-9+]{10,15})", re.IGNORECASE),
        re.compile(r"api\.whatsapp\.com/send\?phone=([0-9+]{10,15})", re.IGNORECASE),
        re.compile(r"(?:whatsapp|wa|w/a|call|contact|phone|mobile|mo|ph)\s*[:\-]?\s*([+]?[0-9\s-]{10,15})", re.IGNORECASE),
        re.compile(r"(\+91[\s-]?[6-9]\d{4}[\s-]?\d{5})", re.IGNORECASE),
        re.compile(r"\b([6-9]\d{4}[\s-]?\d{5})\b", re.IGNORECASE),
    ]

    def extract_numbers_from_text(self, text: str) -> List[str]:
        """Extract standardized public WhatsApp phone numbers from text."""
        if not text:
            return []

        numbers: Set[str] = set()
        for reg in self.WA_REGEXES:
            for match in reg.finditer(text):
                raw_num = match.group(1)
                clean_num = re.sub(r"[^\d]", "", raw_num)
                # Standard Indian number validation (10 digits, or 12 digits starting with 91)
                if len(clean_num) == 10:
                    clean_num = f"91{clean_num}"
                if len(clean_num) >= 10 and len(clean_num) <= 15:
                    numbers.add(clean_num)

        return list(numbers)

    def corroborate_cross_platform_numbers(
        self,
        candidate_handles: List[Dict[str, Any]]
    ) -> List[Tuple[Dict[str, Any], Dict[str, Any], PlatformEvidence]]:
        """
        Scan candidates for public WhatsApp numbers.
        If the same number appears on two different platforms, emit a Tier B corroboration edge.
        Returns a list of (handle_a, handle_b, evidence) triples.
        """
        number_to_handles = defaultdict(list)

        for handle_dict in candidate_handles:
            bio_text = handle_dict.get("bio", "") or ""
            evidence_snippets = " ".join([
                e.snippet for e in handle_dict.get("evidence_list", []) if getattr(e, "snippet", None)
            ])
            full_text = f"{bio_text} {evidence_snippets}"

            extracted = self.extract_numbers_from_text(full_text)
            for num in extracted:
                number_to_handles[num].append(handle_dict)

        corroborations = []
        for num, handles in number_to_handles.items():
            # If the same number appears on 2 or more distinct platforms
            platforms_seen = set()
            unique_platform_handles = []
            for h in handles:
                plat = h.get("platform")
                if plat not in platforms_seen:
                    platforms_seen.add(plat)
                    unique_platform_handles.append(h)

            if len(unique_platform_handles) >= 2:
                for i in range(len(unique_platform_handles)):
                    for j in range(i + 1, len(unique_platform_handles)):
                        h1 = unique_platform_handles[i]
                        h2 = unique_platform_handles[j]
                        evidence = PlatformEvidence(
                            signal="WHATSAPP_MATCH",
                            tier="B",
                            source_url=h1.get("profile_url", "") or h2.get("profile_url", ""),
                            snippet=(
                                f"Corroborated identical public WhatsApp number (+{num}) "
                                f"shared across {h1['platform']}/@{h1['handle_name']} and {h2['platform']}/@{h2['handle_name']}"
                            )
                        )
                        corroborations.append((h1, h2, evidence))

        if corroborations:
            logger.info(f"WhatsAppNumberMatcher found {len(corroborations)} cross-platform corroborations")
        return corroborations
