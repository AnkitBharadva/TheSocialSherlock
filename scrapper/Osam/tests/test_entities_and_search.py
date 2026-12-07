import pytest
from utils.entities import extract_entities_from_text, flatten_entities_summary
from utils.search_index import VaultSearchIndex

def test_extract_cryptocurrency_wallets():
    sample_text = """
    Donations accepted at:
    Bitcoin: 1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa or bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq
    Ethereum: 0x742d35Cc6634C0532925a3b844Bc454e4438f44e
    Tron: TL54u8D7fR1h1BqfQ6h6W4f7j3kL4M5N6P
    Monero: 44AFFq5kSiGBoZ4NMDwYtN18obc8AemS33DBLWs3H7otXft3XjrpDtQGv7SqSsaBYBb98uNbr2VBBEt7f2wfn3RVGQBEP3A
    """
    entities = extract_entities_from_text(sample_text)
    assert "crypto_btc_legacy" in entities
    assert "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa" in entities["crypto_btc_legacy"]
    assert "crypto_btc_bech32" in entities
    assert "bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq" in entities["crypto_btc_bech32"]
    assert "crypto_eth_evm" in entities
    assert "0x742d35Cc6634C0532925a3b844Bc454e4438f44e" in entities["crypto_eth_evm"]
    assert "crypto_tron" in entities
    assert "crypto_monero" in entities

def test_extract_contact_and_invites():
    sample_text = """
    Join our channel: https://t.me/intel_alerts or t.me/+abcdef12345
    WhatsApp group: chat.whatsapp.com/L1M2N3O4P5Q6R7S8T9U0V1
    Discord: discord.gg/cyberops
    Contact: investigator@protonmail.com or call +1 (555) 234-5678
    Dark web mirror: exampldarkweb234567abcdefghijklmno.onion
    """
    entities = extract_entities_from_text(sample_text)
    assert "telegram_invite" in entities
    assert "intel_alerts" in entities["telegram_invite"]
    assert "whatsapp_invite" in entities
    assert "discord_invite" in entities
    assert "email" in entities
    assert "investigator@protonmail.com" in entities["email"]
    assert "phone" in entities
    assert "onion_domain" in entities

def test_vault_fts_search_and_entity_index(tmp_path):
    index = VaultSearchIndex(db_dir=str(tmp_path))

    # Index Post 1
    post1 = {
        "post_id": "p_001",
        "caption": "URGENT: Send funds to our BTC wallet 1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa before the deadline!",
        "author_signature": "TargetAlpha",
        "posted_at": "2026-09-20T10:00:00Z",
        "comments": [{"text": "Is this legitimate? Contact +1 555 123 4567"}]
    }
    index.index_post("telegram", "targetalpha", post1)

    # Index Post 2
    post2 = {
        "post_id": "p_002",
        "caption": "Beautiful sunny day at Central Park! #vacation #nature",
        "author_signature": "TargetBeta",
        "posted_at": "2026-09-20T11:00:00Z",
        "comments": [{"text": "Amazing view!"}]
    }
    index.index_post("instagram", "targetbeta", post2)

    # Search keyword
    res1 = index.search(query="deadline")
    assert res1["total"] == 1
    assert res1["results"][0]["post_id"] == "p_001"

    # Search crypto wallet address directly in FTS
    res2 = index.search(query="1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa")
    assert res2["total"] == 1
    assert res2["results"][0]["post_id"] == "p_001"

    # Filter by platform
    res3 = index.search(query="", platform="instagram")
    assert res3["total"] == 1
    assert res3["results"][0]["post_id"] == "p_002"

    # Filter by entity type
    res4 = index.search(query="", entity_type="phone")
    assert res4["total"] == 1
    assert res4["results"][0]["post_id"] == "p_001"

    # Summary
    summary = index.get_entity_summary()
    types = [s["entity_type"] for s in summary]
    assert "crypto_btc_legacy" in types
    assert "phone" in types
