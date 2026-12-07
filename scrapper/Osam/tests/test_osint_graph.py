import os
import json
import sqlite3
import pytest
from pathlib import Path
from utils.graph import OSINTGraphEngine

def test_osint_graph_construction_and_bridges(tmp_path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()

    # Create target A: Instagram / target_alpha
    tgt_a = data_dir / "instagram" / "target_alpha" / "post_1"
    tgt_a.mkdir(parents=True)
    with open(tgt_a / "comments.json", "w", encoding="utf-8") as f:
        json.dump([
            {"username": "mutual_user", "text": "Great post!"},
            {"username": "user_alpha_only", "text": "Awesome"}
        ], f)

    # Create target B: Telegram / target_beta
    tgt_b = data_dir / "telegram" / "target_beta" / "post_2"
    tgt_b.mkdir(parents=True)
    with open(tgt_b / "comments.json", "w", encoding="utf-8") as f:
        json.dump([
            {"username": "mutual_user", "text": "Saw you on IG too!"},
            {"username": "user_beta_only", "text": "Telegram rocks"}
        ], f)

    # Create vault_index.db with shared entity
    db_file = data_dir / "vault_index.db"
    conn = sqlite3.connect(str(db_file))
    conn.executescript("""
        CREATE TABLE vault_entities (
            id INTEGER PRIMARY KEY,
            entity_type TEXT,
            entity_value TEXT,
            normalized_value TEXT,
            platform TEXT,
            target TEXT,
            post_id TEXT,
            detected_at TEXT
        );
        INSERT INTO vault_entities (entity_type, entity_value, normalized_value, platform, target, post_id)
        VALUES
            ('crypto_btc_legacy', '1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa', '1a1zp1ep5qgefidmptftl5slmv7divfna', 'instagram', 'target_alpha', 'post_1'),
            ('crypto_btc_legacy', '1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa', '1a1zp1ep5qgefidmptftl5slmv7divfna', 'telegram', 'target_beta', 'post_2');
    """)
    conn.commit()
    conn.close()

    engine = OSINTGraphEngine(str(data_dir))
    graph_data = engine.build_graph(max_nodes=100, include_entities=True)

    # Check metrics
    metrics = graph_data["metrics"]
    assert metrics["target_count"] == 2
    assert metrics["total_nodes"] >= 4

    nodes = graph_data["nodes"]
    node_ids = [n["id"] for n in nodes]
    assert "target:instagram:target_alpha" in node_ids
    assert "target:telegram:target_beta" in node_ids
    assert "user:mutual_user" in node_ids
    assert "entity:crypto_btc_legacy:1a1zp1ep5qgefidmptftl5slmv7divfna" in node_ids

    # Check that mutual_user and shared BTC address are detected as cross-target bridges!
    bridge_ids = [b["node_id"] for b in graph_data["bridges"]]
    assert "user:mutual_user" in bridge_ids
    assert "entity:crypto_btc_legacy:1a1zp1ep5qgefidmptftl5slmv7divfna" in bridge_ids

    # Check Vis.js edge structure
    edges = graph_data["edges"]
    assert len(edges) >= 4
    for e in edges:
        assert "from" in e
        assert "to" in e
        assert "arrows" in e
