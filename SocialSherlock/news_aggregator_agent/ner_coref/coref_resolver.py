"""
Coreference Resolution Engine.
Resolves pronominal ('he', 'she', 'it', 'they') and descriptive references
('the senator', 'the prime minister', 'the CEO', 'the company', 'the bill')
to their canonical entity antecedent mentions.
"""

from __future__ import annotations
import re
import logging
from typing import List, Dict, Tuple, Optional, Set, Any
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class CorefCluster(BaseModel):
    antecedent_text: str
    antecedent_type: str  # "PERSON", "ORG", "LEGISLATION_BILL", "GPE", etc.
    gender: Optional[str] = None  # "M", "F", "N"
    is_plural: bool = False
    sentence_idx: int = 0
    aliases: List[str] = []


class CoreferenceResolver:
    """
    Lightweight rule-and-heuristic coreference resolver.
    Resolves pronouns and definite descriptions back to canonical entities.
    """

    PRONOUNS_MASC = {"he", "him", "his", "himself"}
    PRONOUNS_FEM = {"she", "her", "hers", "herself"}
    PRONOUNS_NEUT = {"it", "its", "itself"}
    PRONOUNS_PLURAL = {"they", "them", "their", "theirs", "themselves"}

    DESCRIPTIVE_PATTERNS = [
        (r"\b(?:the|this)\s+(?:senator|congressman|congresswoman|representative|lawmaker|legislator)\b", "PERSON_POLITICIAN"),
        (r"\b(?:the|this)\s+(?:president|prime minister|premier|chancellor|governor|mayor)\b", "PERSON_EXECUTIVE"),
        (r"\b(?:the|this)\s+(?:ceo|chief executive|cfo|cto|founder|chairman|chairwoman|executive)\b", "PERSON_BUSINESS"),
        (r"\b(?:the|this)\s+(?:judge|justice|prosecutor|attorney general|solicitor general)\b", "PERSON_LEGAL"),
        (r"\b(?:the|this)\s+(?:company|corporation|firm|tech giant|automaker|bank|conglomerate|startup)\b", "ORG"),
        (r"\b(?:the|this)\s+(?:agency|department|bureau|commission|ministry|committee|administration)\b", "ORG_GOV"),
        (r"\b(?:the|this)\s+(?:bill|legislation|act|resolution|statute|measure|amendment|treaty)\b", "LEGISLATION_BILL"),
        (r"\b(?:the|this)\s+(?:case|trial|lawsuit|litigation|appeal|hearing|ruling)\b", "LEGAL_CASE"),
        (r"\b(?:the|this)\s+(?:protest|demonstration|rally|strike|march|movement)\b", "PROTEST_EVENT"),
    ]

    def __init__(self, max_sentence_window: int = 3):
        self.max_sentence_window = max_sentence_window

    def split_sentences(self, text: str) -> List[str]:
        """Split text into sentences while respecting abbreviations."""
        sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"])", text)
        return [s.strip() for s in sentences if s.strip()]

    def resolve_coreferences(
        self,
        text: str,
        initial_entities: Optional[List[Dict[str, Any]]] = None
    ) -> Tuple[str, List[Dict[str, Any]]]:
        """
        Resolve coreferences in text.
        Returns:
            Tuple[str, List[Dict[str, Any]]]: (resolved_text, coref_mappings)
        """
        sentences = self.split_sentences(text)
        resolved_sentences: List[str] = []
        coref_mappings: List[Dict[str, Any]] = []

        active_entities: List[CorefCluster] = []

        if initial_entities:
            for ent in initial_entities:
                active_entities.append(
                    CorefCluster(
                        antecedent_text=ent["text"],
                        antecedent_type=ent.get("type", "PERSON"),
                        sentence_idx=0
                    )
                )

        for s_idx, sent in enumerate(sentences):
            working_sent = sent

            # 1. First scan sentence for prominent proper entities and register them
            new_prompts = self._find_prominent_entities(working_sent, s_idx)
            for p in new_prompts:
                active_entities.insert(0, p)

            # 2. Check for descriptive references (e.g. "the senator", "the company", "the bill")
            for pattern, cat in self.DESCRIPTIVE_PATTERNS:
                for match in re.finditer(pattern, working_sent, re.IGNORECASE):
                    matched_desc = match.group(0)
                    antecedent = self._find_antecedent_for_category(cat, active_entities, s_idx)
                    if antecedent:
                        coref_mappings.append({
                            "original_text": matched_desc,
                            "resolved_to": antecedent.antecedent_text,
                            "antecedent_type": antecedent.antecedent_type,
                            "sentence_idx": s_idx,
                            "method": "descriptive_reference"
                        })

            # 3. Check for pronominal references (he, she, it, they)
            words = re.findall(r"\b[A-Za-z]+\b", working_sent)
            for w in words:
                lw = w.lower()
                antecedent: Optional[CorefCluster] = None
                if lw in self.PRONOUNS_MASC:
                    antecedent = self._find_antecedent_by_gender("M", active_entities, s_idx)
                elif lw in self.PRONOUNS_FEM:
                    antecedent = self._find_antecedent_by_gender("F", active_entities, s_idx)
                elif lw in self.PRONOUNS_NEUT:
                    antecedent = self._find_antecedent_by_type(["ORG", "LEGISLATION_BILL", "GPE", "EVENT"], active_entities, s_idx)

                if antecedent:
                    coref_mappings.append({
                        "original_text": w,
                        "resolved_to": antecedent.antecedent_text,
                        "antecedent_type": antecedent.antecedent_type,
                        "sentence_idx": s_idx,
                        "method": "pronominal"
                    })

            resolved_sentences.append(working_sent)

        resolved_full_text = " ".join(resolved_sentences)
        return resolved_full_text, coref_mappings

    def _find_prominent_entities(self, sentence: str, s_idx: int) -> List[CorefCluster]:
        """Detect obvious titular names like 'Senator Bernie Sanders', 'Senator JD Vance', 'Apple Inc.'"""
        clusters: List[CorefCluster] = []

        # Titular Persons: e.g. "Senator JD Vance", "Senator Bernie Sanders", "President Biden", "CEO Sam Altman"
        title_match = re.finditer(
            r"\b(Senator|President|Prime Minister|Premier|Governor|Mayor|CEO|Justice|Judge|Secretary|Representative|Minister)\s+([A-Z][A-Za-z0-9\.\-]+(?:\s+[A-Z][A-Za-z0-9\.\-]+)*)\b",
            sentence
        )
        for m in title_match:
            title = m.group(1)
            full_name = f"{title} {m.group(2)}"
            name_only = m.group(2).strip()
            clusters.append(
                CorefCluster(
                    antecedent_text=name_only,
                    antecedent_type="PERSON",
                    sentence_idx=s_idx,
                    aliases=[full_name, name_only, name_only.split()[-1]]
                )
            )

        # Corporate / Org entities with suffix
        org_match = re.finditer(
            r"\b([A-Z][A-Za-z0-9]+(?:\s+[A-Z][A-Za-z0-9]+)*\s+(?:Inc\.|Corp\.|Corporation|LLC|Ltd\.|Group|Foundation|Commission|Department|Agency))\b",
            sentence
        )
        for m in org_match:
            org_name = m.group(1).strip()
            clusters.append(
                CorefCluster(
                    antecedent_text=org_name,
                    antecedent_type="ORG",
                    sentence_idx=s_idx,
                    aliases=[org_name]
                )
            )

        # General Proper Nouns (e.g. "Bill Gates", "Elon Musk")
        cap_match = re.finditer(r"\b([A-Z][a-z]+\s+[A-Z][a-z]+)\b", sentence)
        for m in cap_match:
            name = m.group(1).strip()
            if not any(c.antecedent_text == name for c in clusters):
                clusters.append(
                    CorefCluster(
                        antecedent_text=name,
                        antecedent_type="PERSON",
                        sentence_idx=s_idx,
                        aliases=[name]
                    )
                )

        return clusters

    def _find_antecedent_for_category(
        self,
        category: str,
        entities: List[CorefCluster],
        current_s_idx: int
    ) -> Optional[CorefCluster]:
        """Find most recent matching antecedent for a descriptive reference."""
        for ent in entities:
            if current_s_idx - ent.sentence_idx > self.max_sentence_window:
                continue
            if category.startswith("PERSON") and ent.antecedent_type == "PERSON":
                return ent
            if category.startswith("ORG") and ent.antecedent_type == "ORG":
                return ent
            if category == ent.antecedent_type:
                return ent
        return None

    def _find_antecedent_by_gender(
        self,
        gender: str,
        entities: List[CorefCluster],
        current_s_idx: int
    ) -> Optional[CorefCluster]:
        """Find most recent person entity."""
        for ent in entities:
            if current_s_idx - ent.sentence_idx > self.max_sentence_window:
                continue
            if ent.antecedent_type == "PERSON":
                return ent
        return None

    def _find_antecedent_by_type(
        self,
        types: List[str],
        entities: List[CorefCluster],
        current_s_idx: int
    ) -> Optional[CorefCluster]:
        """Find most recent entity matching one of the target types."""
        for ent in entities:
            if current_s_idx - ent.sentence_idx > self.max_sentence_window:
                continue
            if ent.antecedent_type in types:
                return ent
        return None
