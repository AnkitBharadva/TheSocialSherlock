import httpx
import xml.etree.ElementTree as ET
import urllib.parse
from bs4 import BeautifulSoup

def test_google_rss(query):
    url = f"https://news.google.com/rss/search?q={urllib.parse.quote(query)}&hl=en-IN&gl=IN&ceid=IN:en"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    r = httpx.get(url, headers=headers, timeout=10.0)
    root = ET.fromstring(r.text)
    items = []
    for it in root.findall(".//item"):
        items.append({
            "title": it.findtext("title", ""),
            "link": it.findtext("link", ""),
            "pubDate": it.findtext("pubDate", ""),
            "source": it.findtext("source", "")
        })
    return items

queries = [
    '"shahzad bhatti"',
    '"abid jutt"',
    'site:x.com "shahzad bhatti"',
    'site:t.me "shahzad bhatti"',
    'site:instagram.com "shahzad bhatti"',
    'site:reddit.com "shahzad bhatti"',
]

for q in queries:
    res = test_google_rss(q)
    print(f"\n--- Query: {q} ({len(res)} results) ---")
    for r in res[:4]:
        print(f"  [{r['source']}] {r['title']}")
        print(f"   Link: {r['link'][:70]}...")
