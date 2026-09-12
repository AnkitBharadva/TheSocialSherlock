"""
Near-Duplicate Story Clustering Engine.
Folds multi-wire reprints into single StoryCluster canonical nodes with citation weights.
"""

from __future__ import annotations
import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Tuple

from news_aggregator_agent.config import config
from news_aggregator_agent.models.article import ProcessedArticle, StoryCluster
from news_aggregator_agent.deduplication.minhash_service import MinHashService
from news_aggregator_agent.deduplication.simhash_service import SimHashService

logger = logging.getLogger(__name__)


class StoryClusterer:
    """
    Rolling Near-Duplicate Story Clustering Engine.
    Employs 128-permutation MinHash and LSH indexing with 0.85-0.88 Jaccard threshold.
    """

    def __init__(
        self,
        threshold: Optional[float] = None,
        rolling_window_hours: Optional[int] = None
    ):
        self.threshold = threshold or config.deduplication.jaccard_similarity_threshold
        self.rolling_window_hours = rolling_window_hours or config.deduplication.rolling_window_hours
        self.minhash_service = MinHashService(
            num_perm=config.deduplication.minhash_num_permutations,
            threshold=self.threshold
        )
        self.simhash_service = SimHashService(
            bit_length=config.deduplication.simhash_bit_length
        )

        # Active StoryClusters keyed by cluster_id
        self.clusters: Dict[str, StoryCluster] = {}
        # MinHash objects keyed by cluster_id for fast comparison
        self._cluster_minhashes: Dict[str, Any] = {}

    def cluster_article(self, article: ProcessedArticle) -> Tuple[StoryCluster, bool]:
        """
        Process an incoming article:
        1. Compute MinHash & SimHash.
        2. Query LSH index for near-duplicate story clusters in the last 24 hours.
        3. If Jaccard >= threshold, fold into existing cluster and increment citation weight.
        4. Otherwise, create a new StoryCluster and designate this article as canonical.
        
        Returns:
            Tuple[StoryCluster, bool]: (cluster, is_new_cluster)
        """
        self._prune_expired_clusters()

        # Combine title and body text for fingerprinting (giving weight to title)
        clustering_text = f"{article.title}\n{article.title}\n{article.body_text}"
        
        m = self.minhash_service.compute_minhash(clustering_text)
        article.minhash_signature = self.minhash_service.get_signature_list(m)
        article.simhash_value = self.simhash_service.compute_simhash(clustering_text)

        # Query LSH index for candidate cluster matches
        candidate_cluster_ids = self.minhash_service.query_lsh(m)

        best_cluster: Optional[StoryCluster] = None
        best_similarity: float = 0.0

        for cid in candidate_cluster_ids:
            if cid in self.clusters and cid in self._cluster_minhashes:
                cluster_m = self._cluster_minhashes[cid]
                sim = self.minhash_service.compute_jaccard_similarity(m, cluster_m)
                if sim >= self.threshold and sim > best_similarity:
                    best_similarity = sim
                    best_cluster = self.clusters[cid]

        # If LSH didn't find candidate, also check recent clusters directly if under threshold
        if not best_cluster:
            cutoff = datetime.now(timezone.utc) - timedelta(hours=self.rolling_window_hours)
            for cid, cluster in self.clusters.items():
                if cluster.last_updated_at < cutoff:
                    continue
                if cid in self._cluster_minhashes:
                    cluster_m = self._cluster_minhashes[cid]
                    sim = self.minhash_service.compute_jaccard_similarity(m, cluster_m)
                    if sim >= self.threshold and sim > best_similarity:
                        best_similarity = sim
                        best_cluster = cluster

        if best_cluster:
            # Match found! Fold duplicate into existing cluster
            logger.info(
                f"Near-duplicate found (Jaccard={best_similarity:.3f}): "
                f"'{article.title}' -> Cluster '{best_cluster.canonical_title}'"
            )
            best_cluster.add_duplicate(article)
            article.cluster_id = best_cluster.cluster_id
            return best_cluster, False
        else:
            # Create new StoryCluster
            cluster_id = f"cls_{article.article_id}"
            new_cluster = StoryCluster(
                cluster_id=cluster_id,
                canonical_article_id=article.article_id,
                canonical_title=article.title,
                canonical_url=article.url,
                canonical_domain=article.source_domain,
                article_ids=[article.article_id],
                source_domains=[article.source_domain],
                citation_weight=1,
                first_seen_at=article.published_at,
                last_updated_at=datetime.now(timezone.utc),
                minhash_signature=article.minhash_signature,
                summary=article.body_text[:300] + "..." if len(article.body_text) > 300 else article.body_text
            )

            self.clusters[cluster_id] = new_cluster
            self._cluster_minhashes[cluster_id] = m
            self.minhash_service.insert_to_lsh(cluster_id, m)

            article.cluster_id = cluster_id
            logger.info(f"Created new canonical StoryCluster '{article.title}' (ID: {cluster_id})")
            return new_cluster, True

    def _prune_expired_clusters(self) -> None:
        """Remove clusters older than rolling window to bound memory usage."""
        cutoff = datetime.now(timezone.utc) - timedelta(hours=self.rolling_window_hours * 2)
        expired_ids = [
            cid for cid, cl in self.clusters.items()
            if cl.last_updated_at < cutoff
        ]
        for cid in expired_ids:
            self.minhash_service.remove_from_lsh(cid)
            self._cluster_minhashes.pop(cid, None)
            self.clusters.pop(cid, None)

    def load_stored_clusters(self, clusters: List[StoryCluster]) -> None:
        """Hydrate in-memory clusters and LSH index with stored clusters on startup."""
        for c in clusters:
            if c.cluster_id not in self.clusters:
                self.clusters[c.cluster_id] = c
                clustering_text = f"{c.canonical_title}\n{c.canonical_title}\n{c.summary or ''}"
                m = self.minhash_service.compute_minhash(clustering_text)
                self._cluster_minhashes[c.cluster_id] = m
                try:
                    self.minhash_service.insert_to_lsh(c.cluster_id, m)
                except Exception as exc:
                    logger.debug(f"Could not re-index cluster {c.cluster_id} to LSH: {exc}")
        logger.info(f"StoryClusterer hydrated {len(self.clusters)} clusters into LSH index.")

    def get_cluster(self, cluster_id: str) -> Optional[StoryCluster]:
        """Retrieve StoryCluster by ID."""
        return self.clusters.get(cluster_id)

    def get_all_clusters(self, min_citation_weight: int = 1) -> List[StoryCluster]:
        """Return all clusters, sorted by citation weight descending."""
        clusters = [c for c in self.clusters.values() if c.citation_weight >= min_citation_weight]
        return sorted(clusters, key=lambda c: c.citation_weight, reverse=True)
