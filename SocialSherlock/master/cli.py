"""
Command-Line Interface (CLI) for Trinetra Master Orchestrator.
Enforces the Human Command Gate interactively.
"""

from __future__ import annotations
import sys
import json
import asyncio
import argparse
from datetime import datetime
from typing import List, Dict, Any

from master.config import master_config_mgr
from master.orchestrator import MasterOrchestrator
from master.models import ScrapeParameters


def format_table(headers: List[str], rows: List[List[str]]) -> str:
    """Simple plain-text table formatter."""
    col_widths = [len(h) for h in headers]
    for row in rows:
        for idx, cell in enumerate(row):
            col_widths[idx] = max(col_widths[idx], len(str(cell)))

    sep = " ─".join("─" * w for w in col_widths)
    header_line = " │ ".join(h.ljust(col_widths[i]) for i, h in enumerate(headers))
    lines = [header_line, sep]
    for r in rows:
        lines.append(" │ ".join(str(cell).ljust(col_widths[i]) for i, cell in enumerate(r)))
    return "\n".join(lines)


async def run_discover(keyword: str, limit: int):
    orchestrator = MasterOrchestrator()
    print(f"\n[+] Contacting news_aggregator_agent for keyword: '{keyword}'...")
    try:
        manifest = await orchestrator.create_mission_from_topic(keyword=keyword, article_limit=limit)
    except Exception as e:
        print(f"[-] Discovery failed: {e}")
        print("    Ensure news_aggregator_agent is running on http://127.0.0.1:8000")
        sys.exit(1)

    print(f"\n[✓] Discovery complete! Mission ID: {manifest.mission_id}")
    print(f"[✓] Discovered {len(manifest.accounts)} candidate social accounts:\n")

    if not manifest.accounts:
        print("[-] No candidate social accounts discovered for this topic.")
        return

    headers = ["#", "ENTITY", "PLATFORM", "HANDLE", "CONF", "TIER", "EVIDENCE"]
    rows = []
    for idx, acc in enumerate(manifest.accounts, 1):
        rows.append([
            f"[{idx}]",
            acc.entity_name[:22],
            acc.platform.upper(),
            f"@{acc.handle}"[:20],
            f"{acc.confidence_score:.2f}",
            f"[{acc.confidence_tier}]",
            acc.discovery_evidence[:35]
        ])

    print(format_table(headers, rows))

    print("\n" + "=" * 70)
    print("                 HUMAN COMMAND GATE (MANDATORY PAUSE)                 ")
    print("=" * 70)
    print("Even with highest confidence, zero scraping occurs without your explicit authorization.")
    choice = input("\nSelect account numbers to scrape (e.g. '1, 3' or 'all' or 'q' to abort): ").strip()

    if not choice or choice.lower() == "q":
        print("[!] Scraping aborted by operator. Manifest saved for later inspection.")
        return

    selected_indices = []
    if choice.lower() == "all":
        selected_indices = list(range(1, len(manifest.accounts) + 1))
    else:
        for part in choice.split(","):
            part = part.strip()
            if part.isdigit():
                val = int(part)
                if 1 <= val <= len(manifest.accounts):
                    selected_indices.append(val)

    if not selected_indices:
        print("[-] No valid accounts selected.")
        return

    selected_ids = [manifest.accounts[i - 1].id for i in selected_indices]
    print(f"\n[+] Authorizing {len(selected_ids)} accounts for mission {manifest.mission_id}...")
    
    # Prompt for optional custom parameter overrides
    depth_input = input("Enter post depth per account [Press Enter for default 15]: ").strip()
    max_posts = int(depth_input) if depth_input.isdigit() else master_config_mgr.current.default_max_posts

    comments_input = input("Enter comment depth per account [Press Enter for default 10]: ").strip()
    max_comments = int(comments_input) if comments_input.isdigit() else master_config_mgr.current.default_max_comments

    overrides = {
        acc_id: {"max_posts": max_posts, "max_comments": max_comments}
        for acc_id in selected_ids
    }

    manifest = orchestrator.authorize_accounts(
        mission_id=manifest.mission_id,
        authorized_account_ids=selected_ids,
        parameter_overrides=overrides
    )

    print(f"[✓] Successfully authorized {manifest.total_accounts_authorized} accounts.")
    start_now = input("\nDispatch scrape missions to Osam fleet now? [Y/n]: ").strip().lower()
    if start_now not in ("", "y", "yes"):
        print("[!] Execution deferred. You can trigger it anytime via CLI or Dashboard.")
        return

    print("\n[+] Dispatching to Osam ScrapeFleet Commander...")
    async for event in orchestrator.execute_fleet_mission(manifest.mission_id):
        evt_type = event.get("event")
        if evt_type == "TARGET_DISPATCHED":
            print(f"  -> Dispatched {event['platform']}/@{event['handle']} (Job: {event['job_id']})")
        elif evt_type == "TARGET_COMPLETED":
            stats = event.get("stats", {})
            print(f"  [✓] Completed {event['platform']}/@{event['handle']}: {stats.get('posts_scraped', 0)} posts, {stats.get('comments_scraped', 0)} comments")
        elif evt_type == "TARGET_FAILED":
            print(f"  [-] Failed {event['platform']}/@{event['handle']}: {event.get('error')}")
        elif evt_type == "MISSION_COMPLETED":
            print(f"\n[✓] MISSION COMPLETE! Total Scraped: {event.get('total_scraped')}, Captured: {event.get('total_posts')} posts, {event.get('total_comments')} comments")


