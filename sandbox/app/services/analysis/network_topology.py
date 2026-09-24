"""
Trinetra // Network Topology & KOL Centrality Engine.
Powered by FalkorDB (Cypher) + NetworkX (graph algorithms).
Computes:
  - PageRank (global influence)
  - Betweenness Centrality (bridge/broker identification)
  - In-Degree (amplification power)
  - KOL Composite Score (weighted mathematical formula)
  - Community Detection (Louvain modularity)
  - Information Cascade Trails
"""
import math
import logging
from typing import Dict, List, Any, Optional
import networkx as nx

from app.db.falkordb_client import falkordb_client

logger = logging.getLogger("trinetra.network_topology")


class NetworkTopologyEngine:
    """Computes centrality metrics and community structure from the FalkorDB graph."""

    def compute_full_topology(self, topic_filter: Optional[str] = None) -> Dict[str, Any]:
        """
        Build a NetworkX graph from FalkorDB edges, compute PageRank,
        Betweenness, In-Degree, KOL scores, and Louvain communities.
        """
        # 1. Fetch edges and users from FalkorDB
        edges = falkordb_client.get_interaction_edges()
        users = falkordb_client.get_all_users_with_degrees()

        if not edges and not users:
            return self._empty_topology()

        # 2. Build NetworkX DiGraph
        G = nx.DiGraph()
        for u in users:
            G.add_node(
                u["handle"],
                follower_count=u["follower_count"],
                is_verified=u["is_verified"],
                node_type="user"
            )

        for e in edges:
            G.add_edge(e["source"], e["target"], relation=e["relation"])

        if len(G.nodes) == 0:
            return self._empty_topology()

        # 3. PageRank
        try:
            pagerank = nx.pagerank(G, alpha=0.85, max_iter=100)
        except Exception:
            pagerank = {n: 1.0 / max(len(G), 1) for n in G.nodes()}

        # 4. Betweenness Centrality (sampled for performance on larger networks)
        try:
            k = min(100, len(G))
            betweenness = nx.betweenness_centrality(G, k=k, normalized=True)
        except Exception:
            betweenness = {n: 0.0 for n in G.nodes()}

        # 5. In-Degree
        in_degree = dict(G.in_degree())
        out_degree = dict(G.out_degree())

        # 6. Community Detection (Louvain on undirected projection)
        communities = {}
        try:
            G_undirected = G.to_undirected()
            community_map = nx.community.louvain_communities(G_undirected, seed=42)
            for idx, community_set in enumerate(community_map):
                for node in community_set:
                    communities[node] = idx
        except Exception:
            for node in G.nodes():
                communities[node] = 0

        # 7. KOL Scoring & Ranking
        kol_rankings = []
        user_lookup = {u["handle"]: u for u in users}

        for node in G.nodes():
            pr = pagerank.get(node, 0.0)
            bc = betweenness.get(node, 0.0)
            ind = in_degree.get(node, 0)
            outd = out_degree.get(node, 0)
            user_data = user_lookup.get(node, {})
            followers = user_data.get("follower_count", 0)

            # KOL composite formula
            kol_score = (
                0.40 * (pr * 1000.0) +
                0.30 * (bc * 100.0) +
                0.20 * math.log10(max(followers, 1) + 1) +
                0.10 * ind
            )

            # Classification tier
            if kol_score >= 10.0 or followers >= 50000:
                tier = "MACRO_INFLUENCER"
            elif kol_score >= 4.0 or followers >= 5000:
                tier = "MICRO_INFLUENCER"
            elif bc >= 0.05:
                tier = "INFORMATION_BRIDGE"
            elif ind >= 3:
                tier = "AMPLIFIER"
            else:
                tier = "COMMUNITY_NODE"

            kol_rankings.append({
                "handle": node,
                "tier": tier,
                "pagerank": round(pr, 6),
                "betweenness": round(bc, 6),
                "in_degree": ind,
                "out_degree": outd,
                "follower_count": followers,
                "kol_score": round(kol_score, 4),
                "community_id": communities.get(node, 0),
                "is_verified": user_data.get("is_verified", False),
            })

        kol_rankings.sort(key=lambda x: x["kol_score"], reverse=True)

        # 8. Community summaries
        community_sizes = {}
        for node, comm_id in communities.items():
            community_sizes[comm_id] = community_sizes.get(comm_id, 0) + 1

        return {
            "total_nodes": len(G.nodes()),
            "total_edges": len(G.edges()),
            "num_communities": len(community_sizes),
            "kol_rankings": kol_rankings[:50],
            "community_sizes": community_sizes,
            "graph_stats": falkordb_client.get_graph_stats(),
        }

    def get_sentiment_cascade(self, topic_name: str) -> List[Dict[str, Any]]:
        """Trace how a topic spread chronologically with emotion vectors."""
        return falkordb_client.get_cascade_trail(topic_name)

    @staticmethod
    def _empty_topology() -> Dict[str, Any]:
        return {
            "total_nodes": 0,
            "total_edges": 0,
            "num_communities": 0,
            "kol_rankings": [],
            "community_sizes": {},
            "graph_stats": falkordb_client.get_graph_stats() if hasattr(falkordb_client, "get_graph_stats") else {},
        }


# Singleton
network_topology_engine = NetworkTopologyEngine()
