"""
Qdrant vector store connection wrapper.
Handles collection creation, upserting, and similarity search.
"""
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance, VectorParams, PointStruct,
    Filter, FieldCondition, MatchValue
)
from sentence_transformers import SentenceTransformer
from typing import Optional
import uuid
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import config


class QdrantManager:
    """Manages Qdrant vector store operations."""

    def __init__(self):
        self.client = QdrantClient(url=config.QDRANT_URL)
        self.collection_name = config.QDRANT_COLLECTION
        self.model = None  # Lazy-loaded

    def _get_model(self):
        """Lazy-load the embedding model."""
        if self.model is None and not getattr(self, "_model_failed", False):
            try:
                self.model = SentenceTransformer(config.EMBEDDING_MODEL)
            except Exception:
                self._model_failed = True
                self.model = None
        return self.model

    def ensure_collection(self):
        """Create the collection if it doesn't exist."""
        collections = [c.name for c in self.client.get_collections().collections]
        if self.collection_name not in collections:
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=config.EMBEDDING_DIMENSION,
                    distance=Distance.COSINE,
                ),
            )
            print(f"[Qdrant] Created collection: {self.collection_name}")

    def embed_text(self, text: str) -> list[float]:
        """Generate embedding vector for a text string with multi-tier fallback."""
        try:
            model = self._get_model()
            if model is not None:
                return model.encode(text).tolist()
        except Exception:
            pass

        # Fallback 1: Local LLM embeddings endpoint
        try:
            import httpx
            resp = httpx.post(
                f"{config.LLM_BASE_URL}/embeddings",
                json={"input": text[:1000]},
                timeout=3.0
            )
            if resp.status_code == 200:
                data = resp.json()
                vec = data.get("data", [{}])[0].get("embedding", [])
                if len(vec) == config.EMBEDDING_DIMENSION:
                    return vec
        except Exception:
            pass

        # Fallback 2: Deterministic hash projection vector (ensures vectorizer always succeeds)
        import hashlib
        import math
        dim = config.EMBEDDING_DIMENSION
        vec = [0.0] * dim
        words = text.lower().split()
        if not words:
            return vec
        for i, w in enumerate(words[:200]):
            h = int(hashlib.md5(w.encode()).hexdigest(), 16)
            idx = h % dim
            val = ((h >> 8) % 1000) / 1000.0 - 0.5
            vec[idx] += val
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]

    def chunk_text(self, text: str, metadata: Optional[dict] = None) -> list[str]:
        """
        Split text into overlapping, sentence-respecting chunks for embedding.
        Optionally prepends context metadata header for enriched grounding.
        """
        if not text:
            return []

        # Optional provenance header for grounding
        header = ""
        if metadata:
            parts = []
            if metadata.get("platform"):
                parts.append(f"SOURCE: {str(metadata['platform']).upper()}")
            if metadata.get("author") or metadata.get("author_handle"):
                parts.append(f"AUTHOR: @{metadata.get('author') or metadata.get('author_handle')}")
            if metadata.get("title"):
                parts.append(f"TITLE: {str(metadata['title'])[:60]}")
            if metadata.get("published_at"):
                parts.append(f"DATE: {str(metadata['published_at'])[:10]}")
            if parts:
                header = f"[{' | '.join(parts)}]\n"

        # Split on sentence boundaries and paragraphs where possible
        paragraphs = [p.strip() for p in text.replace("\r\n", "\n").split("\n\n") if p.strip()]
        if not paragraphs:
            paragraphs = [text.strip()]

        raw_chunks = []
        current_words = []
        target_size = config.VECTOR_CHUNK_SIZE
        overlap = config.VECTOR_CHUNK_OVERLAP

        for para in paragraphs:
            para_words = para.split()
            if len(current_words) + len(para_words) <= target_size:
                current_words.extend(para_words)
            else:
                if current_words:
                    raw_chunks.append(" ".join(current_words))
                    # Retain overlap words
                    current_words = current_words[-overlap:] if len(current_words) > overlap else current_words
                current_words.extend(para_words)

        if current_words:
            raw_chunks.append(" ".join(current_words))

        # Attach context header to each chunk
        final_chunks = []
        for c in raw_chunks:
            chunk_content = f"{header}{c}".strip() if header else c.strip()
            if chunk_content:
                final_chunks.append(chunk_content)

        return final_chunks if final_chunks else [f"{header}{text[:2000]}".strip()]

    def upsert_document(
        self,
        text: str,
        metadata: dict,
        doc_id: Optional[str] = None,
    ) -> list[str]:
        """
        Chunk text with metadata context, embed, and upsert into Qdrant.
        Returns list of point IDs created.
        """
        self.ensure_collection()
        chunks = self.chunk_text(text, metadata=metadata)
        point_ids = []

        # Deterministic UUIDv5 namespace for idempotent chunk points
        QDRANT_NAMESPACE = uuid.UUID("a3b8e7c1-5d9f-4b2a-8c3e-1f0e2d4c6a8b")
        actual_doc_id = doc_id or str(uuid.uuid4())
        points = []
        for i, chunk in enumerate(chunks):
            point_id = str(uuid.uuid5(QDRANT_NAMESPACE, f"{actual_doc_id}_{i}"))
            vector = self.embed_text(chunk)
            payload = {
                **metadata,
                "chunk_index": i,
                "chunk_text": chunk,
                "total_chunks": len(chunks),
                "doc_id": actual_doc_id,
            }
            points.append(PointStruct(
                id=point_id,
                vector=vector,
                payload=payload,
            ))
            point_ids.append(point_id)

        # Batch upsert
        batch_size = 100
        for i in range(0, len(points), batch_size):
            self.client.upsert(
                collection_name=self.collection_name,
                points=points[i:i + batch_size],
            )

        return point_ids

    def search(
        self,
        query: str,
        limit: int = 10,
        platform_filter: Optional[str] = None,
        score_threshold: float = 0.0,
    ) -> list[dict]:
        """
        Semantic search: embed query, find nearest neighbors.
        Applies exact entity/keyword relevance boosting to support OSINT token fidelity.
        Returns list of {score, payload} dicts.
        """
        self.ensure_collection()
        query_vector = self.embed_text(query)

        search_filter = None
        if platform_filter:
            search_filter = Filter(
                must=[
                    FieldCondition(
                        key="platform",
                        match=MatchValue(value=platform_filter),
                    )
                ]
            )

        # Retrieve a broader candidate pool for exact token boosting & downstream reranking
        fetch_limit = min(limit * 2, 60)
        results = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            limit=fetch_limit,
            query_filter=search_filter,
            score_threshold=score_threshold,
        )

        # Extract high-value keyword terms (handles, words >= 4 chars)
        q_lower = query.lower()
        key_tokens = [w.strip() for w in q_lower.split() if len(w.strip()) >= 3 and not w.strip() in {"the", "and", "for", "with", "from", "about", "that", "this"}]

        scored_candidates = []
        for hit in getattr(results, "points", []):
            base_score = float(hit.score)
            payload = hit.payload or {}
            chunk_content = (payload.get("chunk_text") or payload.get("title") or "").lower()

            # Exact keyword boost (up to +0.15 for exact matches)
            boost = 0.0
            if key_tokens and chunk_content:
                matched_tokens = sum(1 for token in key_tokens if token in chunk_content)
                boost = min(0.15, (matched_tokens / len(key_tokens)) * 0.15)

            final_score = min(1.0, base_score + boost)
            scored_candidates.append({
                "score": final_score,
                "vector_score": base_score,
                "payload": payload,
            })

        # Re-sort by boosted score and slice to requested limit
        scored_candidates.sort(key=lambda x: x["score"], reverse=True)
        return scored_candidates[:limit]

    def get_collection_info(self) -> dict:
        """Get collection statistics."""
        try:
            info = self.client.get_collection(self.collection_name)
            return {
                "name": self.collection_name,
                "vectors_count": getattr(info, 'indexed_vectors_count', 0),
                "points_count": getattr(info, 'points_count', 0),
                "status": info.status.value if hasattr(info.status, 'value') else str(info.status),
            }
        except Exception:
            return {"name": self.collection_name, "status": "not_created"}


# Singleton instance
qdrant_manager = QdrantManager()
