import pytest
from unittest.mock import MagicMock
from playwright._impl._errors import Error as PlaywrightError
from utils.scrapling_patch import _safe_get_headers, _safe_get_async_headers, ResponseFactory
from scrapling.engines.toolbelt.custom import Response


class MockCollectedResponse:
    """Simulates a Playwright Response where the C++ object was garbage collected."""
    def __init__(self, headers_dict=None):
        self._headers = headers_dict or {"content-type": "text/html; charset=utf-8", "server": "tsa_b"}
        self.status = 200
        self.status_text = "OK"
        self.url = "https://x.com/narendramodi"
        self.request = MagicMock()
        self.request.headers = {"user-agent": "Mozilla/5.0"}
        self.request.all_headers.side_effect = PlaywrightError(
            "Request.all_headers: The object has been collected to prevent unbounded heap growth."
        )
        self.request.redirected_from = None

    @property
    def headers(self):
        return self._headers

    def all_headers(self):
        raise PlaywrightError(
            "Response.all_headers: The object has been collected to prevent unbounded heap growth."
        )

    def body(self):
        raise PlaywrightError(
            "Response.body: The object has been collected to prevent unbounded heap growth."
        )


def test_safe_get_headers_collected():
    """Verify _safe_get_headers falls back to .headers property when all_headers() throws GC error."""
    mock_resp = MockCollectedResponse({"content-type": "text/html"})
    headers = _safe_get_headers(mock_resp)
    assert headers == {"content-type": "text/html"}


def test_safe_get_headers_none():
    """Verify _safe_get_headers safely handles None without exceptions."""
    assert _safe_get_headers(None) == {}


@pytest.mark.asyncio
async def test_safe_get_async_headers_collected():
    """Verify _safe_get_async_headers falls back to .headers property."""
    mock_resp = MockCollectedResponse({"x-custom": "value"})
    headers = await _safe_get_async_headers(mock_resp)
    assert headers == {"x-custom": "value"}


def test_response_factory_with_collected_response():
    """Verify ResponseFactory.from_playwright_response builds a valid Response even when the underlying
    Playwright response object was collected by the browser driver."""
    mock_page = MagicMock()
    mock_page.url = "https://x.com/narendramodi"
    mock_page.content.return_value = "<html><body>Modi Profile</body></html>"
    mock_page.context.cookies.return_value = []

    collected_resp = MockCollectedResponse()

    # This previously crashed with:
    # Error: Response.all_headers: The object has been collected to prevent unbounded heap growth.
    res = ResponseFactory.from_playwright_response(
        page=mock_page,
        first_response=collected_resp,
        final_response=collected_resp,
        parser_arguments={},
        collect_history=False
    )

    assert isinstance(res, Response)
    assert res.status == 200
    assert res.url == "https://x.com/narendramodi"
    assert b"Modi Profile" in res.body
    assert res.headers == {"content-type": "text/html; charset=utf-8", "server": "tsa_b"}
    assert res.request_headers == {"user-agent": "Mozilla/5.0"}
