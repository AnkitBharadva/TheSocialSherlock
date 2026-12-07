"""
Cross-Target OSINT Network Graph Correlation Engine.
Constructs directed multi-edge relationship graphs across monitored targets, commenters,
likers, and shared indicators of compromise (IOCs) using NetworkX.
Exports interactive structures for Vis.js canvas visualization and link analysis.
"""

import os
import json
import sqlite3
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional, Set, Tuple
import networkx as nx

logger = logging.getLogger("social_scraper.graph")

PLATFORM_COLORS = {
    "instagram": "#e1306c",
    "x": "#38bdf8",
    "twitter": "#38bdf8",
    "facebook": "#1877f2",
    "telegram": "#229ed9",
    "reddit": "#ff4500",
}

ENTITY_COLORS = {
    "phone": "#34d399",          # Emerald
    "crypto_btc_legacy": "#f59e0b", # Amber
    "crypto_btc_bech32": "#f59e0b",
    "crypto_eth_evm": "#818cf8",    # Indigo
    "crypto_solana": "#fbbf24",     # Yellow
    "crypto_tron": "#ef4444",       # Red
    "crypto_monero": "#f97316",     # Orange
    "telegram_invite": "#38bdf8",   # Sky
    "whatsapp_invite": "#22c55e",   # Green
    "discord_invite": "#a855f7",    # Purple
    "email": "#ec4899",             # Pink
    "geo": "#eab308",               # Gold
    "onion_domain": "#a855f7",
}


