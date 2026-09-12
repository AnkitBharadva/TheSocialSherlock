"""
HTML/Text Parser Node — Extracts structured data from web pages and text content.
Handles nested comments, metadata, links, forms, and social media text.
"""
import os
import sys
import re
import time
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from app.graph.state import PipelineState

# Attempt readability import
try:
    from readability import Document as ReadabilityDocument
    HAS_READABILITY = True
except ImportError:
    HAS_READABILITY = False


# ─── Entity Extraction Patterns ──────────────────────────────────────────────

EMAIL_PATTERN = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')
PHONE_PATTERN = re.compile(r'(?:\+?\d{1,3}[-.\s]?)?\(?\d{2,4}\)?[-.\s]?\d{3,4}[-.\s]?\d{3,4}')
IP_PATTERN = re.compile(r'\b(?:\d{1,3}\.){3}\d{1,3}\b')
BTC_PATTERN = re.compile(r'\b[13][a-km-zA-HJ-NP-Z1-9]{25,34}\b')
ETH_PATTERN = re.compile(r'\b0x[a-fA-F0-9]{40}\b')
URL_PATTERN = re.compile(r'https?://[^\s<>"\']+')
HASH_PATTERNS = {
    "md5": re.compile(r'\b[a-fA-F0-9]{32}\b'),
    "sha1": re.compile(r'\b[a-fA-F0-9]{40}\b'),
    "sha256": re.compile(r'\b[a-fA-F0-9]{64}\b'),
}


def extract_entities(text: str) -> list[dict]:
    """Extract indicators of compromise and interesting entities from text."""
    entities = []

    for email in set(EMAIL_PATTERN.findall(text)):
        entities.append({"type": "email", "value": email})

    for phone in set(PHONE_PATTERN.findall(text)):
        cleaned = re.sub(r'[\s.-]', '', phone)
        if len(cleaned) >= 7:
            entities.append({"type": "phone", "value": phone.strip()})

    for ip in set(IP_PATTERN.findall(text)):
        # Validate IP ranges
        octets = ip.split(".")
        if all(0 <= int(o) <= 255 for o in octets):
            entities.append({"type": "ip_address", "value": ip})

    for btc in set(BTC_PATTERN.findall(text)):
        entities.append({"type": "btc_address", "value": btc})

    for eth in set(ETH_PATTERN.findall(text)):
        entities.append({"type": "eth_address", "value": eth})

    for url in set(URL_PATTERN.findall(text)[:100]):  # Limit
        entities.append({"type": "url", "value": url})

    # File hashes (only check if not already captured as other patterns)
    for hash_type, pattern in HASH_PATTERNS.items():
        for h in set(pattern.findall(text)):
            if not any(e["value"] == h for e in entities):
                entities.append({"type": f"hash_{hash_type}", "value": h})

    return entities


# ─── HTML Parsing ─────────────────────────────────────────────────────────────

