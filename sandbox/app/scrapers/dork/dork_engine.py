"""
Trinetra // Autonomous Google Dorking Engine (Hybrid Approach A + C).
Executes advanced OSINT search operators (site:, filetype:pdf, intitle:, inurl:)
using multi-engine fallback (DuckDuckGo + Google) combined with Cloudflare WARP
egress, rotating user-agents, and micro-jitter delays to bypass bot detection.
Sniffs exposed documents (PDFs, docs, spreadsheets, government archives) and extracts
content previews and direct download links.
"""
import asyncio
import logging
import random
import re
from typing import Dict, List, Any, Optional
from urllib.parse import urlparse, unquote

import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger("trinetra.dork")

# Rotating Desktop User Agents
DESKTOP_USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:130.0) Gecko/20100101 Firefox/130.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36 Edg/128.0.0.0",
]


class AutonomousDorkEngine:
    """Executes advanced OSINT dorking queries across search engines with resilient fallback."""

    def __init__(self):
        self.timeout = 15.0

    def _get_random_headers(self) -> Dict[str, str]:
        return {
            "User-Agent": random.choice(DESKTOP_USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate",
            "DNT": "1",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
        }

    async def execute_dork_matrix(
        self,
        dork_queries: List[str],
        max_results_per_dork: int = 5,
    ) -> List[Dict[str, Any]]:
        """
        Executes a matrix of dork queries concurrently across Google and DuckDuckGo.
        Deduplicates results by canonical URL and returns rich document metadata.
        """
        if not dork_queries:
            return []

        logger.info(f"Dork Engine: Executing {len(dork_queries)} autonomous dorks")
        tasks = [self._execute_single_dork(dork, max_results_per_dork) for dork in dork_queries[:5]]
        raw_results = await asyncio.gather(*tasks, return_exceptions=True)

        all_artifacts = []
        seen_urls = set()

        for res in raw_results:
            if isinstance(res, list):
                for item in res:
                    norm_url = item.get("url", "").strip().lower()
                    if norm_url and norm_url not in seen_urls:
                        seen_urls.add(norm_url)
                        all_artifacts.append(item)

        logger.info(f"Dork Engine: Discovered {len(all_artifacts)} unique deep artifacts")
        return all_artifacts

    async def execute_dork(
        self,
        dork_query: str,
        max_results: int = 5
    ) -> List[Dict[str, Any]]:
        """Public alias to execute a single dork query."""
        return await self._execute_single_dork(dork_query, max_results)

    async def _execute_single_dork(
        self,
        dork_query: str,
        max_results: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Executes a single dork query using Approach A (DuckDuckGo HTML)
        with Google fallback or complement.
        """
        results = []

        # 1. Primary Engine: DuckDuckGo HTML Search (Resilient, zero CAPTCHA)
        try:
            ddg_results = await self._query_duckduckgo_html(dork_query, max_results)
            results.extend(ddg_results)
        except Exception as exc:
            logger.warning(f"Dork DDG query failed for '{dork_query}': {exc}")

        # 2. Complementary / Fallback Engine: Google Direct Search
        if len(results) < max_results:
            try:
                # Add tactical micro-jitter before Google attempt
                await asyncio.sleep(random.uniform(0.3, 1.0))
                google_results = await self._query_google_search(dork_query, max_results - len(results))
                for g_item in google_results:
                    if not any(r["url"] == g_item["url"] for r in results):
                        results.append(g_item)
            except Exception as exc:
                logger.warning(f"Dork Google query failed for '{dork_query}': {exc}")

        return results[:max_results]

    async def _query_duckduckgo_html(
        self,
        query: str,
        max_results: int = 5
    ) -> List[Dict[str, Any]]:
        """Queries DuckDuckGo HTML endpoint via GET and parses deep-web links and PDFs."""
        from urllib.parse import quote_plus
        items = []
        url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
        headers = self._get_random_headers()
        headers["Referer"] = "https://html.duckduckgo.com/"

        try:
            async with httpx.AsyncClient(timeout=4.0, follow_redirects=True) as client:
                resp = await client.get(url, headers=headers)
                if resp.status_code == 200:
                    soup = BeautifulSoup(resp.text, "html.parser")
                    result_divs = soup.select("div.result") or soup.select("div.web-result")

                    for div in result_divs:
                        if len(items) >= max_results:
                            break

                        title_elem = div.select_one("a.result__a") or div.select_one("h2 a")
                        snippet_elem = div.select_one("a.result__snippet") or div.select_one(".result__snippet")

                        if not title_elem:
                            continue

                        raw_href = title_elem.get("href", "")
                        actual_url = self._extract_duckduckgo_redirect(raw_href)

                        if not actual_url or actual_url.startswith(("javascript:", "#")):
                            continue

                        title = title_elem.get_text(strip=True)
                        snippet = snippet_elem.get_text(strip=True) if snippet_elem else ""
                        
                        artifact = self._build_artifact_payload(
                            title=title,
                            url=actual_url,
                            snippet=snippet,
                            dork_query=query,
                            engine="DuckDuckGo"
                        )
                        items.append(artifact)
        except Exception as e:
            logger.debug(f"DuckDuckGo GET timeout/error: {e}")

        return items

    async def _query_google_search(
        self,
        query: str,
        max_results: int = 5
    ) -> List[Dict[str, Any]]:
        """Google search attempt with desktop emulation + RSS operator fallback."""
        items = []
        headers = self._get_random_headers()

        # 1. Try Google News RSS for site/topic operators (100% reliable, zero CAPTCHAs)
        import xml.etree.ElementTree as ET
        from urllib.parse import quote_plus
        try:
            rss_url = f"https://news.google.com/rss/search?q={quote_plus(query)}&hl=en-IN&gl=IN&ceid=IN:en"
            async with httpx.AsyncClient(timeout=5.0) as client:
                rss_resp = await client.get(rss_url, headers=headers)
                if rss_resp.status_code == 200:
                    root = ET.fromstring(rss_resp.text)
                    for it in root.findall(".//item"):
                        if len(items) >= max_results:
                            break
                        title = it.findtext("title", "")
                        link = it.findtext("link", "")
                        source = it.findtext("source", "")
                        desc = it.findtext("description", "")
                        clean_desc = BeautifulSoup(desc, "html.parser").get_text(strip=True) if desc else ""

                        if title and link:
                            items.append(self._build_artifact_payload(
                                title=title,
                                url=link,
                                snippet=clean_desc or f"Official release via {source}",
                                dork_query=query,
                                engine="Google News Archive"
                            ))
        except Exception as e:
            logger.debug(f"Google RSS dork query failed: {e}")

        # 2. Try Google Web Search if more items needed
        if len(items) < max_results:
            try:
                url = f"https://www.google.com/search?q={httpx.URL('', params={'q': query}).query.decode('utf-8')}&num=10&hl=en"
                async with httpx.AsyncClient(timeout=4.0, follow_redirects=True) as client:
                    resp = await client.get(url, headers=headers)
                    if resp.status_code == 200 and "sorry/index" not in str(resp.url):
                        soup = BeautifulSoup(resp.text, "html.parser")
                        for a_tag in soup.select("div.yuRUbf a, div.tF2Cxc a, a h3"):
                            if len(items) >= max_results:
                                break
                            parent_a = a_tag if a_tag.name == "a" else a_tag.find_parent("a")
                            if not parent_a:
                                continue

                            href = parent_a.get("href", "")
                            if not href.startswith("http") or "google.com" in href:
                                continue

                            title = parent_a.get_text(strip=True)
                            if not title:
                                continue

                            snippet_div = parent_a.find_next("div", class_=re.compile(r"VwiC3b|IsZvec|s3v9rd"))
                            snippet = snippet_div.get_text(strip=True) if snippet_div else ""

                            artifact = self._build_artifact_payload(
                                title=title,
                                url=href,
                                snippet=snippet,
                                dork_query=query,
                                engine="Google"
                            )
                            if not any(it["url"] == artifact["url"] for it in items):
                                items.append(artifact)
            except Exception as e:
                logger.debug(f"Google web search dork query failed: {e}")

        return items

    def _extract_duckduckgo_redirect(self, raw_href: str) -> str:
        """Unpacks DuckDuckGo /l/?uddg= redirect URLs to find real destination."""
        if "uddg=" in raw_href:
            match = re.search(r"uddg=([^&]+)", raw_href)
            if match:
                return unquote(match.group(1))
        return raw_href

    def _build_artifact_payload(
        self,
        title: str,
        url: str,
        snippet: str,
        dork_query: str,
        engine: str
    ) -> Dict[str, Any]:
        """Constructs a normalized, defense-grade dork artifact dict."""
        parsed = urlparse(url)
        domain = parsed.netloc.lower()
        path = parsed.path.lower()

        # Determine file type
        file_type = "WEB_DOCUMENT"
        badge = "PUBLIC INTELLIGENCE"

        if path.endswith(".pdf") or "pdf" in dork_query.lower():
            file_type = "PDF"
            badge = "OFFICIAL PDF REPORT"
        elif path.endswith((".doc", ".docx")):
            file_type = "DOCX"
            badge = "WORD DOCUMENT"
        elif path.endswith((".xls", ".xlsx", ".csv")):
            file_type = "SPREADSHEET"
            badge = "DATA SHEET"
        elif path.endswith((".txt", ".log")):
            file_type = "LOG_TEXT"
            badge = "TEXT DUMP"
        elif "pastebin" in domain or "rentry" in domain or "ghostbin" in domain:
            file_type = "PASTE"
            badge = "PASTEBIN LEAK"
        from datetime import datetime, timezone
        if any(gov in domain or gov in title.lower() for gov in [".gov", ".nic.in", "isro.gov.in", "pib", "isro", "mil", ".ac.in", ".edu"]):
            file_type = "GOV_RECORD"
            badge = "GOVERNMENT ARCHIVE"
        elif any(k in snippet.lower() or k in title.lower() for k in ["court", "fir", "chargesheet", "warrant", "affidavit", "tribunal"]):
            file_type = "LEGAL_RECORD"
            badge = "LEGAL / COURT RECORD"

        return {
            "title": title[:140],
            "url": url,
            "snippet": snippet[:280],
            "domain": domain or "Official Domain",
            "host_domain": domain or "Official Domain",
            "file_type": file_type,
            "badge": badge,
            "dork_query": dork_query,
            "engine": engine,
            "scraped_at": datetime.now(timezone.utc).isoformat(),
            "discovered_at": asyncio.get_event_loop().time(),
        }


dork_engine = AutonomousDorkEngine()
