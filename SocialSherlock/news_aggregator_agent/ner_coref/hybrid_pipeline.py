"""
Hybrid NER & Coreference Pipeline Coordinator.
Executes:
  Raw Text -> Coreference Resolution -> Fast Layer NER -> Specialized Layer NER -> Span Reconciliation
"""

from __future__ import annotations
import logging
from typing import List, Dict, Set, Tuple, Any

from news_aggregator_agent.models.entity import EntityType, EntityMention
from news_aggregator_agent.ner_coref.coref_resolver import CoreferenceResolver
from news_aggregator_agent.ner_coref.fast_ner import FastNER
from news_aggregator_agent.ner_coref.specialized_ner import SpecializedNER

logger = logging.getLogger(__name__)


class HybridNERPipeline:
    """
    Two-tier Hybrid Named Entity Recognition with pre-NER coreference resolution.
    """

    def __init__(self):
        self.coref_resolver = CoreferenceResolver()
        self.fast_ner = FastNER()
        self.specialized_ner = SpecializedNER()

    async def extract_mentions(self, text: str, article_id: str = "") -> List[EntityMention]:
        """
        Execute full extraction pipeline:
        1. Coreference resolution (links 'he', 'the senator', 'the bill' to antecedent)
        2. Fast-tier NER (PERSON, ORG, GPE, LOC)
        3. Specialized-tier NER (LEGISLATION_BILL, PROTEST_EVENT, LEGAL_CASE, etc.)
        4. Span reconciliation & deduplication
        """
        if not text or not text.strip():
            return []

        # 1. Coreference resolution
        resolved_text, coref_mappings = self.coref_resolver.resolve_coreferences(text)

        # 2. Fast Tier NER
        fast_mentions = self.fast_ner.extract_entities(text, article_id=article_id)

        # 3. Specialized Tier NER
        specialized_mentions = await self.specialized_ner.extract_specialized(text, article_id=article_id)

        # 4. Integrate coreference-resolved mentions
        coref_mentions: List[EntityMention] = []
        for cmap in coref_mappings:
            orig = cmap["original_text"]
            antecedent = cmap["resolved_to"]
            etype_str = cmap.get("antecedent_type", "PERSON")
            try:
                etype = EntityType(etype_str)
            except ValueError:
                etype = EntityType.PERSON

            # Find occurrence of original pronoun/description in text
            pos = text.find(orig)
            if pos != -1:
                men = EntityMention(
                    mention_id=EntityMention.generate_id(article_id, pos, pos + len(orig), antecedent),
                    text=antecedent,  # Canonical resolved entity text
                    entity_type=etype,
                    start_char=pos,
                    end_char=pos + len(orig),
                    sentence=f"Resolved from '{orig}' -> '{antecedent}'",
                    confidence=0.85,
                    source_article_id=article_id,
                    is_coref_resolved=True,
                    original_mention_text=orig,
                    antecedent_text=antecedent,
                    extraction_layer="coref_resolved"
                )
                coref_mentions.append(men)

        # 5. Span reconciliation & deduplication
        all_candidates = specialized_mentions + fast_mentions + coref_mentions
        reconciled = self._reconcile_spans(all_candidates)

        logger.info(f"Extracted {len(reconciled)} reconciled entity mentions for article '{article_id}'")
        return reconciled

    def extract_mentions_sync(self, text: str, article_id: str = "") -> List[EntityMention]:
        """Synchronous version using rule-based specialized extraction."""
        if not text:
            return []

        resolved_text, coref_mappings = self.coref_resolver.resolve_coreferences(text)
        fast_mentions = self.fast_ner.extract_entities(text, article_id=article_id)
        specialized_mentions = self.specialized_ner.extract_via_patterns(text, article_id=article_id)

        all_candidates = specialized_mentions + fast_mentions
        return self._reconcile_spans(all_candidates)

    def _reconcile_spans(self, mentions: List[EntityMention]) -> List[EntityMention]:
        """
        Deduplicate overlapping spans:
        - Prefer longer specialized spans (e.g. 'CHIPS and Science Act' over 'Science')
        - Prefer higher confidence
        - Remove duplicate text mentions within same sentence
        """
        # Sort by confidence descending, then span length descending
        sorted_mentions = sorted(
            mentions,
            key=lambda m: (m.confidence, len(m.text)),
            reverse=True
        )

        reconciled: List[EntityMention] = []
        claimed_spans: Set[Tuple[int, int]] = set()
        seen_keys: Set[Tuple[str, str]] = set()

        for m in sorted_mentions:
            span = (m.start_char, m.end_char)
            text_key = (m.text.lower().strip(), m.entity_type.value)

            # Check if this exact text/type has already been recorded in the same article with higher score
            if text_key in seen_keys and not m.is_coref_resolved:
                continue

            # Check character span collision
            collision = False
            for c_start, c_end in claimed_spans:
                # If spans overlap
                if not (m.end_char <= c_start or m.start_char >= c_end):
                    collision = True
                    break

            if not collision or m.is_coref_resolved:
                reconciled.append(m)
                if not m.is_coref_resolved:
                    claimed_spans.add(span)
                seen_keys.add(text_key)

        return reconciled
