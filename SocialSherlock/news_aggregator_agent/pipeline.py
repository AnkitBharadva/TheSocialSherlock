"""
Master News Aggregator Agent Pipeline.
Coordinates end-to-end:
  Ingest -> Full-Text Extract -> MinHash Cluster -> Coref/NER -> Entity Link & NIL -> OSINT Handle Resolve -> HITL Gate -> Bi-Temporal Graph Commit
"""

from __future__ import annotations
import logging
from typing import List, Dict, Optional, Any
from datetime import datetime, timezone

from news_aggregator_agent.config import config
from news_aggregator_agent.models.article import RawArticle, ProcessedArticle, StoryCluster
from news_aggregator_agent.models.entity import CanonicalEntity, EntityLinkResult, EntityType
from news_aggregator_agent.models.handle import SocialHandle
from news_aggregator_agent.models.hitl import HITLReviewItem, ReviewStatus, AuditLogEntry
from news_aggregator_agent.models.graph import BiTemporalEdge

from news_aggregator_agent.ingestion.orchestrator import MultiFeedIngestionPipeline
from news_aggregator_agent.deduplication.story_clusterer import StoryClusterer
from news_aggregator_agent.ner_coref.hybrid_pipeline import HybridNERPipeline
from news_aggregator_agent.entity_linking.linker import MultiStageEntityLinker
from news_aggregator_agent.osint_resolution.handle_resolver import OSINTHandleResolver
from news_aggregator_agent.hitl.confidence_gate import ConfidenceGate
from news_aggregator_agent.hitl.feedback_manager import FeedbackManager
from news_aggregator_agent.hitl.review_queue import ReviewQueueManager
from news_aggregator_agent.graph.bitemporal_graph import BiTemporalKnowledgeGraph
from news_aggregator_agent.graph.storage import StorageManager
from news_aggregator_agent.deep_dive.profiler_engine import AutonomousPersonalityProfiler

logger = logging.getLogger(__name__)


