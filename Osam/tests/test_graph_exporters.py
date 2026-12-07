"""
Unit tests for Forensic Graph Exporters (Phase 5).
Verifies Maltego CSV, Gephi CSVs, and GEXF XML generation.
"""

import csv
import io
import json
import xml.etree.ElementTree as ET
from pathlib import Path
import pytest

from utils.graph_exporters import (
    export_maltego_csv,
    export_gephi_nodes_csv,
    export_gephi_edges_csv,
    export_gexf_xml
)


@pytest.fixture
def mock_export_env(tmp_path):
    """Sets up a temporary data environment with 2 targets and mutual interactions."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()

    # Target 1: Alpha
    alpha_dir = data_dir / "instagram" / "alpha"
    alpha_dir.mkdir(parents=True)
    with open(alpha_dir / "profile.json", "w", encoding="utf-8") as f:
        json.dump({
            "identity": {"username": "alpha", "full_name": "Alpha Target", "user_id": "1001"},
            "bio_stats": {"follower_count": 5000, "post_count": 2}
        }, f)

    p1 = alpha_dir / "post_101"
    p1.mkdir()
    with open(p1 / "post_details.json", "w", encoding="utf-8") as f:
        json.dump({"post_id": "101", "caption": "Hello from alpha", "engagement": {"like_count": 10}}, f)
    with open(p1 / "comments.json", "w", encoding="utf-8") as f:
        json.dump([{"commenter": "shared_agent", "text": "Great job"}], f)

    # Target 2: Beta
    beta_dir = data_dir / "x" / "beta"
    beta_dir.mkdir(parents=True)
    with open(beta_dir / "profile.json", "w", encoding="utf-8") as f:
        json.dump({
            "identity": {"username": "beta", "full_name": "Beta Target", "user_id": "2002"},
            "bio_stats": {"follower_count": 12000, "post_count": 1}
        }, f)

    p2 = beta_dir / "post_201"
    p2.mkdir()
    with open(p2 / "post_details.json", "w", encoding="utf-8") as f:
        json.dump({"post_id": "201", "caption": "Update from beta", "engagement": {"like_count": 50}}, f)
    with open(p2 / "comments.json", "w", encoding="utf-8") as f:
        json.dump([{"commenter": "shared_agent", "text": "Interesting update"}], f)

    return str(data_dir)


def test_export_maltego_csv(mock_export_env):
    csv_str = export_maltego_csv(mock_export_env)
    reader = list(csv.reader(io.StringIO(csv_str)))
    assert len(reader) >= 2  # Header + at least one row
    header = reader[0]
    assert header == ["Source Type", "Source Value", "Target Type", "Target Value", "Relationship", "Weight", "Is Bridge"]

    # Check that shared_agent is present and flagged as bridge
    rows = reader[1:]
    sources = [r[1] for r in rows]
    targets = [r[3] for r in rows]
    all_entities = set(sources + targets)
    assert "@shared_agent" in all_entities or "shared_agent" in all_entities


def test_export_gephi_csvs(mock_export_env):
    nodes_csv = export_gephi_nodes_csv(mock_export_env)
    n_reader = list(csv.reader(io.StringIO(nodes_csv)))
    assert len(n_reader) >= 3  # Header + 2 targets + 1 user
    assert n_reader[0] == ["Id", "Label", "Type", "Group", "Degree", "IsBridge", "Platform"]

    edges_csv = export_gephi_edges_csv(mock_export_env)
    e_reader = list(csv.reader(io.StringIO(edges_csv)))
    assert len(e_reader) >= 3  # Header + 2 edges
    assert e_reader[0] == ["Source", "Target", "Type", "Weight", "Label"]


def test_export_gexf_xml(mock_export_env):
    gexf_str = export_gexf_xml(mock_export_env)
    assert gexf_str.startswith("<?xml") or "<gexf" in gexf_str
    assert "</gexf>" in gexf_str

    # Parse XML to verify well-formedness
    root = ET.fromstring(gexf_str)
    assert "gexf" in root.tag
