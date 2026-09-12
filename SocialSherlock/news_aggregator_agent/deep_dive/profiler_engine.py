"""
Autonomous Deep-Dive & OSINT Personality Profiler Coordinator.
Orchestrates:
  Story Cluster -> Scout Query Expansion -> In-Depth Ingestion -> Deep Role Extraction -> Multi-Platform OSINT Resolver -> 360 Dossier & Graph Commit
"""

from __future__ import annotations
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime, timezone

from news_aggregator_agent.config import config
from news_aggregator_agent.models.article import StoryCluster, ProcessedArticle
from news_aggregator_agent.models.entity import CanonicalEntity, EntityType
from news_aggregator_agent.models.handle import SocialHandle, ContactPoint
from news_aggregator_agent.models.hitl import AuditLogEntry

from news_aggregator_agent.deep_dive.scout_agent import DeepDiveScout
from news_aggregator_agent.deep_dive.deep_extractor import DeepEntityRoleExtractor
from news_aggregator_agent.osint_resolution.handle_resolver import OSINTHandleResolver
from news_aggregator_agent.ingestion.orchestrator import MultiFeedIngestionPipeline
from news_aggregator_agent.graph.bitemporal_graph import BiTemporalKnowledgeGraph
from news_aggregator_agent.graph.storage import StorageManager

logger = logging.getLogger(__name__)