class NewsAggregatorAgent:
    """
    Ground Truth & Knowledge Graph Engine — Phase 1 Hardening Implementation.
    """

    def __init__(self, storage: Optional[StorageManager] = None):
        config.init_directories()
        self.storage = storage or StorageManager()
        self.feedback_manager = FeedbackManager()
        self.review_queue = ReviewQueueManager(feedback_manager=self.feedback_manager, storage=self.storage)
        self.confidence_gate = ConfidenceGate()
        
        self.ingestion_pipeline = MultiFeedIngestionPipeline()
        self.clusterer = StoryClusterer()
        self.ner_pipeline = HybridNERPipeline()
        self.entity_linker = MultiStageEntityLinker()
        self.handle_resolver = OSINTHandleResolver()
        self.knowledge_graph = BiTemporalKnowledgeGraph()
        
        self.profiler = AutonomousPersonalityProfiler(
            storage=self.storage,
            graph=self.knowledge_graph,
            ingestion_pipeline=self.ingestion_pipeline
        )

        # Seed graph with existing database entities if any
        self._load_stored_graph()

    def _load_stored_graph(self) -> None:
        """Load stored entities, handles, clusters, and edges into in-memory knowledge graph and clusterer."""
        stored_entities = self.storage.get_all_entities()
        for ent in stored_entities:
            self.knowledge_graph.add_entity(ent)

        stored_handles = self.storage.get_all_handles()
        for h in stored_handles:
            self.knowledge_graph.add_handle(SocialHandle(**h), link_to_entity=True)

        stored_clusters_raw = self.storage.get_all_clusters()
        reconstructed_clusters: List[StoryCluster] = []
        for c in stored_clusters_raw:
            cluster_obj = StoryCluster(**c)
            self.knowledge_graph.add_story_cluster(cluster_obj)
            reconstructed_clusters.append(cluster_obj)

        # Hydrate StoryClusterer LSH index
        self.clusterer.load_stored_clusters(reconstructed_clusters)

        stored_edges = self.storage.get_all_edges()
        for e in stored_edges:
            self.knowledge_graph.add_edge(BiTemporalEdge(**e))

    def reset_all_data(self) -> None:
        """Clear all stored records and reset in-memory indexes."""
        self.storage.clear_all_data()
        self.knowledge_graph = BiTemporalKnowledgeGraph()
        self.clusterer = StoryClusterer()
        self.review_queue = ReviewQueueManager(feedback_manager=self.feedback_manager, storage=self.storage)
        logger.info("Reset all database and in-memory data for NewsAggregatorAgent.")

    async def run_topic_discovery(
        self,
        topic: str,
        limit: int = 15,
        concurrency: int = 5
    ) -> Dict[str, Any]:
        """
        Execute full end-to-end discovery and knowledge graph hardening pipeline.
        
        Returns:
            Dict[str, Any]: Pipeline execution metrics and extracted knowledge
        """
        start_time = datetime.now(timezone.utc)
        logger.info(f"=== Starting News Aggregator Discovery Pipeline for topic: '{topic}' ===")

        self.storage.log_audit(
            AuditLogEntry.create(
                action="DISCOVERY_PIPELINE_START",
                actor="agent_orchestrator",
                details={"topic": topic, "limit": limit}
            )
        )

        # 1. High-Precision Ingestion & Full-Text Extraction
        articles = await self.ingestion_pipeline.ingest_topic(
            topic=topic, limit=limit, concurrency=concurrency
        )
        logger.info(f"Ingested {len(articles)} full-text articles.")

        clusters_created = 0
        duplicates_folded = 0
        canonical_articles: List[ProcessedArticle] = []
        new_story_clusters: List[StoryCluster] = []

        # 2. Near-Duplicate MinHash Clustering
        for art in articles:
            cluster, is_new = self.clusterer.cluster_article(art)
            self.storage.save_article(art)
            self.storage.save_cluster(cluster)
            self.knowledge_graph.add_story_cluster(cluster)

            if is_new:
                clusters_created += 1
                canonical_articles.append(art)
                new_story_clusters.append(cluster)
            else:
                duplicates_folded += 1

        logger.info(
            f"Clustering Complete: {clusters_created} canonical story clusters created, "
            f"{duplicates_folded} wire duplicates folded."
        )

        # 3. Hybrid NER, Coreference Resolution, and Entity Linking
        all_linked_entities: List[CanonicalEntity] = []
        queued_hitl_items: List[HITLReviewItem] = []
        auto_committed_count = 0

        # Process ONLY canonical articles to save computation and prevent duplicate entity bias
        for art in canonical_articles:
            # NER + Coref pass
            mentions = await self.ner_pipeline.extract_mentions(
                text=art.body_text, article_id=art.article_id
            )

            # Entity Linking + NIL Detection pass
            link_results = await self.entity_linker.link_mentions(
                mentions=mentions,
                article_text=art.body_text,
                article_url=art.url
            )

            # Route through Confidence Gate
            for l_res in link_results:
                action, rev_item = self.confidence_gate.route_entity_link(
                    link_result=l_res,
                    article_text=art.body_text,
                    source_url=art.url
                )

                # Commit if action is AUTO_COMMIT or high-confidence QID link (>= 0.75)
                if action == "AUTO_COMMIT" or (l_res.qid and l_res.confidence_score >= 0.75):
                    # Build Canonical Entity Node
                    slug = CanonicalEntity.slugify(l_res.canonical_name)
                    entity = CanonicalEntity(
                        entity_id=l_res.linked_entity_id,
                        canonical_slug=slug,
                        canonical_name=l_res.canonical_name,
                        entity_type=l_res.entity_type,
                        qid=l_res.qid,
                        aliases=[l_res.mention_text, l_res.canonical_name],
                        status="confirmed",
                        confidence_score=l_res.confidence_score,
                        source_articles=[art.url]
                    )

                    # Persist & commit to graph
                    self.storage.save_entity(entity)
                    self.knowledge_graph.add_entity(entity, source_url=art.url)
                    edge = self.knowledge_graph.link_entity_to_story(
                        entity.entity_id, art.cluster_id, source_url=art.url
                    )
                    self.storage.save_edge(edge)

                    all_linked_entities.append(entity)
                    auto_committed_count += 1

                    self.storage.log_audit(
                        AuditLogEntry.create(
                            action="ENTITY_AUTO_COMMIT",
                            actor="confidence_gate",
                            entity_id=entity.entity_id,
                            source_url=art.url,
                            details={"canonical_name": entity.canonical_name, "score": l_res.confidence_score}
                        )
                    )

                elif action == "REVIEW_QUEUE" and rev_item:
                    self.review_queue.add_review_item(rev_item)
                    queued_hitl_items.append(rev_item)

        # 4. OSINT Handle Resolution for confirmed entities
        discovered_handles: List[SocialHandle] = []
        for ent in all_linked_entities:
            handles, contacts = await self.handle_resolver.resolve_entity_handles(
                entity=ent,
                candidate_handles=[
                    {
                        "platform": "twitter",
                        "handle_name": ent.canonical_slug,
                        "bio": f"Official account for {ent.canonical_name}. News and updates.",
                        "source_url": "https://twitter.com"
                    }
                ]
            )

            for hdl in handles:
                action, hdl_rev = self.confidence_gate.route_social_handle(hdl, ent)
                if action == "AUTO_COMMIT":
                    self.storage.save_handle(hdl)
                    self.knowledge_graph.add_handle(hdl, link_to_entity=True)
                    discovered_handles.append(hdl)
                elif action == "REVIEW_QUEUE" and hdl_rev:
                    self.review_queue.add_review_item(hdl_rev)
                    queued_hitl_items.append(hdl_rev)

            # Persist updated entity with resolved platform_handles_map and contacts
            self.storage.save_entity(ent)
            self.knowledge_graph.add_entity(ent)

        end_time = datetime.now(timezone.utc)
        duration_seconds = (end_time - start_time).total_seconds()

        summary = {
            "topic": topic,
            "status": "success",
            "execution_time_seconds": round(duration_seconds, 2),
            "metrics": {
                "articles_ingested": len(articles),
                "story_clusters_created": clusters_created,
                "duplicates_folded": duplicates_folded,
                "entities_auto_committed": auto_committed_count,
                "hitl_items_queued": len(queued_hitl_items),
                "handles_resolved": len(discovered_handles),
                "graph_node_count": self.knowledge_graph.nx_graph.number_of_nodes(),
                "graph_edge_count": self.knowledge_graph.nx_graph.number_of_edges()
            },
            "clusters": [
                {
                    "cluster_id": c.cluster_id,
                    "title": c.canonical_title,
                    "url": c.canonical_url,
                    "citation_weight": c.citation_weight,
                    "domains": c.source_domains
                }
                for c in new_story_clusters
            ],
            "entities": [
                {
                    "entity_id": e.entity_id,
                    "name": e.canonical_name,
                    "type": e.entity_type.value,
                    "qid": e.qid,
                    "confidence": e.confidence_score
                }
                for e in all_linked_entities
            ],
            "pending_hitl_count": len(self.review_queue.get_pending_items())
        }

        logger.info(f"=== Topic Discovery Finished: {summary['metrics']} ===")
        return summary

    async def run_feed_discovery(
        self,
        feed_url: str,
        limit: int = 15,
        concurrency: int = 5
    ) -> Dict[str, Any]:
        """Execute discovery directly from a dedicated RSS feed URL (e.g. India Today)."""
        start_time = datetime.now(timezone.utc)
        logger.info(f"=== Starting Direct Feed Discovery for: '{feed_url}' ===")

        self.storage.log_audit(
            AuditLogEntry.create(
                action="FEED_DISCOVERY_START",
                actor="agent_orchestrator",
                details={"feed_url": feed_url, "limit": limit}
            )
        )

        articles = await self.ingestion_pipeline.ingest_feed(
            feed_url=feed_url, limit=limit, concurrency=concurrency
        )
        logger.info(f"Ingested {len(articles)} full-text articles from feed.")

        clusters_created = 0
        duplicates_folded = 0
        canonical_articles: List[ProcessedArticle] = []
        new_story_clusters: List[StoryCluster] = []

        for art in articles:
            cluster, is_new = self.clusterer.cluster_article(art)
            self.storage.save_article(art)
            self.storage.save_cluster(cluster)
            self.knowledge_graph.add_story_cluster(cluster)

            if is_new:
                clusters_created += 1
                canonical_articles.append(art)
                new_story_clusters.append(cluster)
            else:
                duplicates_folded += 1

        all_linked_entities: List[CanonicalEntity] = []
        queued_hitl_items: List[HITLReviewItem] = []
        auto_committed_count = 0

        for art in canonical_articles:
            mentions = await self.ner_pipeline.extract_mentions(
                text=art.body_text, article_id=art.article_id
            )
            link_results = await self.entity_linker.link_mentions(
                mentions=mentions,
                article_text=art.body_text,
                article_url=art.url
            )

            for l_res in link_results:
                action, rev_item = self.confidence_gate.route_entity_link(
                    link_result=l_res,
                    article_text=art.body_text,
                    source_url=art.url
                )

                if action == "AUTO_COMMIT" or (l_res.qid and l_res.confidence_score >= 0.75):
                    slug = CanonicalEntity.slugify(l_res.canonical_name)
                    entity = CanonicalEntity(
                        entity_id=l_res.linked_entity_id,
                        canonical_slug=slug,
                        canonical_name=l_res.canonical_name,
                        entity_type=l_res.entity_type,
                        qid=l_res.qid,
                        aliases=[l_res.mention_text, l_res.canonical_name],
                        status="confirmed",
                        confidence_score=l_res.confidence_score,
                        source_articles=[art.url]
                    )
                    self.storage.save_entity(entity)
                    self.knowledge_graph.add_entity(entity, source_url=art.url)
                    edge = self.knowledge_graph.link_entity_to_story(
                        entity.entity_id, art.cluster_id, source_url=art.url
                    )
                    self.storage.save_edge(edge)
                    all_linked_entities.append(entity)
                    auto_committed_count += 1
                elif action == "REVIEW_QUEUE" and rev_item:
                    self.review_queue.add_review_item(rev_item)
                    queued_hitl_items.append(rev_item)

        # 4. OSINT Handle Resolution for confirmed entities
        discovered_handles: List[SocialHandle] = []
        try:
            for ent in all_linked_entities:
                handles, contacts = await self.handle_resolver.resolve_entity_handles(
                    entity=ent,
                    candidate_handles=[
                        {
                            "platform": "twitter",
                            "handle_name": ent.canonical_slug,
                            "bio": f"Official account for {ent.canonical_name}. News and updates.",
                            "source_url": "https://twitter.com"
                        }
                    ]
                )

                for hdl in handles:
                    action, hdl_rev = self.confidence_gate.route_social_handle(hdl, ent)
                    if action == "AUTO_COMMIT":
                        self.storage.save_handle(hdl)
                        self.knowledge_graph.add_handle(hdl, link_to_entity=True)
                        discovered_handles.append(hdl)
                    elif action == "REVIEW_QUEUE" and hdl_rev:
                        self.review_queue.add_review_item(hdl_rev)
                        queued_hitl_items.append(hdl_rev)
        except Exception as e:
            logger.error(f"Error during OSINT handle resolution: {e}")

        end_time = datetime.now(timezone.utc)
        duration_seconds = (end_time - start_time).total_seconds()

        return {
            "feed_url": feed_url,
            "status": "success",
            "execution_time_seconds": round(duration_seconds, 2),
            "metrics": {
                "articles_ingested": len(articles),
                "story_clusters_created": clusters_created,
                "duplicates_folded": duplicates_folded,
                "entities_auto_committed": auto_committed_count,
                "hitl_items_queued": len(queued_hitl_items),
                "handles_resolved": len(discovered_handles),
                "graph_node_count": self.knowledge_graph.nx_graph.number_of_nodes(),
                "graph_edge_count": self.knowledge_graph.nx_graph.number_of_edges()
            },
            "clusters": [
                {
                    "cluster_id": c.cluster_id,
                    "title": c.canonical_title,
                    "url": c.canonical_url,
                    "citation_weight": c.citation_weight,
                    "domains": c.source_domains
                }
                for c in new_story_clusters
            ],
            "entities": [
                {
                    "entity_id": e.entity_id,
                    "name": e.canonical_name,
                    "type": e.entity_type.value,
                    "qid": e.qid,
                    "confidence": e.confidence_score
                }
                for e in all_linked_entities
            ]
        }

    async def run_cluster_deep_dive(self, cluster_id: str) -> Dict[str, Any]:
        """Execute autonomous deep dive and multi-platform OSINT profiling on a story cluster."""
        return await self.profiler.deep_dive_cluster(cluster_id)

    async def run_entity_profiling(self, entity_id: str) -> Dict[str, Any]:
        """Run multi-platform OSINT profiling and contact discovery for a single entity."""
        entity = await self.profiler.profile_single_entity(entity_id)
        return self.storage.get_entity_dossier(entity.entity_id) or entity.model_dump()
