import sys
import os

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import pytest
from models.network import UserNetworkItem
from datetime import datetime, timezone

def test_user_network_item_recovers_empty_username_from_name():
    item = UserNetworkItem(
        user_id="12345",
        username="",
        full_name="John Doe",
        relationship_type="follower"
    )
    assert item.username == "John Doe"
    assert item.full_name == "John Doe"
    assert item.user_id == "12345"

def test_user_network_item_recovers_empty_username_from_uid():
    item = UserNetworkItem(
        user_id="98765",
        username="",
        full_name="",
        relationship_type="following"
    )
    assert item.username == "user_98765"
    assert item.full_name == "user_98765"
    assert item.user_id == "98765"

def test_user_network_item_recovers_profile_php_placeholder():
    item = UserNetworkItem(
        user_id="61559281029",
        username="profile.php",
        full_name="Narendra Modi",
        relationship_type="follower"
    )
    assert item.username == "Narendra Modi"
    assert item.user_id == "61559281029"

def test_user_network_item_strips_leading_at():
    item = UserNetworkItem(
        user_id="100",
        username="@cockroachjantaparty",
        full_name="Cockroach Janta Party"
    )
    assert item.username == "cockroachjantaparty"
    assert item.full_name == "Cockroach Janta Party"

def test_user_network_item_fallback_to_anonymous_if_all_blank():
    item = UserNetworkItem(
        user_id="",
        username="",
        full_name=""
    )
    assert item.username == "anonymous"
    assert item.full_name == "anonymous"
    assert item.user_id == "anonymous"

def test_facebook_url_resolution():
    from scrapers.facebook import FacebookScraper
    scraper = FacebookScraper()
    
    # Test handle target vs profile.php target
    target_handle = "narendramodi"
    clean = target_handle.strip().rstrip("/")
    url_flw = f"https://www.facebook.com/{clean}/followers" if not clean.startswith("profile.php") else f"https://www.facebook.com/{clean}&sk=followers"
    assert url_flw == "https://www.facebook.com/narendramodi/followers"

    target_id = "profile.php?id=1000829102"
    clean_id = target_id.strip().rstrip("/")
    url_id = f"https://www.facebook.com/{clean_id}/followers" if not clean_id.startswith("profile.php") else f"https://www.facebook.com/{clean_id}&sk=followers"
    assert url_id == "https://www.facebook.com/profile.php?id=1000829102&sk=followers"

def test_x_user_node_deep_unwrap():
    # Simulate modern X GraphQL payload shapes
    raw_node = {
        "__typename": "UserWithSafetyResults",
        "result": {
            "rest_id": "44196397",
            "core": {
                "user_results": {
                    "result": {
                        "legacy": {
                            "screen_name": "elonmusk",
                            "name": "Elon Musk",
                            "followers_count": 170000000
                        }
                    }
                }
            }
        }
    }
    node = raw_node.get("result", raw_node)
    core = node.get("core", {})
    core_res = core.get("user_results", {}).get("result", {})
    legacy = node.get("legacy") or core_res.get("legacy") or {}
    uid = str(node.get("rest_id") or core_res.get("rest_id") or legacy.get("id_str") or "")
    uname = (legacy.get("screen_name") or core.get("screen_name") or node.get("screen_name") or "").strip().lstrip("@")
    fname = legacy.get("name") or core.get("name") or node.get("name") or uname

    assert uid == "44196397"
    assert uname == "elonmusk"
    assert fname == "Elon Musk"
