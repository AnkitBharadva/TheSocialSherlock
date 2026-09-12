"""
Multi-Stage Entity Linking & Disambiguation Engine.
Orchestrates:
  Extracted Mention -> Stage 1 Candidate Generation (BM25/Alias/Wiki)
                    -> Stage 2 Contextual Cross-Encoder & Graph Prior Reranker
                    -> NIL Detection & Deterministic URI Fallback
"""

from __future__ import annotations
import logging
from typing import List, Dict, Optional, Tuple, Set

from news_aggregator_agent.config import config
from news_aggregator_agent.models.entity import (
    EntityType,
    EntityMention,
    CandidateEntity,
    EntityLinkResult,
    CanonicalEntity,
)
from news_aggregator_agent.entity_linking.knowledge_base import KnowledgeBase
from news_aggregator_agent.entity_linking.candidate_generator import CandidateGenerator
from news_aggregator_agent.entity_linking.contextual_reranker import ContextualReranker
from news_aggregator_agent.entity_linking.nil_detector import NILDetector

logger = logging.getLogger(__name__)


class MultiStageEntityLinker:
    """
    Two-stage retrieve-and-rerank entity linking pipeline with graph prior and NIL detection.
    """

    def __init__(self, kb: Optional[KnowledgeBase] = None):
        self.kb = kb or KnowledgeBase()
        self.candidate_generator = CandidateGenerator(kb=self.kb)
        self.reranker = ContextualReranker()
        self.nil_detector = NILDetector()

    async def link_mentions(
        self,
        mentions: List[EntityMention],
        article_text: str,
        article_url: str = ""
    ) -> List[EntityLinkResult]:
        """
        Link a collection of extracted mentions from an article:
        1. Extract all mention texts for graph-neighborhood co-occurrence context.
        2. Generate top candidates (Stage 1).
        3. Score context overlap and apply graph prior (Stage 2).
        4. Detect NIL / provision canonical URI.
        """
        results: List[EntityLinkResult] = []
        if not mentions:
            return results

        # Co-occurring entity names across the article
        co_occurring = [m.text for m in mentions]

        for mention in mentions:
            # Skip dates or generic MISC without letters
            if mention.entity_type == EntityType.DATE or not any(c.isalpha() for c in mention.text):
                continue

            # Stage 1: Candidate Generation
            candidates = await self.candidate_generator.generate_candidates(mention, top_k=5)

            # Stage 2: Contextual & Graph-Prior Reranking
            reranked_candidates = self.reranker.rerank_candidates(
                mention=mention,
                candidates=candidates,
                article_text=article_text,
                co_occurring_entities=co_occurring
            )

            best_candidate = reranked_candidates[0] if reranked_candidates else None

            # NIL Detection
            is_nil, entity_uri, final_conf = self.nil_detector.evaluate_candidate(
                mention=mention,
                best_candidate=best_candidate
            )

            canonical_name = best_candidate.canonical_name if (best_candidate and not is_nil) else mention.text.strip()
            qid = best_candidate.qid if (best_candidate and not is_nil) else None
            stage = "GRAPH_PRIOR" if (best_candidate and best_candidate.graph_prior_score > 0) else ("STAGE2_RERANK" if not is_nil else "NIL_FALLBACK")

            res = EntityLinkResult(
                mention_id=mention.mention_id,
                mention_text=mention.text,
                linked_entity_id=entity_uri,
                canonical_name=canonical_name,
                entity_type=mention.entity_type,
                qid=qid,
                confidence_score=final_conf,
                stage_resolved=stage,
                is_nil=is_nil,
                candidates_considered=reranked_candidates
            )
            results.append(res)

        logger.info(f"Successfully linked {len(results)} mentions (NIL count: {sum(1 for r in results if r.is_nil)})")
        return results

    def link_mentions_sync(
        self,
        mentions: List[EntityMention],
        article_text: str
    ) -> List[EntityLinkResult]:
        """Synchronous version for local testing."""
        results: List[EntityLinkResult] = []
        co_occurring = [m.text for m in mentions]

        for mention in mentions:
            if mention.entity_type == EntityType.DATE:
                continue

            candidates = self.candidate_generator.generate_candidates_sync(mention, top_k=5)
            reranked_candidates = self.reranker.rerank_candidates(
                mention=mention,
                candidates=candidates,
                article_text=article_text,
                co_occurring_entities=co_occurring
            )

            best_candidate = reranked_candidates[0] if reranked_candidates else None
            is_nil, entity_uri, final_conf = self.nil_detector.evaluate_candidate(
                mention=mention,
                best_candidate=best_candidate
            )

            canonical_name = best_candidate.canonical_name if (best_candidate and not is_nil) else mention.text.strip()
            qid = best_candidate.qid if (best_candidate and not is_nil) else None
            stage = "STAGE2_RERANK" if not is_nil else "NIL_FALLBACK"

            results.append(
                EntityLinkResult(
                    mention_id=mention.mention_id,
                    mention_text=mention.text,
                    linked_entity_id=entity_uri,
                    canonical_name=canonical_name,
                    entity_type=mention.entity_type,
                    qid=qid,
                    confidence_score=final_conf,
                    stage_resolved=stage,
                    is_nil=is_nil,
                    candidates_considered=reranked_candidates
                )
            )

        return results
