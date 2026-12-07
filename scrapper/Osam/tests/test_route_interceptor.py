import pytest
from unittest.mock import MagicMock
from utils.network_interceptor import should_block_request, setup_route_interception

def test_should_block_request_fonts():
    # Resource type font
    assert should_block_request(resource_type="font", url="https://example.com/assets/font.woff2") is True
    # Extension matching
    assert should_block_request(resource_type="other", url="https://fonts.gstatic.com/s/roboto/v30/KFOmCn.woff2") is True
    assert should_block_request(resource_type="other", url="https://example.com/font.ttf?v=1.2") is True

def test_should_block_request_trackers():
    # Tracker domains
    assert should_block_request(resource_type="script", url="https://www.google-analytics.com/analytics.js") is True
    assert should_block_request(resource_type="script", url="https://connect.facebook.net/en_US/fbevents.js?signals=1") is True
    assert should_block_request(resource_type="script", url="https://static.ads-twitter.com/uwt.js") is True
    assert should_block_request(resource_type="script", url="https://www.clarity.ms/tag/xyz") is True

def test_should_allow_essential_resources():
    # Images, document HTML, styles, API JSON
    assert should_block_request(resource_type="document", url="https://www.instagram.com/narendramodi/") is False
    assert should_block_request(resource_type="xhr", url="https://x.com/i/api/graphql/123/UserByScreenName") is False
    assert should_block_request(resource_type="image", url="https://pbs.twimg.com/media/XYZ.jpg") is False
    assert should_block_request(resource_type="stylesheet", url="https://abs.twimg.com/responsive-web/client-web/bundle.css") is False

def test_setup_route_interception_mock_page():
    mock_page = MagicMock()
    result = setup_route_interception(mock_page)
    assert result is True
    mock_page.route.assert_called_once()
    route_pattern, handler = mock_page.route.call_args[0]
    assert route_pattern == "**/*"

    # Test handler behavior with blocked request
    mock_route_blocked = MagicMock()
    mock_route_blocked.request.resource_type = "font"
    mock_route_blocked.request.url = "https://example.com/font.woff2"
    handler(mock_route_blocked)
    mock_route_blocked.abort.assert_called_once()
    mock_route_blocked.continue_.assert_not_called()

    # Test handler behavior with allowed request
    mock_route_allowed = MagicMock()
    mock_route_allowed.request.resource_type = "image"
    mock_route_allowed.request.url = "https://example.com/photo.jpg"
    handler(mock_route_allowed)
    mock_route_allowed.continue_.assert_called_once()
