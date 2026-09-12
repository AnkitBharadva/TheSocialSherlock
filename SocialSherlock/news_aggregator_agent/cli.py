"""
Command-Line Interface (CLI) for News Aggregator Agent.
"""

from __future__ import annotations
import asyncio
import argparse
import sys
import json
from datetime import datetime

from news_aggregator_agent.pipeline import NewsAggregatorAgent
from news_aggregator_agent.models.hitl import ReviewStatus


def main():
    parser = argparse.ArgumentParser(
        description="Trinetra News Aggregator & Knowledge Graph Engine CLI"
    )
    subparsers = parser.add_subparsers(dest="command", help="Available subcommands")

    # 1. Discover command
    ingest_parser = subparsers.add_parser("discover", help="Run news discovery on a topic or direct RSS feed")
    ingest_parser.add_argument("--topic", "-t", required=False, help="Topic query string (e.g. 'US Senate AI Bill')")
    ingest_parser.add_argument("--feed", "-f", required=False, help="Direct RSS feed URL (e.g. 'https://www.indiatoday.in/rss/home')")
    ingest_parser.add_argument("--limit", "-l", type=int, default=10, help="Max articles to fetch")

    # 2. Clusters command
    cluster_parser = subparsers.add_parser("clusters", help="List story clusters")
    cluster_parser.add_argument("--min-weight", "-w", type=int, default=1, help="Min citation weight")

    # 3. Entities command
    ent_parser = subparsers.add_parser("entities", help="List confirmed entities")

    # 4. HITL Review command
    hitl_parser = subparsers.add_parser("hitl", help="Manage HITL review queue")
    hitl_parser.add_argument("--action", choices=["list", "approve", "reject"], default="list")
    hitl_parser.add_argument("--item-id", help="Review item ID (for approve/reject)")
    hitl_parser.add_argument("--reason", help="Justification/notes")

    # 5. Graph command
    graph_parser = subparsers.add_parser("graph", help="Export or inspect Knowledge Graph")
    graph_parser.add_argument("--format", choices=["cytoscape", "d3", "summary"], default="summary")
    graph_parser.add_argument("--output", "-o", help="Output file path")

    # 6. Deep Dive command
    deep_parser = subparsers.add_parser("deepdive", help="Execute autonomous deep dive on cluster or entity")
    deep_parser.add_argument("--cluster-id", "-c", help="Story cluster ID to deep dive")
    deep_parser.add_argument("--entity-id", "-e", help="Entity ID to profile OSINT footprint")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    agent = NewsAggregatorAgent()

    if args.command == "discover":
        if args.feed:
            print(f"\n[+] Starting direct feed discovery for: '{args.feed}' (Limit: {args.limit})")
            res = asyncio.run(agent.run_feed_discovery(args.feed, limit=args.limit))
        elif args.topic:
            print(f"\n[+] Starting topic discovery for: '{args.topic}' (Limit: {args.limit})")
            res = asyncio.run(agent.run_topic_discovery(args.topic, limit=args.limit))
        else:
            print("Error: Please provide either --topic or --feed.")
            sys.exit(1)

        print("\n=== Discovery Summary ===")
        print(json.dumps(res["metrics"], indent=2))
        print(f"\nCreated {len(res['clusters'])} Story Clusters:")
        for c in res["clusters"]:
            print(f"  • [{c['citation_weight']}x citation] {c['title']} ({c['domains']})")
        print(f"\nAuto-committed {len(res['entities'])} Canonical Entities:")
        for e in res["entities"]:
            print(f"  • [{e['type']}] {e['name']} (ID: {e['entity_id']})")

    elif args.command == "clusters":
        raw_clusters = agent.storage.get_all_clusters()
        clusters = [c for c in raw_clusters if c.get("citation_weight", 1) >= args.min_weight]
        print(f"\n=== Active Story Clusters ({len(clusters)} found) ===")
        for c in clusters:
            domains = ', '.join(c.get('source_domains', []))
            print(f"• ID: {c['cluster_id']} | Citations: {c['citation_weight']} | Domains: {domains}")
            print(f"  Title: {c['canonical_title']}")
            print(f"  URL: {c['canonical_url']}\n")

    elif args.command == "entities":
        entities = agent.storage.get_all_entities()
        print(f"\n=== Canonical Knowledge Graph Entities ({len(entities)} found) ===")
        for e in entities:
            print(f"• [{e.entity_type.value}] {e.canonical_name} (Status: {e.status}, Score: {e.confidence_score:.2f})")
            print(f"  URI: {e.entity_id}")
            if e.aliases:
                print(f"  Aliases: {', '.join(e.aliases[:4])}")
            print()

    elif args.command == "hitl":
        if args.action == "list":
            items = agent.review_queue.get_pending_items()
            print(f"\n=== HITL Review Queue ({len(items)} pending) ===")
            for item in items:
                print(f"• ID: {item.item_id} | Type: {item.item_type.value} | Score: {item.confidence_score:.2f}")
                print(f"  Entity: {item.entity_name} -> Target: {item.target_name}")
                print(f"  Source Excerpt: {item.source_excerpt[:150]}")
                if item.flagged_conflicts:
                    for conf in item.flagged_conflicts:
                        print(f"  [CONFLICT WARNING] {conf.field_name}: {conf.explanation}")
                print()
        elif args.action == "approve":
            if not args.item_id:
                print("Error: --item-id is required for approve action.")
                sys.exit(1)
            item = agent.review_queue.approve_item(args.item_id, notes=args.reason)
            if item:
                print(f"[✓] Approved item {args.item_id}")
            else:
                print(f"[-] Item {args.item_id} not found.")
        elif args.action == "reject":
            if not args.item_id:
                print("Error: --item-id is required for reject action.")
                sys.exit(1)
            item = agent.review_queue.reject_item(args.item_id, reason=args.reason)
            if item:
                print(f"[✓] Rejected item {args.item_id} (Negative constraint recorded).")
            else:
                print(f"[-] Item {args.item_id} not found.")

    elif args.command == "graph":
        from news_aggregator_agent.graph.exporter import GraphExporter
        if args.format == "summary":
            g = agent.knowledge_graph.nx_graph
            print(f"\n=== Bi-Temporal Knowledge Graph Summary ===")
            print(f"Nodes: {g.number_of_nodes()}")
            print(f"Edges: {g.number_of_edges()}")
            print(f"Entities: {len(agent.knowledge_graph.entities)}")
            print(f"Social Handles: {len(agent.knowledge_graph.handles)}")
            print(f"Story Clusters: {len(agent.knowledge_graph.clusters)}")
        elif args.format == "cytoscape":
            cy_data = GraphExporter.to_cytoscape_json(agent.knowledge_graph)
            if args.output:
                with open(args.output, "w") as f:
                    json.dump(cy_data, f, indent=2)
                print(f"[✓] Exported Cytoscape JSON to {args.output}")
            else:
                print(json.dumps(cy_data, indent=2))
        elif args.format == "d3":
            d3_data = GraphExporter.to_d3_json(agent.knowledge_graph)
            if args.output:
                with open(args.output, "w") as f:
                    json.dump(d3_data, f, indent=2)
                print(f"[✓] Exported D3 JSON to {args.output}")
            else:
                print(json.dumps(d3_data, indent=2))

    elif args.command == "deepdive":
        if args.cluster_id:
            print(f"\n[+] Executing autonomous deep-dive for cluster: '{args.cluster_id}'...")
            res = asyncio.run(agent.run_cluster_deep_dive(args.cluster_id))
            print("\n=== Deep-Dive Execution Summary ===")
            print(f"Status: {res['status']} ({res['execution_time_seconds']}s)")
            print(f"Depth Score: {res['depth_score']}")
            print(f"Investigative Pivots ({len(res['expansion_queries'])}):")
            for q in res["expansion_queries"]:
                print(f"  • {q}")
            print(f"\nProfiled Personalities ({len(res['profiled_persons'])}):")
            for p in res["profiled_persons"]:
                print(f"  👤 {p['name']} | Role: {p['role']} | Org: {p['organization']} | Handles: {p['handles_count']}")
            print(f"\nProfiled Organizations ({len(res['profiled_organizations'])}):")
            for o in res["profiled_organizations"]:
                print(f"  🏢 {o['name']} ({o['type']}) | Handles: {o['handles_count']}")
        elif args.entity_id:
            print(f"\n[+] Running multi-platform OSINT footprint profiling for entity: '{args.entity_id}'...")
            dossier = asyncio.run(agent.run_entity_profiling(args.entity_id))
            print("\n=== Entity Intelligence Dossier ===")
            ent = dossier.get("entity", {})
            print(f"Name: {ent.get('canonical_name')} ({ent.get('entity_type')})")
            print(f"Roles: {', '.join(dossier.get('roles', []))}")
            print(f"Parent Orgs: {', '.join(dossier.get('parent_organizations', []))}")
            print(f"Regions: {', '.join(dossier.get('jurisdiction_regions', []))}")
            print(f"\nSocial Handles ({len(dossier.get('handles', []))}):")
            for h in dossier.get("handles", []):
                print(f"  • [{h.get('platform').upper()}] @{h.get('handle_name')} ({h.get('scope')}) - Score: {int(h.get('confidence_score', 0)*100)}% | {h.get('profile_url')}")
            print(f"\nContact Points ({len(dossier.get('contact_points', []))}):")
            for cp in dossier.get("contact_points", []):
                print(f"  ✉ {cp.get('email')} ({cp.get('scope')}) - {cp.get('role', '')}")
        else:
            print("Error: Please provide either --cluster-id or --entity-id.")
            sys.exit(1)


if __name__ == "__main__":
    main()
