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

    def chunk_text(self, text: str) -> list[str]:
        """Split text into overlapping chunks for embedding."""
        words = text.split()
        chunks = []
        step = config.VECTOR_CHUNK_SIZE - config.VECTOR_CHUNK_OVERLAP

        for i in range(0, len(words), step):
            chunk = " ".join(words[i:i + config.VECTOR_CHUNK_SIZE])
            if chunk.strip():
                chunks.append(chunk)

        return chunks if chunks else [text[:2000]]  # Fallback: first 2000 chars

    def upsert_document(
        self,
        text: str,
        metadata: dict,
        doc_id: Optional[str] = None,
    ) -> list[str]:
        """
        Chunk text, embed, and upsert into Qdrant.
        Returns list of point IDs created.
        """
        self.ensure_collection()
        chunks = self.chunk_text(text)
        point_ids = []

        points = []
        for i, chunk in enumerate(chunks):
            point_id = str(uuid.uuid4())
            vector = self.embed_text(chunk)
            payload = {
                **metadata,
                "chunk_index": i,
                "chunk_text": chunk,
                "total_chunks": len(chunks),
                "doc_id": doc_id or str(uuid.uuid4()),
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
        score_threshold: float = 0.3,
    ) -> list[dict]:
        """
        Semantic search: embed query, find nearest neighbors.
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

        # qdrant-client >= 1.11 uses query_points instead of search
        results = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            limit=limit,
            query_filter=search_filter,
            score_threshold=score_threshold,
        )

        return [
            {
                "score": hit.score,
                "payload": hit.payload,
            }
            for hit in getattr(results, "points", [])
        ]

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