async def run_list_missions():
    orchestrator = MasterOrchestrator()
    missions = orchestrator.list_missions()
    print(f"\n=== Trinetra Staged Missions ({len(missions)} found) ===")
    if not missions:
        print("No missions found. Run 'discover' to stage a new mission.")
        return

    headers = ["MISSION ID", "KEYWORD", "STATUS", "CREATED AT", "ACCOUNTS", "AUTHORIZED"]
    rows = []
    for m in missions:
        rows.append([
            m["mission_id"],
            m["keyword"][:25],
            m["status"],
            m.get("created_at", "")[:19],
            str(m["total_accounts"]),
            str(m["authorized_count"])
        ])
    print(format_table(headers, rows))


def main():
    parser = argparse.ArgumentParser(description="Trinetra Master Orchestrator CLI")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Discover command
    disc_parser = subparsers.add_parser("discover", help="Discover accounts from news topic and stage in review gate")
    disc_parser.add_argument("--keyword", "-k", required=True, help="Topic query string")
    disc_parser.add_argument("--limit", "-l", type=int, default=15, help="Article count limit")

    # Missions command
    subparsers.add_parser("missions", help="List all staged and completed missions")

    # Config command
    cfg_parser = subparsers.add_parser("config", help="View or update master configuration")
    cfg_parser.add_argument("--show", action="store_true", help="Print active configuration")
    cfg_parser.add_argument("--set", action="append", help="Set key=value pair (e.g. default_max_posts=20)")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    if args.command == "discover":
        asyncio.run(run_discover(args.keyword, args.limit))
    elif args.command == "missions":
        asyncio.run(run_list_missions())
    elif args.command == "config":
        if args.set:
            updates = {}
            for item in args.set:
                if "=" in item:
                    k, v = item.split("=", 1)
                    k = k.strip()
                    v = v.strip()
                    # Type conversion
                    if v.isdigit():
                        updates[k] = int(v)
                    elif v.lower() in ("true", "false"):
                        updates[k] = v.lower() == "true"
                    else:
                        updates[k] = v
            new_cfg = master_config_mgr.save(updates)
            print("[✓] Updated configuration:")
            print(json.dumps(new_cfg.model_dump(), indent=2))
        else:
            print("[*] Active Trinetra Master Configuration:")
            print(json.dumps(master_config_mgr.current.model_dump(), indent=2))


if __name__ == "__main__":
    main()
