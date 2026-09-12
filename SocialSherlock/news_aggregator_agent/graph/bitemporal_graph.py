"""
Bi-Temporal Knowledge Graph Engine.
Maintains two independent timelines:
  1. Real-world validity: valid_from / valid_to
  2. Provenance timeline: asserted_at / source_url
Enables historical reconstruction and non-destructive handle/role updates.
"""

from __future__ import annotations
import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional, Set, Tuple, Any
import networkx as nx

from news_aggregator_agent.models.entity import CanonicalEntity, EntityType
from news_aggregator_agent.models.handle import SocialHandle, PlatformType
from news_aggregator_agent.models.article import StoryCluster, ProcessedArticle
from news_aggregator_agent.models.graph import BiTemporalEdge, KnowledgeGraphNode, GraphSnapshot

logger = logging.getLogger(__name__)


class BiTemporalKnowledgeGraph:
    """
    Bi-Temporal Knowledge Graph with NetworkX backend and point-in-time timeline query capabilities.
    """

    def __init__(self):
        # NetworkX multi-directed graph for relationships
        self.nx_graph = nx.MultiDiGraph()
        
        # Indexed entities, handles, clusters, and edges
        self.entities: Dict[str, CanonicalEntity] = {}
        self.handles: Dict[str, SocialHandle] = {}
        self.clusters: Dict[str, StoryCluster] = {}
        self.edges: Dict[str, BiTemporalEdge] = {}

    def add_entity(
        self,
        entity: CanonicalEntity,
        source_url: str = "",
        asserted_at: Optional[datetime] = None
    ) -> None:
        """Add or update an entity node in the knowledge graph."""
        self.entities[entity.entity_id] = entity
        self.nx_graph.add_node(
            entity.entity_id,
            node_type="ENTITY",
            label=entity.canonical_name,
            entity_type=entity.entity_type.value,
            qid=entity.qid,
            status=entity.status,
            source_url=source_url,
            asserted_at=asserted_at or datetime.now(timezone.utc)
        )

    def add_handle(
        self,
        handle: SocialHandle,
        link_to_entity: bool = True
    ) -> None:
        """Add social handle and establish bi-temporal HAS_HANDLE edge to entity."""
        self.handles[handle.handle_id] = handle
        self.nx_graph.add_node(
            handle.handle_id,
            node_type="SOCIAL_HANDLE",
            label=f"@{handle.handle_name} ({handle.platform.value})",
            platform=handle.platform.value,
            handle_name=handle.handle_name,
            profile_url=handle.profile_url,
            status=handle.status,
            valid_from=handle.valid_from,
            valid_to=handle.valid_to,
            asserted_at=handle.asserted_at,
            source_url=handle.source_url
        )

        if link_to_entity and handle.entity_id in self.entities:
            # Create bi-temporal edge
            edge_id = BiTemporalEdge.generate_id(
                handle.entity_id, handle.handle_id, "HAS_HANDLE", handle.source_url
            )
            edge = BiTemporalEdge(
                edge_id=edge_id,
                source_id=handle.entity_id,
                target_id=handle.handle_id,
                relation_type="HAS_HANDLE",
                valid_from=handle.valid_from,
                valid_to=handle.valid_to,
                asserted_at=handle.asserted_at,
                source_url=handle.source_url,
                confidence_score=handle.confidence_score,
                status=handle.status
            )
            self.add_edge(edge)

    def add_story_cluster(self, cluster: StoryCluster) -> None:
        """Add a StoryCluster node to the graph."""
        self.clusters[cluster.cluster_id] = cluster
        self.nx_graph.add_node(
            cluster.cluster_id,
            node_type="STORY_CLUSTER",
            label=cluster.canonical_title,
            canonical_url=cluster.canonical_url,
            citation_weight=cluster.citation_weight,
            first_seen_at=cluster.first_seen_at
        )

    def add_edge(self, edge: BiTemporalEdge) -> None:
        """Add a bi-temporal edge between two nodes."""
        self.edges[edge.edge_id] = edge
        self.nx_graph.add_edge(
            edge.source_id,
            edge.target_id,
            key=edge.edge_id,
            relation_type=edge.relation_type,
            valid_from=edge.valid_from,
            valid_to=edge.valid_to,
            asserted_at=edge.asserted_at,
            source_url=edge.source_url,
            confidence_score=edge.confidence_score,
            status=edge.status
        )

    def link_entity_to_story(
        self,
        entity_id: str,
        cluster_id: str,
        source_url: str,
        confidence: float = 1.0
    ) -> BiTemporalEdge:
        """Link an entity to a story cluster with MENTIONED_IN bi-temporal edge."""
        edge_id = BiTemporalEdge.generate_id(entity_id, cluster_id, "MENTIONED_IN", source_url)
        edge = BiTemporalEdge(
            edge_id=edge_id,
            source_id=entity_id,
            target_id=cluster_id,
            relation_type="MENTIONED_IN",
            asserted_at=datetime.now(timezone.utc),
            source_url=source_url,
            confidence_score=confidence,
            status="confirmed"
        )
        self.add_edge(edge)
        return edge

    def link_co_occurring_entities(
        self,
        entity_id_1: str,
        entity_id_2: str,
        source_url: str,
        confidence: float = 0.90
    ) -> BiTemporalEdge:
        """Link two co-occurring entities with CO_OCCURS_WITH bi-temporal edge."""
        edge_id = BiTemporalEdge.generate_id(entity_id_1, entity_id_2, "CO_OCCURS_WITH", source_url)
        edge = BiTemporalEdge(
            edge_id=edge_id,
            source_id=entity_id_1,
            target_id=entity_id_2,
            relation_type="CO_OCCURS_WITH",
            asserted_at=datetime.now(timezone.utc),
            source_url=source_url,
            confidence_score=confidence,
            status="confirmed"
        )
        self.add_edge(edge)
        return edge

    def get_entity_handles(
        self,
        entity_id: str,
        active_only: bool = True,
        as_of_date: Optional[datetime] = None
    ) -> List[SocialHandle]:
        """
        Retrieve all handles for an entity, supporting point-in-time temporal queries.
        """
        def _ensure_utc(dt):
            if dt and dt.tzinfo is None:
                return dt.replace(tzinfo=timezone.utc)
            return dt

        handles: List[SocialHandle] = []
        target_time = _ensure_utc(as_of_date or datetime.now(timezone.utc))

        for h in self.handles.values():
            if h.entity_id == entity_id:
                if active_only:
                    # Check validity window
                    if _ensure_utc(h.valid_from) and _ensure_utc(h.valid_from) > target_time:
                        continue
                    if _ensure_utc(h.valid_to) and _ensure_utc(h.valid_to) <= target_time:
                        continue
                handles.append(h)

        return handles

    def get_entity_subgraph(self, entity_id: str, max_depth: int = 2) -> Dict[str, Any]:
        """Extract ego-subgraph centered around an entity."""
        if entity_id not in self.nx_graph:
            return {"nodes": [], "edges": []}

        # NetworkX ego graph
        sub = nx.ego_graph(self.nx_graph, entity_id, radius=max_depth, undirected=True)

        nodes_data = []
        for n, d in sub.nodes(data=True):
            nodes_data.append({"id": n, **d})

        edges_data = []
        for u, v, k, d in sub.edges(keys=True, data=True):
            edges_data.append({"source": u, "target": v, "id": k, **d})

        return {"nodes": nodes_data, "edges": edges_data}

    def export_snapshot(self) -> GraphSnapshot:
        """Export full graph state to serializable Pydantic GraphSnapshot."""
        nodes: List[KnowledgeGraphNode] = []
        for n, d in self.nx_graph.nodes(data=True):
            nodes.append(
                KnowledgeGraphNode(
                    node_id=n,
                    node_type=d.get("node_type", "ENTITY"),
                    label=d.get("label", n),
                    attributes={k: v for k, v in d.items() if k not in {"node_type", "label"}},
                    source_url=d.get("source_url")
                )
            )

        return GraphSnapshot(
            nodes=nodes,
            edges=list(self.edges.values()),
            node_count=len(nodes),
            edge_count=len(self.edges)
        )