def parse_html_content(html: str, base_url: str = "") -> dict:
    """
    Parse HTML into structured data.
    Extracts: title, headings, meta tags, links, forms, scripts, text content.
    """
    soup = BeautifulSoup(html, "lxml")
    result = {
        "title": "",
        "meta": {},
        "headings": [],
        "links": [],
        "forms": [],
        "scripts": [],
        "text_content": "",
        "tables": [],
        "images": [],
    }

    # Title
    title_tag = soup.find("title")
    if title_tag:
        result["title"] = title_tag.get_text(strip=True)

    # Meta tags
    for meta in soup.find_all("meta"):
        name = meta.get("name") or meta.get("property") or meta.get("http-equiv")
        content = meta.get("content", "")
        if name and content:
            result["meta"][name] = content

    # Headings hierarchy
    for level in range(1, 7):
        for heading in soup.find_all(f"h{level}"):
            result["headings"].append({
                "level": level,
                "text": heading.get_text(strip=True),
            })

    # Links
    for a_tag in soup.find_all("a", href=True)[:200]:
        href = a_tag["href"]
        if base_url and not href.startswith(("http", "mailto:", "tel:", "#")):
            href = urljoin(base_url, href)
        result["links"].append({
            "text": a_tag.get_text(strip=True),
            "href": href,
        })

    # Forms (important for phishing detection)
    for form in soup.find_all("form"):
        form_data = {
            "action": form.get("action", ""),
            "method": form.get("method", "GET").upper(),
            "inputs": [],
        }
        for inp in form.find_all(["input", "textarea", "select"]):
            form_data["inputs"].append({
                "name": inp.get("name", ""),
                "type": inp.get("type", "text"),
                "value": inp.get("value", ""),
            })
        result["forms"].append(form_data)

    # Scripts (for security analysis)
    for script in soup.find_all("script"):
        src = script.get("src", "")
        inline = script.get_text(strip=True)[:200] if not src else ""
        if src or inline:
            result["scripts"].append({"src": src, "inline_preview": inline})

    # Images
    for img in soup.find_all("img", src=True)[:100]:
        src = img["src"]
        if base_url and not src.startswith("http"):
            src = urljoin(base_url, src)
        result["images"].append({
            "src": src,
            "alt": img.get("alt", ""),
        })

    # Tables
    for table in soup.find_all("table")[:10]:
        rows = []
        for tr in table.find_all("tr"):
            cells = [td.get_text(strip=True) for td in tr.find_all(["td", "th"])]
            if cells:
                rows.append(cells)
        if rows:
            result["tables"].append(rows)

    # Main text content
    # Use readability if available for cleaner extraction
    if HAS_READABILITY:
        try:
            doc = ReadabilityDocument(html)
            clean_html = doc.summary()
            clean_soup = BeautifulSoup(clean_html, "lxml")
            result["text_content"] = clean_soup.get_text(separator="\n", strip=True)
        except Exception:
            result["text_content"] = soup.get_text(separator="\n", strip=True)
    else:
        # Remove script/style content before text extraction
        for tag in soup(["script", "style", "noscript","nav","footer","header","aside","menu","form"]):
            tag.decompose()
        result["text_content"] = soup.get_text(separator="\n", strip=True)

    # Clean up excessive whitespace
    result["text_content"] = re.sub(r'\n{3,}', '\n\n', result["text_content"])

    return result


# ─── LangGraph Node Function ─────────────────────────────────────────────────

async def html_parser_node(state: PipelineState) -> dict:
    """
    LangGraph node: Parse raw HTML/text content into structured data.
    """
    start = time.time()

    try:
        raw_html = state.get("raw_html", "")
        raw_markdown = state.get("raw_markdown", "")
        current_url = state.get("current_url", "")

        parsed = {}
        if raw_html:
            # We still parse HTML to get metadata, links, and forms
            parsed = parse_html_content(raw_html, base_url=current_url)

        # 🚨 THE FIX: Crawl4AI gives us perfect markdown. ALWAYS USE IT FIRST!
        extracted_text = raw_markdown

        # Fallback to messy BS4 parsing ONLY if the markdown is completely empty
        if not extracted_text or len(extracted_text.strip()) < 100:
            extracted_text = parsed.get("text_content", "")

        # Extract entities
        full_text = f"{extracted_text}\n{raw_markdown}"
        entities = extract_entities(full_text)

        duration_ms = int((time.time() - start) * 1000)

        return {
            "parsed_data": parsed,
            "extracted_text": extracted_text,
            "extracted_entities": entities,
            "processing_times": {"parser_html": duration_ms},
            "logs": [{
                "node": "parser_html",
                "status": "completed",
                "text_length": len(extracted_text),
                "entities_found": len(entities),
                "duration_ms": duration_ms,
            }],
        }

    except Exception as e:
        duration_ms = int((time.time() - start) * 1000)
        return {
            "parsed_data": {},
            "extracted_text": state.get("raw_markdown", ""),
            "extracted_entities": [],
            "errors": [f"HTML parser error: {str(e)}"],
            "processing_times": {"parser_html": duration_ms},
            "logs": [{"node": "parser_html", "status": "failed", "error": str(e)}],
        }
