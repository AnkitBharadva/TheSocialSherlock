"""
Vault Backfill Reindexer.
Scans all historical scraped data directories and populates the SQLite FTS5 search index
and OSINT entity graph.
"""

import os
import sys
import json
from pathlib import Path

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from utils.search_index import get_vault_index

def run_reindex(data_dir: str = "./data"):
    data_path = Path(data_dir).resolve()
    if not data_path.exists():
        print(f"Data directory {data_path} does not exist.")
        return

    index = get_vault_index(str(data_path))
    platforms = ["instagram", "x", "twitter", "facebook", "telegram", "reddit"]
    indexed_count = 0

    print(f"Starting Vault FTS5 reindex across {data_path}...")

    for plat_dir in data_path.iterdir():
        if not plat_dir.is_dir() or plat_dir.name.startswith("."):
            continue
        platform = plat_dir.name.lower()
        if platform not in platforms:
            continue

        for target_dir in plat_dir.iterdir():
            if not target_dir.is_dir() or target_dir.name.startswith("."):
                continue
            target_name = target_dir.name

            # Check for isolated post directories
            for item in target_dir.iterdir():
                if item.is_dir() and not item.name.startswith((".", "network", "stories", "highlights")):
                    details_file = item / "post_details.json"
                    if details_file.exists():
                        try:
                            with open(details_file, "r", encoding="utf-8") as f:
                                post_data = json.load(f)
                            
                            # Load comments if available
                            comments_file = item / "comments.json"
                            if comments_file.exists():
                                try:
                                    with open(comments_file, "r", encoding="utf-8") as cf:
                                        post_data["comments"] = json.load(cf)
                                except Exception:
                                    pass

                            index.index_post(platform, target_name, post_data)
                            indexed_count += 1
                            if indexed_count % 25 == 0:
                                print(f"  Indexed {indexed_count} posts...")
                        except Exception as e:
                            print(f"  Error indexing {details_file}: {e}")

            # Also check for monolithic posts.json fallback
            mono_file = target_dir / "posts.json"
            if mono_file.exists():
                try:
                    with open(mono_file, "r", encoding="utf-8") as mf:
                        mono_posts = json.load(mf)
                    if isinstance(mono_posts, list):
                        for p in mono_posts:
                            index.index_post(platform, target_name, p)
                            indexed_count += 1
                except Exception as e:
                    print(f"  Error indexing monolithic {mono_file}: {e}")

    print(f"Reindexing complete! Total indexed posts: {indexed_count}")
    summary = index.get_entity_summary()
    print("Extracted OSINT Entities Summary:")
    for s in summary:
        print(f"  - {s['entity_type']}: {s['unique_count']} unique ({s['occurrence_count']} occurrences)")

if __name__ == "__main__":
    data_dir_arg = sys.argv[1] if len(sys.argv) > 1 else "./data"
    run_reindex(data_dir_arg)
