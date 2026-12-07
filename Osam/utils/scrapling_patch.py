"""
Scrapling & Playwright Monkey Patch
Fixes the Playwright error:
'Response.all_headers: The object has been collected to prevent unbounded heap growth.'
which occurs during long scraping sessions (e.g. infinite/multi-thousand post discovery)
when Playwright disposes older dispatchers in its internal GC bucket.
"""
import logging
from scrapling.engines.toolbelt import convertor
from scrapling.engines.toolbelt.convertor import ResponseFactory, Response, StatusText

logger = logging.getLogger("social_scraper.patch")


def _safe_get_headers(obj) -> dict:
    if not obj:
        return {}
    try:
        return obj.all_headers()
    except Exception:
        try:
            return dict(obj.headers)
        except Exception:
            return {}


async def _safe_get_async_headers(obj) -> dict:
    if not obj:
        return {}
    try:
        return await obj.all_headers()
    except Exception:
        try:
            return dict(obj.headers)
        except Exception:
            return {}


def _patched_from_playwright_response(
    cls,
    page,
    first_response,
    final_response,
    parser_arguments,
    meta=None,
    xhr_captured=None,
    collect_history=True,
):
    final_response = final_response if final_response else first_response
    if not final_response:
        raise ValueError("Failed to get a response from the page")

    extract_enc = getattr(cls, "_ResponseFactory__extract_browser_encoding", None)
    content_type_raw = ""
    try:
        content_type_raw = final_response.headers.get("content-type", "")
    except Exception:
        pass

    encoding = extract_enc(content_type_raw) if extract_enc else "utf-8"
    status_code = getattr(final_response, "status", 200)
    status_text = getattr(final_response, "status_text", None) or StatusText.get(status_code)

    history = cls._process_response_history(first_response, parser_arguments) if collect_history else []
    try:
        ct = content_type_raw
        if not ct:
            ct = _safe_get_headers(final_response).get("content-type", "")

        if page and ("html" in ct or not ct):
            page_content = cls._get_page_content(page).encode("utf-8")
        else:
            try:
                page_content = final_response.body()
            except Exception:
                page_content = cls._get_page_content(page).encode("utf-8") if page else b""
    except Exception as e:
        logger.debug(f"Error getting page content in patched convertor: {e}")
        try:
            page_content = cls._get_page_content(page).encode("utf-8") if page else b""
        except Exception:
            page_content = b""

    cookies = ()
    if page:
        try:
            cookies = tuple(dict(cookie) for cookie in page.context.cookies())
        except Exception:
            cookies = ()

    response = Response(
        **{
            "url": page.url if page else getattr(first_response, "url", ""),
            "content": page_content,
            "status": status_code,
            "reason": status_text,
            "encoding": encoding,
            "cookies": cookies,
            "headers": _safe_get_headers(first_response),
            "request_headers": _safe_get_headers(getattr(first_response, "request", None)),
            "history": history,
            "meta": meta,
            **parser_arguments,
        }
    )
    if xhr_captured:
        response.captured_xhr = [
            cls.from_playwright_response(None, p, None, {}, collect_history=False) for p in xhr_captured
        ]
    return response


# Apply monkey patch at startup
ResponseFactory.from_playwright_response = classmethod(_patched_from_playwright_response)
convertor._safe_get_headers = _safe_get_headers
convertor._safe_get_async_headers = _safe_get_async_headers
logger.debug("Playwright Response GC defense patch applied.")
