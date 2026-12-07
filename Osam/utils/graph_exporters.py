"""
Forensic Graph Exporters for SocialSherlock / OSAM.
Generates industry-standard OSINT forensic formats:
- Maltego Entity-Link CSV (Source Entity Type, Source Value, Target Entity Type, Target Value, Relationship, Weight)
- Gephi Nodes CSV (Id, Label, Type, Group, Degree, IsBridge, Platform)
- Gephi Edges CSV (Source, Target, Type, Weight, Label)
- GEXF 1.2 XML (Directly openable in Gephi network analysis tool)
"""

import io
import csv
import logging
from typing import Optional, Dict, Any, List
import networkx as nx

from utils.graph import get_graph_engine

logger = logging.getLogger("osam.exporters")


def export_maltego_csv(data_dir: str = "./data", platform_filter: Optional[str] = None) -> str:
    """
    Exports cross-target graph in Maltego standard tabular CSV format:
    Source Type, Source Value, Target Type, Target Value, Relationship, Weight
    """
    engine = get_graph_engine(data_dir)
    graph_data = engine.build_graph(platform_filter=platform_filter, max_nodes=1000, include_entities=True)
    nodes = {n["id"]: n for n in graph_data.get("nodes", [])}
    edges = graph_data.get("edges", [])

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Source Type",
        "Source Value",
        "Target Type",
        "Target Value",
        "Relationship",
        "Weight",
        "Is Bridge"
    ])

    for edge in edges:
        source_id = edge.get("from")
        target_id = edge.get("to")
        source_node = nodes.get(source_id, {})
        target_node = nodes.get(target_id, {})

        source_type = source_node.get("node_type", "Unknown")
        target_type = target_node.get("node_type", "Unknown")
        source_val = source_node.get("label", source_id)
        target_val = target_node.get("label", target_id)

        is_bridge = source_node.get("is_bridge", False) or target_node.get("is_bridge", False)
        rel_label = edge.get("title", "") or "INTERACTED_WITH"
        if "Entity link" in rel_label:
            rel = "SHARED_IOC"
        elif "commented" in rel_label.lower():
            rel = "COMMENTED"
        elif "liked" in rel_label.lower():
            rel = "LIKED"
        else:
            rel = "CONNECTED_TO"

        writer.writerow([
            source_type.title(),
            source_val,
            target_type.title(),
            target_val,
            rel,
            edge.get("value", 1),
            "TRUE" if is_bridge else "FALSE"
        ])

    return output.getvalue()


def export_gephi_nodes_csv(data_dir: str = "./data", platform_filter: Optional[str] = None) -> str:
    """Exports Gephi-compatible Nodes CSV table."""
    engine = get_graph_engine(data_dir)
    graph_data = engine.build_graph(platform_filter=platform_filter, max_nodes=1000, include_entities=True)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Id", "Label", "Type", "Group", "Degree", "IsBridge", "Platform"])

    for node in graph_data.get("nodes", []):
        writer.writerow([
            node.get("id"),
            node.get("label", node.get("id")),
            node.get("node_type", "user"),
            node.get("group", "default"),
            node.get("degree", 0),
            "1" if node.get("is_bridge") else "0",
            node.get("platform", "")
        ])

    return output.getvalue()


def export_gephi_edges_csv(data_dir: str = "./data", platform_filter: Optional[str] = None) -> str:
    """Exports Gephi-compatible Edges CSV table."""
    engine = get_graph_engine(data_dir)
    graph_data = engine.build_graph(platform_filter=platform_filter, max_nodes=1000, include_entities=True)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Source", "Target", "Type", "Weight", "Label"])

    for edge in graph_data.get("edges", []):
        writer.writerow([
            edge.get("from"),
            edge.get("to"),
            "Directed",
            edge.get("value", 1),
            edge.get("title", "")
        ])

    return output.getvalue()


def export_gexf_xml(data_dir: str = "./data", platform_filter: Optional[str] = None) -> str:
    """
    Exports complete graph as standard GEXF 1.2 XML format directly importable
    into Gephi or other desktop link-analysis software.
    """
    engine = get_graph_engine(data_dir)
    # Build NetworkX internal graph
    engine.build_graph(platform_filter=platform_filter, max_nodes=1000, include_entities=True)
    G = getattr(engine, "last_graph", None)
    if G is None:
        G = nx.MultiDiGraph()

    # Clean attributes for strict GEXF compliance (must be simple types: int, float, str, bool)
    clean_G = nx.MultiDiGraph()
    for n, d in G.nodes(data=True):
        clean_attrs = {}
        for k, v in d.items():
            if isinstance(v, (int, float, str, bool)):
                clean_attrs[k] = v
            elif isinstance(v, list):
                clean_attrs[k] = ",".join(str(x) for x in v)
        clean_G.add_node(str(n), **clean_attrs)

    for u, v, k, d in G.edges(keys=True, data=True):
        clean_attrs = {}
        for ek, ev in d.items():
            if isinstance(ev, (int, float, str, bool)):
                clean_attrs[ek] = ev
        clean_G.add_edge(str(u), str(v), key=k, **clean_attrs)

    xml_lines = list(nx.generate_gexf(clean_G, encoding="utf-8", version="1.2draft"))
    return "\n".join(xml_lines)
