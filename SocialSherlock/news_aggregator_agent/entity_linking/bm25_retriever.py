"""
BM25 Candidate Retrieval Engine.
Indexes entity aliases, names, and biographical descriptions for high-recall candidate generation.
"""

from __future__ import annotations
import math
import re
from typing import List, Dict, Tuple, Optional, Any
from rank_bm25 import BM25Okapi

from news_aggregator_agent.models.entity import CandidateEntity, EntityType


class BM25Retriever:
    """
    BM25 retriever indexing entity aliases, canonical names, and biographical descriptions.
    """

    def __init__(self, candidates: Optional[List[CandidateEntity]] = None):
        self.candidates: List[CandidateEntity] = candidates or []
        self.corpus_tokens: List[List[str]] = []
        self.bm25: Optional[BM25Okapi] = None
        if self.candidates:
            self._build_index()

    def _tokenize(self, text: str) -> List[str]:
        """Simple tokenizer for BM25."""
        clean = re.sub(r"[^\w\s]", " ", text.lower())
        return [w for w in clean.split() if len(w) > 1]

    def _build_index(self) -> None:
        """Construct Okapi BM25 index over candidate names, aliases, and descriptions."""
        self.corpus_tokens = []
        for cand in self.candidates:
            # Build search document
            doc_parts = [cand.canonical_name, cand.canonical_name]  # boost name
            doc_parts.extend(cand.aliases)
            if cand.description:
                doc_parts.append(cand.description)
            keywords = cand.metadata.get("keywords", [])
            doc_parts.extend(keywords)

            doc_text = " ".join(doc_parts)
            self.corpus_tokens.append(self._tokenize(doc_text))

        if self.corpus_tokens:
            self.bm25 = BM25Okapi(self.corpus_tokens)

    def add_candidates(self, new_candidates: List[CandidateEntity]) -> None:
        """Add new candidates and rebuild index."""
        seen_qids = {c.qid for c in self.candidates if c.qid}
        for nc in new_candidates:
            if nc.qid and nc.qid in seen_qids:
                continue
            self.candidates.append(nc)
            if nc.qid:
                seen_qids.add(nc.qid)
        self._build_index()

    def retrieve(self, query: str, top_k: int = 5) -> List[Tuple[CandidateEntity, float]]:
        """Retrieve top-K matching candidates with normalized BM25 scores [0.0, 1.0]."""
        if not self.bm25 or not self.candidates:
            return []

        tokens = self._tokenize(query)
        if not tokens:
            return []

        raw_scores = self.bm25.get_scores(tokens)
        max_score = max(raw_scores) if len(raw_scores) > 0 and max(raw_scores) > 0 else 1.0

        indexed_scores = [(self.candidates[i], float(raw_scores[i] / max_score)) for i in range(len(raw_scores))]
        # Filter non-zero scores and sort descending
        results = [item for item in indexed_scores if item[1] > 0.10]
        results.sort(key=lambda x: x[1], reverse=True)

        return results[:top_k]
