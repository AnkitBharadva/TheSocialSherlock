"""
Trinetra // High-Precision Cross-Encoder Reranking Engine.
Applies deep cross-attention reranking over retrieved vector candidates
to elevate precision, eliminate hallucinations, and order context documents.
Primary engine: FlashRank (lightweight ONNX-optimized ms-marco-MiniLM-L-12-v2).
Fallback engine: sentence-transformers CrossEncoder.
"""
import logging
from typing import List, Dict, Any, Optional

logger = logging.getLogger("trinetra.reranker")


class RerankerEngine:
    """Manages two-stage cross-encoder document reranking."""

    def __init__(self, model_name: str = "ms-marco-MiniLM-L-12-v2"):
        self.model_name = model_name
        self._flashrank_ranker = None
        self._cross_encoder = None
        self._init_attempted = False

    def _get_ranker(self):
        """Lazy-initialize reranker models."""
        if not self._init_attempted:
            self._init_attempted = True
            # Attempt 1: FlashRank (ultra-fast ONNX runtime)
            try:
                from flashrank import Ranker
                self._flashrank_ranker = Ranker(model_name=self.model_name)
                logger.info(f"[Reranker] Initialized FlashRank with model: {self.model_name}")
                return "flashrank"
            except Exception as e:
                logger.warning(f"[Reranker] FlashRank init failed ({e}), falling back to CrossEncoder")

            # Attempt 2: SentenceTransformer CrossEncoder
            try:
                from sentence_transformers import CrossEncoder
                self._cross_encoder = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
                logger.info("[Reranker] Initialized sentence-transformers CrossEncoder")
                return "cross_encoder"
            except Exception as e:
                logger.warning(f"[Reranker] CrossEncoder init failed ({e}), using lexical fallback")

        if self._flashrank_ranker is not None:
            return "flashrank"
        if self._cross_encoder is not None:
            return "cross_encoder"
        return "lexical"

    def rerank(
        self,
        query: str,
        documents: List[Dict[str, Any]],
        top_k: int = 6,
        min_score: float = 0.01,
    ) -> List[Dict[str, Any]]:
        """
        Rerank retrieved document dictionaries based on relevance to query.
        Returns list of documents sorted by reranked cross-attention score.
        """
        if not documents:
            return []
        if len(documents) <= 1:
            return documents[:top_k]

        engine = self._get_ranker()

        # 1. Format passages for reranker
        passages = []
        for idx, doc in enumerate(documents):
            payload = doc.get("payload", {}) if isinstance(doc, dict) else {}
            text = (
                payload.get("chunk_text")
                or payload.get("content_text")
                or doc.get("text")
                or doc.get("title")
                or str(payload)
            )
            passages.append({
                "id": idx,
                "text": text[:1500],
                "meta": doc
            })

        # 2. Execute Reranking
        try:
            if engine == "flashrank":
                from flashrank import RerankRequest
                req = RerankRequest(query=query, passages=passages)
                ranked_passages = self._flashrank_ranker.rerank(req)

                reranked_docs = []
                for rp in ranked_passages:
                    orig_doc = rp.get("meta") or passages[int(rp["id"])]["meta"]
                    score = float(rp.get("score", 0.0))
                    doc_copy = dict(orig_doc)
                    doc_copy["rerank_score"] = round(score, 4)
                    reranked_docs.append(doc_copy)

                filtered = [d for d in reranked_docs if d.get("rerank_score", 0.0) >= min_score]
                return filtered[:top_k] if filtered else reranked_docs[:top_k]

            elif engine == "cross_encoder":
                pairs = [[query, p["text"]] for p in passages]
                scores = self._cross_encoder.predict(pairs)

                scored_docs = []
                for p, score in zip(passages, scores):
                    doc_copy = dict(p["meta"])
                    doc_copy["rerank_score"] = round(float(score), 4)
                    scored_docs.append(doc_copy)

                scored_docs.sort(key=lambda x: x.get("rerank_score", 0.0), reverse=True)
                filtered = [d for d in scored_docs if d.get("rerank_score", 0.0) >= min_score]
                return filtered[:top_k] if filtered else scored_docs[:top_k]

        except Exception as e:
            logger.warning(f"[Reranker] Reranking execution failed ({e}), falling back to original ranking")

        # 3. Fallback: Return original documents preserving top_k
        return documents[:top_k]


# Singleton reranker instance
reranker_engine = RerankerEngine()
