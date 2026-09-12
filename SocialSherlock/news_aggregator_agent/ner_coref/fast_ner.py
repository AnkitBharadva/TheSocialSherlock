"""
Fast-Layer Token and Span NER Engine.
High-precision extraction for standard high-frequency types: PERSON, ORG, GPE, LOC, DATE.
"""

from __future__ import annotations
import re
import logging
from typing import List, Dict, Set, Optional, Tuple

from news_aggregator_agent.models.entity import EntityType, EntityMention

logger = logging.getLogger(__name__)


class FastNER:
    """
    High-precision fast-layer Named Entity Recognizer for standard types.
    """

    KNOWN_GPE = {
        "united states", "usa", "us", "uk", "united kingdom", "china", "russia", "india",
        "germany", "france", "japan", "canada", "australia", "israel", "iran", "ukraine",
        "taiwan", "brazil", "mexico", "south korea", "north korea", "italy", "spain",
        "turkey", "saudi arabia", "egypt", "south africa", "pakistan", "indonesia",
        "washington", "london", "beijing", "moscow", "new delhi", "tokyo", "paris",
        "berlin", "ottawa", "canberra", "kyiv", "jerusalem", "tehran", "taipei",
        "california", "texas", "florida", "new york", "ohio", "pennsylvania", "illinois"
    }

    KNOWN_ORGS = {
        "google", "microsoft", "apple", "amazon", "meta", "facebook", "twitter", "openai",
        "nvidia", "anthropic", "tesla", "alphabet", "netflix", "deepmind", "spacex",
        "united nations", "un", "nato", "european union", "eu", "fbi", "cia", "nsa",
        "sec", "fcc", "ftc", "pentagon", "white house", "congress", "senate", "parliament",
        "world health organization", "who", "reuters", "associated press", "bbc", "cnn",
        "new york times", "wall street journal", "washington post", "bloomberg"
    }

    TITLES_PERSON = [
        "President", "Vice President", "Senator", "Representative", "Congressman", "Congresswoman",
        "Prime Minister", "Premier", "Chancellor", "Governor", "Mayor", "Ambassador",
        "Secretary", "Minister", "CEO", "CFO", "CTO", "COO", "Director", "Chairman",
        "Chairwoman", "General", "Admiral", "Colonel", "Justice", "Judge", "Attorney General",
        "Dr.", "Prof.", "Mr.", "Ms.", "Mrs."
    ]

    def __init__(self):
        # Compile titular pattern
        titles_regex = "|".join([re.escape(t) for t in self.TITLES_PERSON])
        self.person_title_pattern = re.compile(
            rf"\b({titles_regex})\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b"
        )
        
        # Corporate suffix pattern
        self.org_suffix_pattern = re.compile(
            r"\b([A-Z][A-Za-z0-9]+(?:\s+[A-Z][A-Za-z0-9]+)*\s+(?:Inc\.|Corp\.|Corporation|LLC|Ltd\.|Group|Foundation|Commission|Department|Agency|Institute|Association|Bank))\b"
        )

        # Standard capitalized multi-word proper names (2-4 words)
        self.capitalized_name_pattern = re.compile(
            r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})\b"
        )

    def extract_entities(self, text: str, article_id: str = "") -> List[EntityMention]:
        """Extract candidate entity mentions from text for high-frequency types."""
        mentions: List[EntityMention] = []
        seen_spans: Set[Tuple[int, int]] = set()

        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]

        # 1. Extract titular PERSON entities (high precision)
        for match in self.person_title_pattern.finditer(text):
            start, end = match.span()
            title = match.group(1)
            full_span_text = match.group(0)
            name_text = match.group(2)

            sent = self._find_containing_sentence(start, text, sentences)
            men = EntityMention(
                mention_id=EntityMention.generate_id(article_id, start, end, name_text),
                text=name_text,
                entity_type=EntityType.PERSON,
                start_char=start + len(title) + 1,
                end_char=end,
                sentence=sent,
                confidence=0.95,
                source_article_id=article_id,
                extraction_layer="fast"
            )
            mentions.append(men)
            seen_spans.add((start + len(title) + 1, end))
            seen_spans.add((start, end))

        # 2. Extract ORG with suffixes
        for match in self.org_suffix_pattern.finditer(text):
            start, end = match.span()
            org_text = match.group(1).strip()
            if (start, end) in seen_spans:
                continue

            sent = self._find_containing_sentence(start, text, sentences)
            men = EntityMention(
                mention_id=EntityMention.generate_id(article_id, start, end, org_text),
                text=org_text,
                entity_type=EntityType.ORG,
                start_char=start,
                end_char=end,
                sentence=sent,
                confidence=0.92,
                source_article_id=article_id,
                extraction_layer="fast"
            )
            mentions.append(men)
            seen_spans.add((start, end))

        # 3. Known ORG lookup
        for org in self.KNOWN_ORGS:
            pattern = re.compile(rf"\b{re.escape(org)}\b", re.IGNORECASE)
            for match in pattern.finditer(text):
                start, end = match.span()
                if self._span_overlaps(start, end, seen_spans):
                    continue

                matched_text = match.group(0)
                sent = self._find_containing_sentence(start, text, sentences)
                men = EntityMention(
                    mention_id=EntityMention.generate_id(article_id, start, end, matched_text),
                    text=matched_text,
                    entity_type=EntityType.ORG,
                    start_char=start,
                    end_char=end,
                    sentence=sent,
                    confidence=0.90,
                    source_article_id=article_id,
                    extraction_layer="fast"
                )
                mentions.append(men)
                seen_spans.add((start, end))

        # 4. Known GPE lookup
        for gpe in self.KNOWN_GPE:
            pattern = re.compile(rf"\b{re.escape(gpe)}\b", re.IGNORECASE)
            for match in pattern.finditer(text):
                start, end = match.span()
                if self._span_overlaps(start, end, seen_spans):
                    continue

                matched_text = match.group(0)
                sent = self._find_containing_sentence(start, text, sentences)
                men = EntityMention(
                    mention_id=EntityMention.generate_id(article_id, start, end, matched_text),
                    text=matched_text,
                    entity_type=EntityType.GPE,
                    start_char=start,
                    end_char=end,
                    sentence=sent,
                    confidence=0.90,
                    source_article_id=article_id,
                    extraction_layer="fast"
                )
                mentions.append(men)
                seen_spans.add((start, end))

        # 5. General Proper Nouns (PERSON / ORG heuristic)
        for match in self.capitalized_name_pattern.finditer(text):
            start, end = match.span()
            if self._span_overlaps(start, end, seen_spans):
                continue

            cap_text = match.group(1).strip()
            # Ignore start-of-sentence common words
            if start == 0 or text[start - 2 : start] in {". ", "! ", "? "}:
                # If first word is common word, skip
                first_word = cap_text.split()[0].lower()
                if first_word in {"the", "a", "an", "in", "on", "at", "when", "while", "after", "before", "however"}:
                    continue

            # Heuristic classify: 2-3 words typically PERSON unless known org
            ent_type = EntityType.PERSON if len(cap_text.split()) == 2 else EntityType.ORG
            sent = self._find_containing_sentence(start, text, sentences)

            men = EntityMention(
                mention_id=EntityMention.generate_id(article_id, start, end, cap_text),
                text=cap_text,
                entity_type=ent_type,
                start_char=start,
                end_char=end,
                sentence=sent,
                confidence=0.75,
                source_article_id=article_id,
                extraction_layer="fast"
            )
            mentions.append(men)
            seen_spans.add((start, end))

        return mentions

    def _span_overlaps(self, start: int, end: int, spans: Set[Tuple[int, int]]) -> bool:
        """Check if [start, end] intersects any existing span."""
        for s_start, s_end in spans:
            if not (end <= s_start or start >= s_end):
                return True
        return False

    def _find_containing_sentence(self, char_idx: int, full_text: str, sentences: List[str]) -> str:
        """Find the sentence string containing the given character index."""
        curr = 0
        for s in sentences:
            pos = full_text.find(s, curr)
            if pos != -1:
                if pos <= char_idx < pos + len(s):
                    return s
                curr = pos + len(s)
        return full_text[max(0, char_idx - 50) : min(len(full_text), char_idx + 50)]
