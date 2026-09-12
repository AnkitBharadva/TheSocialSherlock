"""
Knowledge Graph Exporter Engine.
Exports bi-temporal knowledge graph data to Cytoscape.js, D3 force-directed JSON,
GraphViz DOT, and Neo4j Cypher queries.
"""

from __future__ import annotations
import json
from typing import Dict, List, Any

from news_aggregator_agent.graph.bitemporal_graph import BiTemporalKnowledgeGraph


class GraphExporter:
    """
    Exports graph representations for dashboard rendering (React Flow / Cytoscape) and graph DB ingestion.
    """

    @staticmethod
    def to_cytoscape_json(graph: BiTemporalKnowledgeGraph) -> Dict[str, List[Dict[str, Any]]]:
        """
        Export graph in Cytoscape.js / React Flow elements format.
        """
        elements = {"nodes": [], "edges": []}

        # Nodes
        for n_id, n_data in graph.nx_graph.nodes(data=True):
            node_type = n_data.get("node_type", "ENTITY")
            label = n_data.get("label", n_id)
            elements["nodes"].append({
                "data": {
                    "id": n_id,
                    "label": label,
                    "type": node_type,
                    **{k: str(v) for k, v in n_data.items() if k not in {"label", "node_type"}}
                }
            })

        # Edges
        for u, v, k, e_data in graph.nx_graph.edges(keys=True, data=True):
            elements["edges"].append({
                "data": {
                    "id": k,
                    "source": u,
                    "target": v,
                    "label": e_data.get("relation_type", "RELATED_TO"),
                    "confidence": e_data.get("confidence_score", 1.0),
                    "valid_from": str(e_data.get("valid_from")) if e_data.get("valid_from") else None,
                    "valid_to": str(e_data.get("valid_to")) if e_data.get("valid_to") else None,
                    "asserted_at": str(e_data.get("asserted_at")) if e_data.get("asserted_at") else None,
                    "source_url": e_data.get("source_url", "")
                }
            })

        return elements

    @staticmethod
    def to_d3_json(graph: BiTemporalKnowledgeGraph) -> Dict[str, Any]:
        """Export graph in D3 force-directed JSON format."""
        nodes = []
        for n_id, n_data in graph.nx_graph.nodes(data=True):
            nodes.append({
                "id": n_id,
                "name": n_data.get("label", n_id),
                "group": n_data.get("node_type", "ENTITY"),
                **{k: str(v) for k, v in n_data.items() if k not in {"label", "node_type"}}
            })

        links = []
        for u, v, k, e_data in graph.nx_graph.edges(keys=True, data=True):
            links.append({
                "source": u,
                "target": v,
                "value": e_data.get("confidence_score", 1.0),
                "type": e_data.get("relation_type", "RELATED_TO")
            })

        return {"nodes": nodes, "links": links}

    @staticmethod
    def _escape_cypher(val: Any) -> str:
        """Sanitize strings for Cypher query literals."""
        if val is None:
            return ""
        s = str(val)
        return s.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n").replace("\r", "\\r")

    @staticmethod
    def to_cypher_statements(graph: BiTemporalKnowledgeGraph) -> List[str]:
        """Generate safe Neo4j Cypher ingestion statements."""
        import re
        statements = []

        # Create Entities
        for ent in graph.entities.values():
            safe_id = GraphExporter._escape_cypher(ent.entity_id)
            safe_name = GraphExporter._escape_cypher(ent.canonical_name)
            safe_slug = GraphExporter._escape_cypher(ent.canonical_slug)
            safe_type = GraphExporter._escape_cypher(ent.entity_type.value)
            safe_status = GraphExporter._escape_cypher(ent.status)
            qid_part = f", qid: '{GraphExporter._escape_cypher(ent.qid)}'" if ent.qid else ""
            stmt = (
                f"MERGE (e:Entity {{id: '{safe_id}'}}) "
                f"ON CREATE SET e.name = '{safe_name}', e.slug = '{safe_slug}', e.type = '{safe_type}'{qid_part}, e.status = '{safe_status}';"
            )
            statements.append(stmt)

        # Create Handles
        for hdl in graph.handles.values():
            safe_id = GraphExporter._escape_cypher(hdl.handle_id)
            safe_name = GraphExporter._escape_cypher(hdl.handle_name)
            safe_platform = GraphExporter._escape_cypher(hdl.platform.value)
            safe_url = GraphExporter._escape_cypher(hdl.profile_url)
            stmt = (
                f"MERGE (h:SocialHandle {{id: '{safe_id}'}}) "
                f"ON CREATE SET h.name = '{safe_name}', h.platform = '{safe_platform}', h.profile_url = '{safe_url}';"
            )
            statements.append(stmt)

        # Create Bi-Temporal Edges
        for edge in graph.edges.values():
            safe_edge_id = GraphExporter._escape_cypher(edge.edge_id)
            safe_src = GraphExporter._escape_cypher(edge.source_id)
            safe_tgt = GraphExporter._escape_cypher(edge.target_id)
            safe_rel = re.sub(r"[^A-Za-z0-9_]", "", edge.relation_type) or "RELATED_TO"
            safe_url = GraphExporter._escape_cypher(edge.source_url)
            valid_from = f"'{edge.valid_from.isoformat()}'" if edge.valid_from else "null"
            valid_to = f"'{edge.valid_to.isoformat()}'" if edge.valid_to else "null"
            asserted_at = f"'{edge.asserted_at.isoformat()}'"

            stmt = (
                f"MATCH (s {{id: '{safe_src}'}}), (t {{id: '{safe_tgt}'}}) "
                f"MERGE (s)-[r:{safe_rel} {{id: '{safe_edge_id}'}}]->(t) "
                f"ON CREATE SET r.valid_from = {valid_from}, r.valid_to = {valid_to}, r.asserted_at = {asserted_at}, r.source_url = '{safe_url}', r.confidence = {edge.confidence_score};"
            )
            statements.append(stmt)

        return statements
