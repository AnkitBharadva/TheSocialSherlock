"""
Trinetra // Knowledge Graph Extraction & Network Builder.
Constructs an interactive entity-relationship graph connecting:
- Investigated Topics & Concepts
- News Publishers & Articles
- Social Authors & Posts
- Named Entities (Orgs, People, Locations, Technologies)
Formatted for Cytoscape.js and React Flow 2D/3D visualizations.
"""
import hashlib
import re
from typing import Dict, List, Any, Set, Tuple


class KnowledgeGraphBuilder:
    """Extracts entities and constructs directed graphs for OSINT visualization."""

    def build_graph(
        self,
        investigation_query: str,
        news_articles: List[Dict[str, Any]],
        social_posts: List[Dict[str, Any]],
        key_entities: List[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """
        Assemble the complete knowledge graph payload:
        {
            "nodes": [{id, label, category, degree, color, size}],
            "edges": [{id, source, target, relation, weight}]
        }
        """
        nodes_dict: Dict[str, Dict[str, Any]] = {}
        edges_list: List[Dict[str, Any]] = []
        edge_keys: Set[Tuple[str, str, str]] = set()

        # Root Node: Central Investigation Query
        root_id = f"query:{hashlib.md5(investigation_query.encode()).hexdigest()[:8]}"
        nodes_dict[root_id] = {
            "id": root_id,
            "label": investigation_query[:40],
            "category": "investigation",
            "color": "#ef4444",  # Crimson alert
            "size": 32,
            "degree": 0,
            "metadata": {"query": investigation_query},
        }

        # 1. Add Key Entities from Dispatcher Matrix
        if key_entities:
            for ent in key_entities:
                ename = ent.get("name", "").strip()
                if not ename or len(ename) < 2:
                    continue
                eid = f"entity:{ename.lower()}"
                if eid not in nodes_dict:
                    nodes_dict[eid] = {
                        "id": eid,
                        "label": ename,
                        "category": ent.get("type", "entity"),
                        "color": "#38bdf8",  # Sky blue
                        "size": 24,
                        "degree": 0,
                        "metadata": {"type": ent.get("type")},
                    }
                # Connect root to key entities
                self._add_edge(edges_list, edge_keys, root_id, eid, "TARGETS", 1.5)

        # 2. Add News Articles & Publishers
        for art in news_articles[:15]:
            aid = f"news:{hashlib.md5(art['url'].encode()).hexdigest()[:8]}"
            atitle = art.get("title", "Article")[:45] + "..."
            nodes_dict[aid] = {
                "id": aid,
                "label": atitle,
                "category": "article",
                "color": "#10b981",  # Emerald
                "size": 18,
                "degree": 0,
                "metadata": {
                    "url": art.get("url"),
                    "domain": art.get("publisher_domain"),
                    "published_at": art.get("published_at").isoformat() if hasattr(art.get("published_at"), "isoformat") else str(art.get("published_at")),
                },
            }
            self._add_edge(edges_list, edge_keys, root_id, aid, "COVERS", 1.0)

            # Publisher node
            pub = art.get("publisher_domain")
            if pub:
                pid = f"publisher:{pub.lower()}"
                if pid not in nodes_dict:
                    nodes_dict[pid] = {
                        "id": pid,
                        "label": pub,
                        "category": "organization",
                        "color": "#a855f7",  # Purple
                        "size": 22,
                        "degree": 0,
                        "metadata": {"publisher": pub},
                    }
                self._add_edge(edges_list, edge_keys, aid, pid, "PUBLISHED_BY", 1.0)

        # 3. Add Social Posts & Authors
        for post in social_posts[:15]:
            pid = f"post:{post.get('post_id', 'unknown')}"
            author = post.get("author_handle", "author")
            p_snippet = (post.get("content_text") or "")[:40] + "..."

            nodes_dict[pid] = {
                "id": pid,
                "label": p_snippet,
                "category": "social_post",
                "color": "#f59e0b",  # Amber
                "size": 16,
                "degree": 0,
                "metadata": {
                    "platform": post.get("platform"),
                    "url": post.get("post_url"),
                    "metrics": post.get("current_metrics"),
                },
            }
            self._add_edge(edges_list, edge_keys, root_id, pid, "DISCUSSED_IN", 1.0)

            # Author node
            if author and author != "u/unknown":
                auth_id = f"author:{author.lower()}"
                if auth_id not in nodes_dict:
                    nodes_dict[auth_id] = {
                        "id": auth_id,
                        "label": author,
                        "category": "person",
                        "color": "#ec4899",  # Pink
                        "size": 20,
                        "degree": 0,
                        "metadata": {"handle": author},
                    }
                self._add_edge(edges_list, edge_keys, pid, auth_id, "POSTED_BY", 1.0)

        # Calculate degrees for each node
        for edge in edges_list:
            s = edge["source"]
            t = edge["target"]
            if s in nodes_dict:
                nodes_dict[s]["degree"] += 1
            if t in nodes_dict:
                nodes_dict[t]["degree"] += 1

        return {
            "nodes": list(nodes_dict.values()),
            "edges": edges_list,
        }

    def _add_edge(
        self,
        edges_list: List[Dict[str, Any]],
        edge_keys: Set[Tuple[str, str, str]],
        source: str,
        target: str,
        relation: str,
        weight: float = 1.0,
    ):
        """Add a directed edge if it doesn't already exist."""
        key = (source, target, relation)
        if key not in edge_keys:
            edge_keys.add(key)
            edges_list.append({
                "id": f"edge_{len(edges_list) + 1}",
                "source": source,
                "target": target,
                "relation": relation,
                "weight": weight,
            })


graph_builder = KnowledgeGraphBuilder()
