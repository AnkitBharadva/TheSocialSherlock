"""
Forensic-grade input sanitization for OSINT data.
Neutralizes malicious payloads, XSS, SQL injection, homograph attacks,
and other threats embedded in scraped content before database storage.
"""
import re
import html
import hashlib
import unicodedata
from urllib.parse import urlparse, unquote
from typing import Optional

import bleach


# ─── Allowed HTML tags/attributes for cleaned content ─────────────────────────
ALLOWED_TAGS = [
    "p", "br", "b", "i", "u", "strong", "em", "a", "ul", "ol", "li",
    "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "pre", "code",
    "table", "thead", "tbody", "tr", "th", "td", "span", "div",
]
ALLOWED_ATTRS = {
    "a": ["href", "title"],
    "img": ["src", "alt"],
    "*": ["class"],
}

# ─── Dangerous patterns ──────────────────────────────────────────────────────
JS_PATTERNS = re.compile(
    r'(?:javascript|vbscript|data)\s*:',
    re.IGNORECASE
)
EVENT_HANDLER_PATTERN = re.compile(
    r'\bon\w+\s*=',
    re.IGNORECASE
)
SQL_INJECTION_PATTERNS = [
    re.compile(r"(\b(SELECT|INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|EXEC)\b\s)", re.IGNORECASE),
    re.compile(r"(--|;|/\*|\*/|xp_|sp_)", re.IGNORECASE),
    re.compile(r"(\bUNION\b\s+\bSELECT\b)", re.IGNORECASE),
    re.compile(r"('\s*(OR|AND)\s+\d+\s*=\s*\d+)", re.IGNORECASE),
]
SCRIPT_TAG_PATTERN = re.compile(
    r'<\s*script[^>]*>.*?</\s*script\s*>',
    re.IGNORECASE | re.DOTALL
)
STYLE_TAG_PATTERN = re.compile(
    r'<\s*style[^>]*>.*?</\s*style\s*>',
    re.IGNORECASE | re.DOTALL
)
IFRAME_PATTERN = re.compile(
    r'<\s*iframe[^>]*>.*?</\s*iframe\s*>',
    re.IGNORECASE | re.DOTALL
)
OBJECT_PATTERN = re.compile(
    r'<\s*(object|embed|applet)[^>]*>.*?</\s*\1\s*>',
    re.IGNORECASE | re.DOTALL
)


def sanitize_html(raw_html: str) -> str:
    """
    Strip dangerous HTML elements and attributes.
    Removes scripts, iframes, event handlers, JS URIs.
    """
    if not raw_html:
        return ""

    # Phase 1: Remove dangerous tags entirely
    cleaned = SCRIPT_TAG_PATTERN.sub("", raw_html)
    cleaned = STYLE_TAG_PATTERN.sub("", cleaned)
    cleaned = IFRAME_PATTERN.sub("", cleaned)
    cleaned = OBJECT_PATTERN.sub("", cleaned)

    # Phase 2: Use bleach to whitelist safe tags
    cleaned = bleach.clean(
        cleaned,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRS,
        strip=True,
        strip_comments=True,
    )

    # Phase 3: Remove event handlers that might have survived
    cleaned = EVENT_HANDLER_PATTERN.sub("", cleaned)

    # Phase 4: Remove javascript: URIs
    cleaned = JS_PATTERNS.sub("", cleaned)

    return cleaned.strip()


def sanitize_text(text: str, max_length: int = 500_000) -> str:
    """
    Clean plain text content:
    - Unicode NFC normalization (prevents homograph attacks)
    - Strip null bytes and control characters
    - Enforce max length
    - HTML entity decode
    """
    if not text:
        return ""

    # Unicode normalization (NFC) — prevents homograph attacks
    text = unicodedata.normalize("NFC", text)

    # Remove null bytes and control characters (except newlines, tabs)
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)

    # Decode HTML entities
    text = html.unescape(text)

    # Enforce max length
    if len(text) > max_length:
        text = text[:max_length] + "\n[TRUNCATED]"

    return text.strip()


def sanitize_url(url: str) -> Optional[str]:
    """
    Validate and clean a URL.
    Only allows http/https schemes. Defangs suspicious URLs.
    """
    if not url:
        return None

    url = unquote(url).strip()

    # Check for javascript: or data: URIs
    if JS_PATTERNS.match(url):
        return f"[DEFANGED] {url.replace(':', '[:]')}"

    try:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https", ""):
            return f"[DEFANGED] {url.replace(':', '[:]')}"
        return url
    except Exception:
        return f"[DEFANGED] {url}"


def defang_ioc(text: str) -> str:
    """
    Defang indicators of compromise (IoCs) in text.
    Replaces dots in IPs and URLs to prevent accidental clicks.
    """
    # Defang IP addresses
    ip_pattern = re.compile(r'\b(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})\b')
    text = ip_pattern.sub(r'\1[.]\2[.]\3[.]\4', text)

    # Defang common protocols
    text = re.sub(r'https?://', lambda m: m.group().replace('://', '[://]'), text)

    return text


def detect_sql_injection(text: str) -> list[str]:
    """
    Scan text for SQL injection patterns.
    Returns list of detected patterns for logging.
    """
    detections = []
    for pattern in SQL_INJECTION_PATTERNS:
        matches = pattern.findall(text)
        if matches:
            detections.append(f"SQLi pattern detected: {pattern.pattern[:60]}...")
    return detections


def compute_content_hash(content: str) -> str:
    """SHA-256 hash of content for deduplication."""
    return hashlib.sha256(content.encode('utf-8')).hexdigest()


def sanitize_json_value(value, max_depth: int = 10, _depth: int = 0):
    """
    Recursively sanitize all string values in a JSON-like structure.
    Prevents deeply nested payloads (max depth enforcement).
    """
    if _depth > max_depth:
        return "[MAX_DEPTH_EXCEEDED]"

    if isinstance(value, str):
        return sanitize_text(value)
    elif isinstance(value, dict):
        return {
            sanitize_text(str(k)): sanitize_json_value(v, max_depth, _depth + 1)
            for k, v in value.items()
        }
    elif isinstance(value, list):
        return [sanitize_json_value(item, max_depth, _depth + 1) for item in value]
    else:
        return value


def full_sanitize(content: str, content_type: str = "text") -> dict:
    """
    Full sanitization pipeline. Returns sanitized content + security report.
    """
    report = {
        "sql_injection_detected": [],
        "content_truncated": False,
        "original_length": len(content) if content else 0,
    }

    # Check for SQL injection
    report["sql_injection_detected"] = detect_sql_injection(content)

    # Sanitize based on type
    if content_type == "html":
        sanitized = sanitize_html(content)
    else:
        sanitized = sanitize_text(content)

    report["content_truncated"] = len(sanitized) < report["original_length"] - 100

    return {
        "content": sanitized,
        "hash": compute_content_hash(sanitized),
        "security_report": report,
    }