class OSINTGraphEngine:
    def __init__(self, data_dir: str = "./data"):
        self.data_dir = Path(data_dir).resolve()
        self.db_path = self.data_dir / "vault_index.db"

    def build_graph(
        self,
        platform_filter: Optional[str] = None,
        target_filter: Optional[str] = None,
        max_nodes: int = 300,
        include_entities: bool = True
    ) -> Dict[str, Any]:
        """
        Builds a NetworkX graph from scraped targets, comments, and extracted entities.
        Returns a dictionary containing vis-network compatible nodes and edges plus network metrics.
        """
        G = nx.MultiDiGraph()
        target_keys: Set[str] = set()
        user_interaction_counts: Dict[Tuple[str, str], int] = {}  # (user_node, target_node) -> count

        # 1. Discover all targets in data/
        if self.data_dir.exists():
            for plat_dir in self.data_dir.iterdir():
                if not plat_dir.is_dir() or plat_dir.name.startswith((".", "_")):
                    continue
                plat_name = plat_dir.name.lower()
                if platform_filter and plat_name != platform_filter.lower():
                    continue

                for tgt_dir in plat_dir.iterdir():
                    if not tgt_dir.is_dir() or tgt_dir.name.startswith((".", "_")):
                        continue
                    tgt_name = tgt_dir.name
                    if target_filter and tgt_name.lower() != target_filter.lower():
                        continue

                    target_node_id = f"target:{plat_name}:{tgt_name}"
                    target_keys.add(target_node_id)

                    # Read profile info if available
                    prof_file = tgt_dir / "profile.json"
                    followers = 0
                    post_count = 0
                    if prof_file.exists():
                        try:
                            with open(prof_file, "r", encoding="utf-8") as pf:
                                pdata = json.load(pf)
                                if isinstance(pdata, dict):
                                    stats = pdata.get("stats") or pdata.get("bio_stats") or {}
                                    followers = stats.get("follower_count") or stats.get("followers") or 0
                                    post_count = stats.get("post_count") or stats.get("posts") or 0
                        except Exception:
                            pass

                    plat_color = PLATFORM_COLORS.get(plat_name, "#94a3b8")
                    G.add_node(
                        target_node_id,
                        label=f"@{tgt_name}",
                        group="target",
                        platform=plat_name,
                        target_name=tgt_name,
                        node_type="target",
                        size=28,
                        color=plat_color,
                        font={"color": "#ffffff", "size": 13, "bold": True},
                        title=f"Target: @{tgt_name} ({plat_name.upper()})\nFollowers: {followers:,}\nPosts: {post_count}",
                        borderWidth=3,
                        borderColor="#ffffff"
                    )

                    # 2. Ingest interactions from comments.json in isolated post dirs
                    for post_sub in tgt_dir.iterdir():
                        if post_sub.is_dir() and not post_sub.name.startswith((".", "network", "stories")):
                            comm_file = post_sub / "comments.json"
                            if comm_file.exists():
                                try:
                                    with open(comm_file, "r", encoding="utf-8") as cf:
                                        comms = json.load(cf)
                                    if isinstance(comms, list):
                                        for c in comms[:30]:
                                            u = (c.get("username") or c.get("author") or c.get("commenter") or c.get("user") or "").strip().lower()
                                            if u and u != tgt_name.lower() and u not in ("anonymous", "null", "none"):
                                                user_node = f"user:{u}"
                                                user_interaction_counts[(user_node, target_node_id)] = (
                                                    user_interaction_counts.get((user_node, target_node_id), 0) + 1
                                                )
                                                if not G.has_node(user_node):
                                                    G.add_node(
                                                        user_node,
                                                        label=f"@{u}",
                                                        group="user",
                                                        node_type="user",
                                                        size=14,
                                                        color="#64748b",
                                                        font={"color": "#cbd5e1", "size": 11},
                                                        title=f"User: @{u}\nInteracted with target archives"
                                                    )
                                except Exception:
                                    pass

        # 3. Add interaction edges with weights
        for (u_node, t_node), count in user_interaction_counts.items():
            if G.has_node(u_node) and G.has_node(t_node):
                G.add_edge(
                    u_node,
                    t_node,
                    relation="commented",
                    arrows="to",
                    value=min(count, 10),
                    title=f"Comments: {count}",
                    color={"color": "rgba(100, 116, 139, 0.4)", "highlight": "#38bdf8"}
                )

        # 4. Ingest Entities from SQLite FTS5 / vault_entities
        if include_entities and self.db_path.exists():
            try:
                conn = sqlite3.connect(str(self.db_path), timeout=5.0)
                conn.row_factory = sqlite3.Row
                cur = conn.cursor()

                query = """
                    SELECT entity_type, entity_value, normalized_value, platform, target, COUNT(*) as cnt
                    FROM vault_entities
                    GROUP BY entity_type, normalized_value, platform, target
                    ORDER BY cnt DESC
                    LIMIT 200
                """
                cur.execute(query)
                rows = cur.fetchall()

                for r in rows:
                    etype = r["entity_type"]
                    eval_raw = r["entity_value"]
                    eval_norm = r["normalized_value"]
                    plat = r["platform"]
                    tgt = r["target"]
                    cnt = r["cnt"]

                    target_node_id = f"target:{plat}:{tgt}"
                    if not G.has_node(target_node_id):
                        continue

                    entity_node_id = f"entity:{etype}:{eval_norm}"
                    ecolor = ENTITY_COLORS.get(etype, "#f59e0b")

                    # Display label formatting
                    display_lbl = eval_raw
                    if len(display_lbl) > 20:
                        display_lbl = display_lbl[:8] + "..." + display_lbl[-6:]

                    if not G.has_node(entity_node_id):
                        G.add_node(
                            entity_node_id,
                            label=display_lbl,
                            group=etype,
                            node_type="entity",
                            entity_type=etype,
                            size=16,
                            shape="box",
                            color=ecolor,
                            font={"color": "#000000", "size": 10, "face": "monospace"},
                            title=f"OSINT Entity: {etype}\nValue: {eval_raw}\nOccurrences: {cnt}",
                            borderWidth=2
                        )

                    G.add_edge(
                        target_node_id,
                        entity_node_id,
                        relation="shared_ioc",
                        arrows="to",
                        value=min(cnt, 8),
                        title=f"Entity link: {etype} ({cnt}x)",
                        color={"color": ecolor, "opacity": 0.6}
                    )
                conn.close()
            except Exception as e:
                logger.debug(f"Entity graph ingestion error: {e}")

        # 5. Graph Analysis & Metrics
        total_nodes = G.number_of_nodes()
        total_edges = G.number_of_edges()

        # Identify Cross-Target Bridges (nodes connected to >= 2 distinct targets)
        bridges: List[Dict[str, Any]] = []
        for n, d in G.nodes(data=True):
            if d.get("node_type") != "target":
                # Find all neighbor targets
                connected_targets = set()
                for neighbor in G.successors(n):
                    if G.nodes[neighbor].get("node_type") == "target":
                        connected_targets.add(neighbor)
                for neighbor in G.predecessors(n):
                    if G.nodes[neighbor].get("node_type") == "target":
                        connected_targets.add(neighbor)

                d["connected_targets"] = list(connected_targets)
                if len(connected_targets) >= 2:
                    d["borderWidth"] = 4
                    d["borderColor"] = "#f43f5e"  # Rose alert border for cross-target bridge
                    d["size"] = d.get("size", 14) + 6
                    d["is_bridge"] = True
                    bridges.append({
                        "node_id": n,
                        "label": d.get("label", n),
                        "type": d.get("node_type"),
                        "connected_targets": list(connected_targets)
                    })

        # Prune graph to top connected nodes if node count exceeds max_nodes
        if total_nodes > max_nodes:
            # Always keep targets and bridges
            must_keep = set(target_keys)
            for b in bridges:
                must_keep.add(b["node_id"])

            # Sort other nodes by degree
            degrees = dict(G.degree())
            sorted_nodes = sorted(
                [n for n in G.nodes() if n not in must_keep],
                key=lambda n: degrees.get(n, 0),
                reverse=True
            )
            keep_count = max_nodes - len(must_keep)
            nodes_to_keep = must_keep.union(set(sorted_nodes[:max(0, keep_count)]))
            G = G.subgraph(nodes_to_keep).copy()

        # Transform to Vis.js schema
        vis_nodes = []
        for n, d in G.nodes(data=True):
            node_dict = {
                "id": n,
                "label": d.get("label", n),
                "group": d.get("group", "default"),
                "node_type": d.get("node_type", "user"),
                "value": d.get("size", 14),
                "title": d.get("title", n),
                "is_bridge": d.get("is_bridge", False),
                "connected_targets": d.get("connected_targets", []),
                "degree": G.degree(n),
                "platform": d.get("platform", "")
            }
            if "color" in d:
                node_dict["color"] = d["color"]
            if "shape" in d:
                node_dict["shape"] = d["shape"]
            if "font" in d:
                node_dict["font"] = d["font"]
            if "borderWidth" in d:
                node_dict["borderWidth"] = d["borderWidth"]
            if "borderColor" in d:
                node_dict["borderColor"] = d["borderColor"]
            vis_nodes.append(node_dict)

        vis_edges = []
        edge_id = 1
        for u, v, k, d in G.edges(keys=True, data=True):
            vis_edges.append({
                "id": f"e_{edge_id}",
                "from": u,
                "to": v,
                "arrows": d.get("arrows", "to"),
                "value": d.get("value", 1),
                "title": d.get("title", ""),
                "color": d.get("color", "rgba(148, 163, 184, 0.35)")
            })
            edge_id += 1

        density = nx.density(G) if G.number_of_nodes() > 1 else 0.0
        self.last_graph = G

        return {
            "nodes": vis_nodes,
            "edges": vis_edges,
            "metrics": {
                "total_nodes": G.number_of_nodes(),
                "node_count": G.number_of_nodes(),
                "total_edges": G.number_of_edges(),
                "edge_count": G.number_of_edges(),
                "target_count": len(target_keys),
                "bridge_count": len(bridges),
                "density": round(density, 4)
            },
            "bridges": bridges
        }


# Global OSINT Graph Engine Singleton
_global_graph_engine: Optional[OSINTGraphEngine] = None

def get_graph_engine(data_dir: str = "./data") -> OSINTGraphEngine:
    global _global_graph_engine
    if _global_graph_engine is None:
        _global_graph_engine = OSINTGraphEngine(data_dir)
    return _global_graph_engine
