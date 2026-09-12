"""
Full-Text Extraction Engine.
Uses Trafilatura for high-precision, boilerplate-free body text, timestamps,
and author metadata, with fallback to BeautifulSoup / lxml cleaning.
"""

from __future__ import annotations
import logging
from typing import Dict, Optional, Tuple, Any
from urllib.parse import urlparse
import httpx
import trafilatura
from bs4 import BeautifulSoup

from news_aggregator_agent.config import config

logger = logging.getLogger(__name__)


class FullTextExtractor:
    """
    High-precision web content and full-text extractor.
    Eliminates ads, headers, footers, and navigations.
    """

    def __init__(self, timeout: int = 15, user_agent: Optional[str] = None):
        self.timeout = timeout
        self.user_agent = user_agent or config.ingestion.user_agent
        self.headers = {
            "User-Agent": self.user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }

    @staticmethod
    def resolve_real_url(url: str) -> str:
        """Resolve Google News RSS wrapped URLs to actual publisher articles."""
        if "news.google.com" in url:
            try:
                from googlenewsdecoder import new_decoderv1
                res = new_decoderv1(url)
                if res.get("status") and res.get("decoded_url"):
                    return res["decoded_url"]
            except Exception as exc:
                logger.debug(f"Failed to decode Google News URL {url}: {exc}")
        return url

    async def fetch_html(self, url: str) -> Optional[str]:
        """Fetch raw HTML content from URL, resolving redirects and bypassing CDN/Akamai/Cloudflare bot blocks."""
        real_url = self.resolve_real_url(url)
        
        # 1. Primary: curl_cffi with Chrome 120 browser TLS fingerprint & HTTP/2
        try:
            from curl_cffi.requests import AsyncSession
            async with AsyncSession() as session:
                resp = await session.get(
                    real_url,
                    impersonate="chrome120",
                    timeout=self.timeout,
                    allow_redirects=True,
                    verify=False
                )
                if resp.status_code == 200:
                    return resp.text
                logger.debug(f"curl_cffi returned HTTP {resp.status_code} for {real_url}, falling back to httpx")
        except Exception as exc:
            logger.debug(f"curl_cffi fetch exception for {real_url}: {exc}")

        # 2. Fallback: HTTPX with browser headers
        try:
            async with httpx.AsyncClient(
                headers=self.headers,
                timeout=self.timeout,
                follow_redirects=True,
                verify=False  # allow varied certs for news feeds
            ) as client:
                resp = await client.get(real_url)
                if resp.status_code == 200:
                    return resp.text
                logger.warning(f"HTTP {resp.status_code} fetching {real_url}")
                return None
        except Exception as exc:
            logger.error(f"Error fetching URL {real_url}: {exc}")
            return None

    def fetch_html_sync(self, url: str) -> Optional[str]:
        """Synchronous fetch helper with Chrome TLS fingerprinting."""
        real_url = self.resolve_real_url(url)
        
        # 1. Primary: curl_cffi with Chrome 120 browser TLS fingerprint
        try:
            from curl_cffi import requests as c_requests
            resp = c_requests.get(
                real_url,
                impersonate="chrome120",
                timeout=self.timeout,
                allow_redirects=True,
                verify=False
            )
            if resp.status_code == 200:
                return resp.text
        except Exception as exc:
            logger.debug(f"curl_cffi sync fetch failed for {real_url}: {exc}")

        # 2. Fallback: HTTPX Client
        try:
            with httpx.Client(
                headers=self.headers,
                timeout=self.timeout,
                follow_redirects=True,
                verify=False
            ) as client:
                resp = client.get(real_url)
                if resp.status_code == 200:
                    return resp.text
                return None
        except Exception as exc:
            logger.error(f"Sync error fetching {real_url}: {exc}")
            return None

    def extract_from_html(self, html: str, url: str = "") -> Dict[str, Any]:
        """
        Extract clean full-text body, metadata, author, date, and title.
        Priority: Trafilatura -> BeautifulSoup / heuristic fallback.
        """
        result = {
            "title": "",
            "author": None,
            "published_raw": None,
            "body_text": "",
            "clean_markdown": "",
            "word_count": 0,
            "language": "en",
            "domain": urlparse(url).netloc if url else "",
            "extraction_method": "trafilatura"
        }

        if not html:
            return result

        # 1. Primary extraction via Trafilatura
        try:
            extracted_text = trafilatura.extract(
                html,
                url=url,
                include_comments=False,
                include_tables=True,
                include_images=False,
                include_links=True,
                output_format="txt",
                favor_precision=True
            )

            metadata = trafilatura.extract_metadata(html, default_url=url)

            if extracted_text and len(extracted_text.strip()) >= config.ingestion.min_article_length_chars:
                result["body_text"] = extracted_text.strip()
                result["word_count"] = len(result["body_text"].split())
                if metadata:
                    result["title"] = metadata.title or ""
                    result["author"] = metadata.author
                    result["published_raw"] = metadata.date
                    result["language"] = metadata.language or "en"
                
                # Also generate markdown version
                md = trafilatura.extract(html, url=url, output_format="markdown")
                result["clean_markdown"] = md or result["body_text"]
                return result
        except Exception as e:
            logger.debug(f"Trafilatura failed or had low yield: {e}, falling back to BeautifulSoup.")

        # 2. Fallback via BeautifulSoup
        return self._extract_soup_fallback(html, url, result)

    def _extract_soup_fallback(self, html: str, url: str, base_result: Dict[str, Any]) -> Dict[str, Any]:
        """Heuristic fallback using BeautifulSoup to extract article body."""
        try:
            soup = BeautifulSoup(html, "lxml")
            
            # Remove scripts, styles, navigations
            for tag in soup(["script", "style", "nav", "footer", "header", "aside", "form", "svg"]):
                tag.decompose()

            # Title
            title = ""
            if soup.title and soup.title.string:
                title = soup.title.string.strip()
            elif soup.find("h1"):
                title = soup.find("h1").get_text().strip()

            # Author meta
            author = None
            author_tag = soup.find("meta", attrs={"name": ["author", "byl", "article:author"]})
            if author_tag and author_tag.get("content"):
                author = author_tag["content"].strip()

            # Date meta
            pub_date = None
            date_tag = soup.find("meta", attrs={"property": ["article:published_time", "og:published_time"]})
            if not date_tag:
                date_tag = soup.find("meta", attrs={"name": ["publishdate", "date", "pubdate"]})
            if date_tag and date_tag.get("content"):
                pub_date = date_tag["content"].strip()

            # Find main content container
            main_content = soup.find("article") or soup.find("main") or soup.find("div", class_=lambda c: c and any(x in c.lower() for x in ["article", "story", "content", "body"]))
            
            if not main_content:
                main_content = soup.body

            paragraphs = []
            if main_content:
                for p in main_content.find_all("p"):
                    text = p.get_text().strip()
                    if len(text) > 25:
                        paragraphs.append(text)

            body_text = "\n\n".join(paragraphs)

            base_result.update({
                "title": title or base_result.get("title", ""),
                "author": author or base_result.get("author"),
                "published_raw": pub_date or base_result.get("published_raw"),
                "body_text": body_text,
                "clean_markdown": body_text,
                "word_count": len(body_text.split()),
                "extraction_method": "soup_fallback"
            })
        except Exception as e:
            logger.error(f"Soup fallback failed: {e}")

        return base_result

    async def extract_url(self, url: str) -> Dict[str, Any]:
        """Fetch and extract full text from a live URL asynchronously, resolving Google redirects."""
        real_url = self.resolve_real_url(url)
        html = await self.fetch_html(real_url)
        result = self.extract_from_html(html or "", url=real_url)
        result["resolved_url"] = real_url
        if real_url != url and (not result.get("domain") or result.get("domain") == "news.google.com"):
            result["domain"] = urlparse(real_url).netloc
        return result

    def extract_url_sync(self, url: str) -> Dict[str, Any]:
        """Fetch and extract full text from a live URL synchronously, resolving Google redirects."""
        real_url = self.resolve_real_url(url)
        html = self.fetch_html_sync(real_url)
        result = self.extract_from_html(html or "", url=real_url)
        result["resolved_url"] = real_url
        if real_url != url and (not result.get("domain") or result.get("domain") == "news.google.com"):
            result["domain"] = urlparse(real_url).netloc
        return result
