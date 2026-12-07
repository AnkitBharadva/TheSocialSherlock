import pytest
from unittest.mock import patch, MagicMock
from scrapers.telegram import TelegramScraper, parse_count_str, format_iso_timestamp


def test_telegram_clean_channel_username():
    scraper = TelegramScraper(max_posts=5)
    assert scraper._clean_channel_username("@durov") == "durov"
    assert scraper._clean_channel_username("durov") == "durov"
    assert scraper._clean_channel_username("https://t.me/durov") == "durov"
    assert scraper._clean_channel_username("https://t.me/s/durov") == "durov"
    assert scraper._clean_channel_username("https://t.me/goreunit/") == "goreunit"
    assert scraper._clean_channel_username("https://t.me/s/goreunit/") == "goreunit"


def test_telegram_parse_count_str():
    assert parse_count_str("1.5K") == 1500
    assert parse_count_str("2.3M") == 2300000
    assert parse_count_str("62 742 subscribers") == 62742
    assert parse_count_str("0") == 0
    assert parse_count_str(None) == 0


def test_telegram_tgstat_mirror_fallback_parsing():
    sample_html = """
    <div class="post-container" id="post-123">
        <div class="post-header">
            <small>19 Sep, 12:38</small>
            <a href="https://in.tgstat.com/channel/@testchan/1001">Link</a>
        </div>
        <div class="post-text">Breaking security news update #osint @admin</div>
        <div class="post-views"><i class="uil-eye"></i>5.2k</div>
        <span class="btn"><i class="uil-corner-up-right"></i>15</span>
        <span class="btn" data-original-title="Reactions<div class='text-left'>🔥 - 42</div>"><i class="uil-thumbs-up"></i>50</span>
    </div>
    """
    scraper = TelegramScraper(max_posts=5)
    
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.text = sample_html

    with patch("requests.get", return_value=mock_resp):
        posts, ids = scraper._extract_tgstat_posts("testchan", max_posts=5)

    assert "1001" in ids
    assert "1001" in posts
    post = posts["1001"]
    assert post.post_id == "1001"
    assert "Breaking security news update" in post.caption
    assert "osint" in post.hashtags
    assert "admin" in post.mentions
    assert post.engagement.view_count == 5200
    assert post.engagement.share_count == 15
    assert post.engagement.like_count == 50
    assert post.engagement.reactions_breakdown.get("🔥") == 42
    assert TelegramScraper._cached_posts.get("testchan/1001") == post


def test_telegram_scrape_post_cache_retrieval():
    scraper = TelegramScraper(max_posts=5)
    mock_post = MagicMock()
    TelegramScraper._cached_posts["cachedchannel/999"] = mock_post

    result = scraper.scrape_post("cachedchannel", "999", page=None)
    assert result == mock_post


def test_telegram_sensitive_content_media_placeholder():
    sample_html = """
    <div class="post-container" id="post-888">
        <div class="post-header">
            <small>19 Sep, 14:00</small>
            <a href="https://tgstat.com/channel/@goreunit/5555">Link</a>
        </div>
        <div class="post-text">Sensitive war footage report</div>
        <div class="isPhoto post-img-placeholder"></div>
        <div class="post-views">10k</div>
    </div>
    """
    scraper = TelegramScraper(max_posts=5)
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.text = sample_html

    with patch("requests.get", return_value=mock_resp):
        post = scraper._extract_tgstat_single_post("goreunit", "5555")

    assert post is not None
    assert post.post_id == "5555"
    assert post.post_type == "photo"
    assert post.possibly_sensitive is True
    assert len(post.media) == 0  # Anonymous media is blocked, but marked sensitive


def test_parse_session_file_json(tmp_path):
    import json
    from utils.cookies import parse_session_file

    session_data = {
        "cookies": [
            {
                "name": "stel_ssid",
                "value": "fake_telegram_session_token",
                "domain": ".telegram.org",
                "path": "/",
                "secure": True,
                "httpOnly": True
            }
        ]
    }
    json_path = str(tmp_path / "telegram_session.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(session_data, f)

    cookies = parse_session_file(json_path)
    assert len(cookies) == 1
    assert cookies[0]["name"] == "stel_ssid"
    assert cookies[0]["value"] == "fake_telegram_session_token"

