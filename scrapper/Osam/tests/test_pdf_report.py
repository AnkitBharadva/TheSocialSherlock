"""
Unit tests for Executive PDF Intelligence Briefing Dossier Generator (Phase 5).
Verifies data compilation, HTML report rendering, and Playwright PDF generation.
"""

import json
import sqlite3
import pytest
from pathlib import Path

from utils.pdf_report import build_dossier_data, render_html_dossier, generate_target_pdf


@pytest.fixture
def mock_dossier_env(tmp_path):
    """Sets up a temporary data environment with a target, posts, and vault entities."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()

    target_dir = data_dir / "x" / "investigated_target"
    target_dir.mkdir(parents=True)

    with open(target_dir / "profile.json", "w", encoding="utf-8") as f:
        json.dump({
            "identity": {
                "username": "investigated_target",
                "full_name": "Target Subject Alpha",
                "user_id": "999888777",
                "is_verified": True,
                "location": "Geneva, Switzerland",
                "external_url": "https://secure-intel.org",
                "created_at": "2020-05-12T10:00:00Z"
            },
            "bio_stats": {
                "bio": "Investigative subject bio with test keywords.",
                "follower_count": 45000,
                "following_count": 120,
                "post_count": 2,
                "scraped_at": "2026-09-20T12:00:00Z"
            }
        }, f)

    # Post 1
    p1 = target_dir / "post_01"
    p1.mkdir()
    with open(p1 / "post_details.json", "w", encoding="utf-8") as f:
        json.dump({
            "post_id": "post_01",
            "caption": "Urgent announcement regarding BTC wallet and contact.",
            "posted_at": "2026-09-18T14:30:00Z",
            "engagement": {
                "like_count": 1500,
                "comment_count": 230,
                "share_count": 85,
                "view_count": 12000
            },
            "hashtags": ["osint", "investigation"],
            "mentions": ["analyst_one"]
        }, f)

    # Post 2
    p2 = target_dir / "post_02"
    p2.mkdir()
    with open(p2 / "post_details.json", "w", encoding="utf-8") as f:
        json.dump({
            "post_id": "post_02",
            "caption": "Secondary post with minimal engagement.",
            "posted_at": "2026-09-19T09:15:00Z",
            "engagement": {
                "like_count": 50,
                "comment_count": 5,
                "share_count": 2,
                "view_count": 400
            },
            "hashtags": ["intel"],
            "mentions": []
        }, f)

    # Populate vault_index.db with mock entities
    db_path = data_dir / "vault_index.db"
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE vault_entities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            entity_type TEXT,
            entity_value TEXT,
            normalized_value TEXT,
            platform TEXT,
            target TEXT,
            post_id TEXT,
            detected_at TEXT
        )
    """)
    cur.execute("""
        INSERT INTO vault_entities (entity_type, entity_value, normalized_value, platform, target, post_id)
        VALUES ('crypto_btc_legacy', '1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa', '1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa', 'x', 'investigated_target', 'post_01'),
               ('phone', '+14155552671', '+14155552671', 'x', 'investigated_target', 'post_01'),
               ('telegram_invite', 'https://t.me/intel_ops', 'intel_ops', 'x', 'investigated_target', 'post_01')
    """)
    conn.commit()
    conn.close()

    return str(data_dir)


def test_build_dossier_data(mock_dossier_env):
    data = build_dossier_data("x", "investigated_target", data_dir=mock_dossier_env)
    assert data["target"] == "investigated_target"
    assert data["platform"] == "x"
    assert data["identity"]["full_name"] == "Target Subject Alpha"
    assert data["identity"]["follower_count"] == 45000
    assert data["analytics"]["total_posts_archived"] == 2
    assert data["analytics"]["total_likes"] == 1550
    assert data["total_iocs"] == 3
    assert len(data["entities"]["crypto"]) == 1
    assert len(data["entities"]["phone"]) == 1
    assert len(data["entities"]["invite"]) == 1
    assert len(data["top_posts"]) == 2
    assert data["top_posts"][0]["post_id"] == "post_01"  # Ranked first due to higher engagement


def test_render_html_dossier(mock_dossier_env):
    data = build_dossier_data("x", "investigated_target", data_dir=mock_dossier_env)
    html = render_html_dossier(data)
    assert "<!DOCTYPE html>" in html
    assert "Target Subject Alpha" in html
    assert "@investigated_target" in html
    assert "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa" in html
    assert "+14155552671" in html
    assert "CONFIDENTIAL // OSINT INVESTIGATIVE INTELLIGENCE DOSSIER" in html
    assert "Evidence Catalog" in html


@pytest.mark.asyncio
async def test_generate_target_pdf(mock_dossier_env):
    pdf_bytes = await generate_target_pdf("x", "investigated_target", data_dir=mock_dossier_env)
    assert isinstance(pdf_bytes, bytes)
    assert len(pdf_bytes) > 1000
    assert pdf_bytes.startswith(b"%PDF-")
