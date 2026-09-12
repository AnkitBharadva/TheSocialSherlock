"""
Stage 1 — Candidate Generation Engine (High Recall).
Combines alias dictionary lookup, BM25 indexing, and live Wikidata retrieval.
"""

from __future__ import annotations
import logging
from typing import List, Dict, Set, Optional

from news_aggregator_agent.config import config
from news_aggregator_agent.models.entity import EntityMention, CandidateEntity
from news_aggregator_agent.entity_linking.knowledge_base import KnowledgeBase
from news_aggregator_agent.entity_linking.bm25_retriever import BM25Retriever

logger = logging.getLogger(__name__)


class CandidateGenerator:
    """
    Stage 1: Generates top-K entity candidates for an extracted mention.
    """

    def __init__(self, kb: Optional[KnowledgeBase] = None):
        self.kb = kb or KnowledgeBase()
        
        # Initialize BM25 index with seed KB entities
        initial_candidates = []
        for qid, ent in self.kb.entities.items():
            initial_candidates.append(
                CandidateEntity(
                    qid=qid,
                    canonical_name=ent["name"],
                    aliases=ent["aliases"],
                    description=ent["description"],
                    entity_type=ent["type"],
                    kb_url=f"https://www.wikidata.org/wiki/{qid}",
                    metadata={"keywords": ent.get("keywords", [])}
                )
            )
        self.bm25_retriever = BM25Retriever(initial_candidates)

    async def generate_candidates(
        self,
        mention: EntityMention,
        top_k: int = 5
    ) -> List[CandidateEntity]:
        """
        Generate candidate entities using:
        1. Exact/fuzzy local alias lookup
        2. BM25 over alias/bio index
        3. Live Wikidata API query if local results are insufficient
        """
        candidates_map: Dict[str, CandidateEntity] = {}

        # 1. Local KB alias lookup
        local_matches = self.kb.search_local(mention.text)
        for cand in local_matches:
            cand.bm25_score = cand.score
            key = cand.qid or cand.canonical_name
            candidates_map[key] = cand

        # 2. BM25 Retrieval
        bm25_matches = self.bm25_retriever.retrieve(mention.text, top_k=top_k)
        for cand, score in bm25_matches:
            key = cand.qid or cand.canonical_name
            if key in candidates_map:
                candidates_map[key].bm25_score = max(candidates_map[key].bm25_score, score)
            else:
                cand.bm25_score = score
                cand.score = score
                candidates_map[key] = cand

        # 3. Live Wikidata API lookup if we have few candidates
        if len(candidates_map) < 2:
            try:
                wiki_results = await self.kb.search_wikidata_api(mention.text, limit=top_k)
                for cand in wiki_results:
                    key = cand.qid or cand.canonical_name
                    if key not in candidates_map:
                        cand.bm25_score = 0.65
                        candidates_map[key] = cand
                        # Also feed new candidates into BM25 index for subsequent fast hits
                        self.bm25_retriever.add_candidates([cand])
            except Exception as e:
                logger.debug(f"Wikidata lookup skipped: {e}")

        # Return sorted by initial score
        results = list(candidates_map.values())
        results.sort(key=lambda c: c.bm25_score, reverse=True)
        return results[:top_k]

    def generate_candidates_sync(self, mention: EntityMention, top_k: int = 5) -> List[CandidateEntity]:
        """Synchronous candidate generation from local stores only."""
        candidates_map: Dict[str, CandidateEntity] = {}

        for cand in self.kb.search_local(mention.text):
            key = cand.qid or cand.canonical_name
            cand.bm25_score = cand.score
            candidates_map[key] = cand

        for cand, score in self.bm25_retriever.retrieve(mention.text, top_k=top_k):
            key = cand.qid or cand.canonical_name
            if key in candidates_map:
                candidates_map[key].bm25_score = max(candidates_map[key].bm25_score, score)
            else:
                cand.bm25_score = score
                candidates_map[key] = cand

        results = list(candidates_map.values())
        results.sort(key=lambda c: c.bm25_score, reverse=True)
        return results[:top_k]
