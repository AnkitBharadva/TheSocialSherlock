import asyncio
import re
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
import httpx
from bs4 import BeautifulSoup

def extract_entities_from_query(raw_query: str) -> list[str]:
    """
    Extract meaningful multi-word entity search terms from a natural language query.
    e.g. 'abid jutt connection with shahzad bhatti' -> ['shahzad bhatti', 'abid jutt']
    """
    cleaned = raw_query.strip()
    
    # Split on common relational connector phrases
    split_pattern = re.compile(
        r'\b(?:connection\s+(?:with|between)|nexus\s+(?:between|with)|relationship\s+(?:with|between)|'
        r'relations\s+(?:with|between)|links?\s+(?:with|to)|meeting\s+with|associated\s+with|'
        r'versus|vs\.?|against|and|with)\b',
        re.IGNORECASE
    )
    segments = [s.strip() for s in split_pattern.split(cleaned) if s.strip()]
    
    entities = []
    for seg in segments:
        # Clean punctuation
        seg_clean = re.sub(r'^[^\w]+|[^\w]+$', '', seg)
        if len(seg_clean.split()) >= 1 and len(seg_clean) > 3:
            entities.append(seg_clean)
            
    # Also chunk into 2-word sliding pairs if segments are few
    words = [w for w in re.findall(r'\b[a-zA-Z0-9]{3,}\b', cleaned) if w.lower() not in {
        'connection', 'between', 'relationship', 'relations', 'nexus', 'with', 'from', 'about', 'news', 'update'
    }]
    if len(words) >= 2:
        for i in range(len(words) - 1):
            pair = f"{words[i]} {words[i+1]}"
            if pair not in entities and not any(pair in e for e in entities):
                entities.append(pair)
                
    if not entities:
        entities = [cleaned]
        
    return list(dict.fromkeys(entities))

def search_google_news_rss(query: str, max_results: int = 10) -> list[dict]:
    url = f"https://news.google.com/rss/search?q={urllib.parse.quote(query)}&hl=en-IN&gl=IN&ceid=IN:en"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    try:
        r = httpx.get(url, headers=headers, timeout=8.0)
        if r.status_code != 200:
            return []
        root = ET.fromstring(r.text)
        items = []
        for it in root.findall(".//item")[:max_results]:
            title = it.findtext("title", "")
            link = it.findtext("link", "")
            pubDate = it.findtext("pubDate", "")
            source = it.findtext("source", "")
            desc = it.findtext("description", "")
            clean_desc = BeautifulSoup(desc, "html.parser").get_text(strip=True) if desc else ""
            if title and link:
                items.append({
                    "title": title,
                    "link": link,
                    "pubDate": pubDate,
                    "source": source,
                    "snippet": clean_desc
                })
        return items
    except Exception as e:
        print(f"Error querying Google News RSS: {e}")
        return []

import sys
sys.stdout.reconfigure(encoding='utf-8')

async def test():
    query = "abid jutt connection with shahzad bhatti"
    print(f"Original Query: {query}")
    entities = extract_entities_from_query(query)
    print(f"Extracted Entities: {entities}")
    
    # 1. Test X (Twitter) via targeted dorks
    print("\n=== X (TWITTER) SEARCH ===")
    for ent in entities:
        dork = f'site:x.com "{ent}"'
        res = search_google_news_rss(dork, max_results=3)
        print(f"Dork '{dork}': {len(res)} results")
        for r in res:
            print(f"  [@X] {r['title']}")
            
    # 2. Test Instagram via targeted dorks
    print("\n=== INSTAGRAM SEARCH ===")
    for ent in entities:
        dork = f'site:instagram.com "{ent}"'
        res = search_google_news_rss(dork, max_results=3)
        print(f"Dork '{dork}': {len(res)} results")
        for r in res:
            print(f"  [@IG] {r['title']}")

    # 3. Test Telegram via targeted dorks & channel crawling
    print("\n=== TELEGRAM SEARCH ===")
    tg_queries = [
        'site:t.me "shahzad bhatti"',
        'site:t.me "abid jutt"',
        '"shahzad bhatti" telegram',
        '"abid jutt" telegram',
    ]
    for dork in tg_queries:
        res = search_google_news_rss(dork, max_results=3)
        print(f"Dork '{dork}': {len(res)} results")
        for r in res:
            print(f"  [@TG] {r['title']} | Link: {r['link'][:80]}")

if __name__ == "__main__":
    asyncio.run(test())
