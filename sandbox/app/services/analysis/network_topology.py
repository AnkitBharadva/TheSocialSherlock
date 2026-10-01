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
        # 1. Fetch edges, users, and topic semantic relationships from FalkorDB
        users = falkordb_client.get_all_users_with_degrees()
        edges = falkordb_client.get_interaction_edges()

        topic_edges = []
        try:
            g = falkordb_client._get_graph()
            t_res = g.query("""
                MATCH (u:User)-[:POSTED]->(p:Post)-[:DISCUSSES]->(t:Topic)
                RETURN u.handle, t.name, count(p) as weight
            """)
            for r in t_res.result_set:
                topic_edges.append({"source": str(r[0]), "target": str(r[1]), "weight": r[2]})
        except Exception as e:
            logger.debug(f"[NetworkTopology] Error fetching topic relationships: {e}")

        if not edges and not users and not topic_edges:
            return self._empty_topology()

        # 2. Build NetworkX DiGraph
        G = nx.DiGraph()
        user_lookup = {u["handle"]: u for u in users}
        for u in users:
            G.add_node(
                u["handle"],
                follower_count=u.get("follower_count", 0),
                is_verified=u.get("is_verified", False),
                node_type="user"
            )

        for te in topic_edges:
            G.add_node(te["target"], node_type="topic", follower_count=0, is_verified=False)
            G.add_edge(te["source"], te["target"], relation="DISCUSSES", weight=te["weight"])

        for e in edges:
            G.add_edge(e["source"], e["target"], relation=e.get("relation", "INTERACTED_WITH"))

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

        # 5. In-Degree & Out-Degree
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
        for node in G.nodes():
            pr = pagerank.get(node, 0.0)
            bc = betweenness.get(node, 0.0)
            ind = in_degree.get(node, 0)
            outd = out_degree.get(node, 0)
            total_deg = ind + outd
            user_data = user_lookup.get(node, {})
            followers = user_data.get("follower_count", 0)
            is_topic = G.nodes[node].get("node_type") == "topic"

            # KOL composite formula
            kol_score = (
                0.35 * (pr * 1000.0) +
                0.30 * (bc * 100.0) +
                0.15 * math.log10(max(followers, 1) + 1) +
                0.20 * min(total_deg, 50)
            )

            # Classification tier
            if kol_score >= 8.0 or total_deg >= 25 or followers >= 50000:
                tier = "MACRO_INFLUENCER"
            elif kol_score >= 3.5 or total_deg >= 8 or followers >= 5000:
                tier = "MICRO_INFLUENCER"
            elif bc >= 0.04 or (ind >= 1 and outd >= 1):
                tier = "INFORMATION_BRIDGE"
            elif total_deg >= 2:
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
                "degree": total_deg,
                "follower_count": followers,
                "kol_score": round(kol_score, 4),
                "community_id": communities.get(node, 0),
                "is_verified": user_data.get("is_verified", False),
                "is_topic": is_topic,
            })

        kol_rankings.sort(key=lambda x: x["kol_score"], reverse=True)

        # 8. Community summaries
        community_sizes = {}
        for node, comm_id in communities.items():
            community_sizes[comm_id] = community_sizes.get(comm_id, 0) + 1

        # 9. Extract top nodes & edges formatted for Cytoscape canvas visualization
        top_kols = kol_rankings[:150]
        top_handles = set(k["handle"] for k in top_kols)
        subgraph = G.subgraph(top_handles)

        cy_nodes = []
        for k in top_kols:
            handle = k["handle"]
            is_t = k.get("is_topic", False)
            cy_nodes.append({
                "id": str(handle),
                "label": f"#{handle}" if is_t else (f"@{handle}" if not str(handle).startswith("@") else str(handle)),
                "category": "target" if is_t else k["tier"],
                "degree": k["degree"],
                "is_kol": k["tier"] in ("MACRO_INFLUENCER", "MICRO_INFLUENCER"),
                "kol_score": k["kol_score"],
                "pagerank": k["pagerank"],
                "betweenness": k["betweenness"],
                "tier": k["tier"],
                "community_id": k["community_id"],
                "metadata": {
                    "tier": k["tier"],
                    "followers": k.get("follower_count", 0),
                    "pagerank": k["pagerank"],
                    "betweenness": k["betweenness"],
                    "degree": k["degree"],
                    "in_degree": in_degree.get(handle, 0),
                    "out_degree": out_degree.get(handle, 0),
                    "is_topic": is_t,
                    "is_verified": k.get("is_verified", False),
                }
            })

        cy_edges = []
        for idx, (src, tgt, edata) in enumerate(subgraph.edges(data=True)):
            cy_edges.append({
                "id": f"e_topo_{idx}",
                "source": str(src),
                "target": str(tgt),
                "relation": edata.get("relation", "DISCUSSES"),
            })

        target_count = sum(1 for k in kol_rankings if k["tier"] in ("MACRO_INFLUENCER", "MICRO_INFLUENCER"))
        bridge_count = sum(1 for k in kol_rankings if k["tier"] == "INFORMATION_BRIDGE")

        return {
            "total_nodes": len(G.nodes()),
            "total_edges": len(G.edges()),
            "node_count": len(G.nodes()),
            "edge_count": len(G.edges()),
            "num_communities": len(community_sizes),
            "kol_rankings": kol_rankings[:50],
            "community_sizes": community_sizes,
            "graph_stats": falkordb_client.get_graph_stats(),
            "target_count": target_count,
            "bridge_count": bridge_count,
            "monitored_targets": target_count,
            "cross_target_bridges": bridge_count,
            "nodes": cy_nodes,
            "edges": cy_edges,
        }

    def get_sentiment_cascade(self, topic_name: str) -> List[Dict[str, Any]]:
        """Trace how a topic spread chronologically with emotion vectors."""
        return falkordb_client.get_cascade_trail(topic_name)

    @staticmethod
    def _empty_topology() -> Dict[str, Any]:
        return {
            "total_nodes": 0,
            "total_edges": 0,
            "node_count": 0,
            "edge_count": 0,
            "num_communities": 0,
            "kol_rankings": [],
            "community_sizes": {},
            "graph_stats": falkordb_client.get_graph_stats() if hasattr(falkordb_client, "get_graph_stats") else {},
            "target_count": 0,
            "bridge_count": 0,
            "monitored_targets": 0,
            "cross_target_bridges": 0,
            "nodes": [],
            "edges": [],
        }


# Singleton
network_topology_engine = NetworkTopologyEngine()
