import urllib.parse
import httpx
import xml.etree.ElementTree as ET
import re

def test_account_scrape(handle: str, name: str):
    queries = [
        f'site:twitter.com/{handle}',
        f'site:x.com/{handle}',
        f'site:instagram.com/{handle}',
        f'site:instagram.com/p/ "{name}"',
    ]
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    }
    
    with httpx.Client(headers=headers, timeout=10.0, follow_redirects=True) as client:
        for q in queries:
            url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=en-IN&gl=IN&ceid=IN:en"
            resp = client.get(url)
            if resp.status_code == 200:
                root = ET.fromstring(resp.text)
                items = root.findall(".//item")
                print(f"\nQuery '{q}' found {len(items)} items:")
                for it in items[:3]:
                    title = it.findtext("title", "")
                    link = it.findtext("link", "")
                    # print clean title without non-ascii issues
                    clean = title.encode('ascii', 'replace').decode()
                    print(f"  * {clean}")
                    print(f"    Link: {link[:80]}...")

if __name__ == "__main__":
    test_account_scrape("narendramodi", "Narendra Modi")