class AutonomousPersonalityProfiler:
    """
    Autonomous investigative deep-dive profiler.
    """

    def __init__(
        self,
        storage: Optional[StorageManager] = None,
        graph: Optional[BiTemporalKnowledgeGraph] = None,
        ingestion_pipeline: Optional[MultiFeedIngestionPipeline] = None
    ):
        self.storage = storage or StorageManager()
        self.knowledge_graph = graph or BiTemporalKnowledgeGraph()
        self.ingestion_pipeline = ingestion_pipeline or MultiFeedIngestionPipeline()

        self.scout = DeepDiveScout()
        self.deep_extractor = DeepEntityRoleExtractor()
        self.handle_resolver = OSINTHandleResolver()

    async def deep_dive_cluster(self, cluster_id: str) -> Dict[str, Any]:
        """
        Execute full autonomous deep-dive on an existing Story Cluster.
        """
        start_time = datetime.now(timezone.utc)
        logger.info(f"=== Starting Autonomous Deep-Dive for Cluster '{cluster_id}' ===")

        # 1. Fetch Cluster from Storage
        clusters = self.storage.get_all_clusters()
        cluster_dict = next((c for c in clusters if c["cluster_id"] == cluster_id), None)
        if not cluster_dict:
            raise ValueError(f"Cluster '{cluster_id}' not found in database.")

        canonical_url = cluster_dict["canonical_url"]
        canonical_title = cluster_dict["canonical_title"]

        # Fetch articles in cluster
        all_articles = self.storage.get_all_articles(limit=500)
        cluster_articles = [a for a in all_articles if a["cluster_id"] == cluster_id or a["url"] == canonical_url]
        combined_text = "\n\n".join([a["body_text"] for a in cluster_articles if a.get("body_text")])
        if not combined_text:
            combined_text = cluster_dict.get("summary", canonical_title)

        # 2. Scout Depth Evaluation & Query Expansion
        depth_score = self.scout.evaluate_story_depth(combined_text, canonical_title)
        cluster_obj = StoryCluster(
            cluster_id=cluster_id,
            canonical_article_id=cluster_dict["canonical_article_id"],
            canonical_title=canonical_title,
            canonical_url=canonical_url,
            canonical_domain=cluster_dict["canonical_domain"],
            citation_weight=cluster_dict["citation_weight"]
        )

        expansion_queries = await self.scout.generate_investigative_pivots(
            cluster=cluster_obj,
            sample_article_text=combined_text
        )
        logger.info(f"Generated {len(expansion_queries)} investigative search pivots.")

        # 3. Ingest In-Depth Articles across Expansion Queries
        ingested_pivot_articles: List[ProcessedArticle] = []
        import asyncio
        tasks = [
            self.ingestion_pipeline.ingest_topic(topic=q, limit=config.deep_dive.max_articles_per_pivot)
            for q in expansion_queries
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for res in results:
            if isinstance(res, list):
                for part in res:
                    self.storage.save_article(part)
                    ingested_pivot_articles.append(part)
            elif isinstance(res, Exception):
                logger.warning(f"Error fetching pivot query: {res}")

        # Combine corpus text
        corpus_texts = [combined_text] + [p.body_text for p in ingested_pivot_articles if p.body_text]
        full_corpus = "\n\n".join(corpus_texts)

        # 4. Deep Entity & Role Attribution Extraction
        deep_actors = await self.deep_extractor.extract_deep_actors(
            text=full_corpus,
            article_title=canonical_title
        )

        discovered_persons = deep_actors.get("persons", [])
        discovered_orgs = deep_actors.get("organizations", [])
        discovered_locs = deep_actors.get("locations", [])

        # 5. OSINT Multi-Platform Profile & Email Resolution
        enriched_entities: List[CanonicalEntity] = []
        total_handles_resolved = 0
        total_emails_discovered = 0

        # Process Persons
        for p_info in discovered_persons:
            p_name = p_info["name"]
            slug = CanonicalEntity.slugify(p_name)
            ent_id = f"entity://person/{slug}"

            entity = CanonicalEntity(
                entity_id=ent_id,
                canonical_slug=slug,
                canonical_name=p_name,
                entity_type=EntityType.PERSON,
                roles=[p_info["role"]] if p_info.get("role") else [],
                parent_organizations=[p_info["organization"]] if p_info.get("organization") else [],
                jurisdiction_regions=[p_info["country"], p_info.get("region", "")] if p_info.get("country") else [],
                aliases=p_info.get("aliases", []),
                bio_summary=f"{p_info.get('role', 'Public figure')} affiliated with {p_info.get('organization', 'government/institution')}. {p_info.get('stance_or_action', '')}",
                status="confirmed",
                confidence_score=0.95,
                source_articles=[canonical_url]
            )

            if p_info.get("stance_or_action"):
                entity.stances_and_actions.append({
                    "topic": canonical_title,
                    "action": p_info["stance_or_action"],
                    "recorded_at": datetime.now(timezone.utc).isoformat()
                })

            # Run OSINT Handle & Email Resolution
            handles, contacts = await self.handle_resolver.resolve_entity_handles(
                entity=entity,
                article_text=full_corpus,
                auto_generate_footprint=True
            )

            # Persist and link to story FIRST
            self.storage.save_entity(entity)
            self.knowledge_graph.add_entity(entity, source_url=canonical_url)
            self.knowledge_graph.link_entity_to_story(entity.entity_id, cluster_id, source_url=canonical_url)

            for h in handles:
                self.storage.save_handle(h)
                self.knowledge_graph.add_handle(h, link_to_entity=True)
                entity.social_handles.append(f"{h.platform.value}:@{h.handle_name} ({h.scope.value})")

            total_handles_resolved += len(handles)
            total_emails_discovered += len(contacts)

            enriched_entities.append(entity)

        # Process Organizations
        for o_info in discovered_orgs:
            o_name = o_info["name"]
            slug = CanonicalEntity.slugify(o_name)
            ent_id = f"entity://org/{slug}"

            org_entity = CanonicalEntity(
                entity_id=ent_id,
                canonical_slug=slug,
                canonical_name=o_name,
                entity_type=EntityType.ORG if o_info.get("org_type") != "POLITICAL_PARTY" else EntityType.POLITICAL_PARTY,
                jurisdiction_regions=[o_info.get("jurisdiction", "")] if o_info.get("jurisdiction") else [],
                bio_summary=f"{o_info.get('org_type', 'Organization')} operating in {o_info.get('jurisdiction', 'national jurisdiction')}.",
                status="confirmed",
                confidence_score=0.92,
                source_articles=[canonical_url]
            )

            handles, contacts = await self.handle_resolver.resolve_entity_handles(
                entity=org_entity,
                article_text=full_corpus,
                auto_generate_footprint=True
            )
            self.storage.save_entity(org_entity)
            self.knowledge_graph.add_entity(org_entity, source_url=canonical_url)
            self.knowledge_graph.link_entity_to_story(org_entity.entity_id, cluster_id, source_url=canonical_url)

            for h in handles:
                self.storage.save_handle(h)
                self.knowledge_graph.add_handle(h, link_to_entity=True)
                org_entity.social_handles.append(f"{h.platform.value}:@{h.handle_name} ({h.scope.value})")

            enriched_entities.append(org_entity)

        end_time = datetime.now(timezone.utc)
        duration = round((end_time - start_time).total_seconds(), 2)

        self.storage.log_audit(
            AuditLogEntry.create(
                action="CLUSTER_DEEP_DIVE_COMPLETE",
                actor="profiler_engine",
                entity_id=cluster_id,
                source_url=canonical_url,
                details={
                    "depth_score": depth_score,
                    "expansion_queries": expansion_queries,
                    "pivot_articles_ingested": len(ingested_pivot_articles),
                    "personalities_profiled": len(discovered_persons),
                    "organizations_profiled": len(discovered_orgs),
                    "handles_resolved": total_handles_resolved,
                    "emails_discovered": total_emails_discovered,
                    "execution_time_seconds": duration
                }
            )
        )

        return {
            "cluster_id": cluster_id,
            "status": "success",
            "execution_time_seconds": duration,
            "depth_score": depth_score,
            "expansion_queries": expansion_queries,
            "pivot_articles_count": len(ingested_pivot_articles),
            "profiled_persons": [
                {
                    "name": p.canonical_name,
                    "role": p.roles[0] if p.roles else "Public Figure",
                    "organization": p.parent_organizations[0] if p.parent_organizations else "Unknown",
                    "handles_count": len(p.social_handles),
                    "emails": p.contact_emails,
                    "entity_id": p.entity_id
                }
                for p in enriched_entities if p.entity_type == EntityType.PERSON
            ],
            "profiled_organizations": [
                {
                    "name": o.canonical_name,
                    "type": o.entity_type.value,
                    "handles_count": len(o.social_handles),
                    "entity_id": o.entity_id
                }
                for o in enriched_entities if o.entity_type in {EntityType.ORG, EntityType.POLITICAL_PARTY}
            ]
        }

    async def profile_single_entity(self, entity_id: str) -> CanonicalEntity:
        """
        Run multi-platform OSINT footprint profiling for a single specific entity.
        """
        entities = self.storage.get_all_entities()
        entity = next((e for e in entities if e.entity_id == entity_id or e.canonical_slug == entity_id), None)
        if not entity:
            raise ValueError(f"Entity '{entity_id}' not found.")

        handles, contacts = await self.handle_resolver.resolve_entity_handles(
            entity=entity,
            auto_generate_footprint=True
        )

        for h in handles:
            self.storage.save_handle(h)
            self.knowledge_graph.add_handle(h, link_to_entity=True)
            handle_str = f"{h.platform.value}:@{h.handle_name} ({h.scope.value})"
            if handle_str not in entity.social_handles:
                entity.social_handles.append(handle_str)

        self.storage.save_entity(entity)
        return entity
