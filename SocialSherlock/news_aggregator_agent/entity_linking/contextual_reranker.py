"""
Stage 2 — Contextual Cross-Encoder & Graph-Prior Reranking Engine.
Scores context overlap between article text and entity bio, applies entity-type consistency,
and adds graph-neighborhood prior boost.
"""

from __future__ import annotations
import re
import logging
from typing import List, Dict, Set, Optional, Tuple

from news_aggregator_agent.config import config
from news_aggregator_agent.models.entity import EntityMention, CandidateEntity, EntityType

logger = logging.getLogger(__name__)


class ContextualReranker:
    """
    Stage 2 Reranker: Evaluates candidate entities against article context, type consistency, and graph prior.
    """

    def __init__(self, graph_prior_weight: Optional[float] = None):
        self.graph_prior_weight = graph_prior_weight or config.entity_linking.graph_prior_boost_weight

    def rerank_candidates(
        self,
        mention: EntityMention,
        candidates: List[CandidateEntity],
        article_text: str,
        co_occurring_entities: Optional[List[str]] = None
    ) -> List[CandidateEntity]:
        """
        Rerank candidate entities using:
        1. Exact/fuzzy name & alias match score (0.45)
        2. Context overlap between article and entity bio (0.35)
        3. Graph-neighborhood prior from co-occurring entities (0.20)
        4. Entity type compatibility constraint
        """
        if not candidates:
            return []

        article_tokens = self._tokenize(article_text)
        sentence_tokens = self._tokenize(mention.sentence)
        co_entities_set = {e.lower().strip() for e in (co_occurring_entities or [])}

        mention_clean = mention.text.lower().strip()

        for cand in candidates:
            # 1. Name Match Score
            cand_name_clean = cand.canonical_name.lower().strip()
            aliases_clean = [a.lower().strip() for a in cand.aliases]

            if mention_clean == cand_name_clean or any(mention_clean == a for a in aliases_clean):
                name_score = 1.0
            elif any(mention_clean in a or a in mention_clean for a in aliases_clean):
                name_score = 0.90
            elif mention_clean in cand_name_clean or cand_name_clean in mention_clean:
                name_score = 0.85
            else:
                name_score = 0.40

            # 2. Context Overlap Score
            desc_tokens = self._tokenize(cand.description or "")
            keywords_set = set(k.lower().strip() for k in cand.metadata.get("keywords", []))
            cand_features = desc_tokens.union(keywords_set)

            if cand_features:
                sentence_overlap = len(cand_features.intersection(sentence_tokens))
                article_overlap = len(cand_features.intersection(article_tokens))
                context_score = min(1.0, (sentence_overlap * 0.40) + (article_overlap * 0.20))
                # If name is exact match and there is context overlap, raise floor
                if name_score >= 0.90 and (sentence_overlap > 0 or article_overlap > 0):
                    context_score = max(context_score, 0.80)
            else:
                context_score = 0.60 if name_score >= 0.90 else 0.40

            cand.context_overlap_score = context_score

            # 3. Graph-Neighborhood Prior Boost
            graph_prior_score = 0.0
            matched_co_entities: List[str] = []

            for co_ent in co_entities_set:
                if co_ent == mention_clean:
                    continue
                if (cand.description and co_ent in cand.description.lower()) or \
                   any(co_ent in k for k in keywords_set) or \
                   any(co_ent in a for a in aliases_clean):
                    graph_prior_score = min(1.0, graph_prior_score + 0.50)
                    matched_co_entities.append(co_ent)

            cand.graph_prior_score = graph_prior_score
            cand.metadata["graph_prior_matched"] = matched_co_entities

            # 4. Entity Type Compatibility Factor
            type_multiplier = 1.0
            if mention.entity_type != EntityType.MISC:
                if cand.entity_type == mention.entity_type:
                    type_multiplier = 1.05
                else:
                    type_multiplier = 0.40

            # Composite Rerank Score
            composite = (
                (0.45 * name_score) +
                (0.35 * context_score) +
                (0.20 * graph_prior_score)
            ) * type_multiplier

            cand.composite_score = round(min(1.0, composite), 4)
            cand.score = cand.composite_score

        ranked = sorted(candidates, key=lambda c: c.composite_score, reverse=True)
        return ranked

    def _tokenize(self, text: str) -> Set[str]:
        """Tokenize text into lower-case word set, removing stop words."""
        clean = re.sub(r"[^\w\s]", " ", text.lower())
        words = set(clean.split())
        stopwords = {"the", "a", "an", "and", "or", "in", "on", "at", "to", "for", "with", "by", "of", "is", "was", "are"}
        return words - stopwords
