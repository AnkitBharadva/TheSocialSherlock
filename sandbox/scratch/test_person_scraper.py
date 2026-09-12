import urllib.parse
import re
import httpx
import xml.etree.ElementTree as ET

def find_profiles(name: str):
    print(f"Finding profiles for: {name}")
    platforms = {
        "x": f'site:x.com "{name}"',
        "instagram": f'site:instagram.com "{name}"',
    }
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    }
    
    results = {}
    with httpx.Client(headers=headers, timeout=10.0, follow_redirects=True) as client:
        for plat, dork in platforms.items():
            url = f"https://news.google.com/rss/search?q={urllib.parse.quote(dork)}&hl=en-IN&gl=IN&ceid=IN:en"
            resp = client.get(url)
            if resp.status_code == 200:
                root = ET.fromstring(resp.text)
                for item in root.findall(".//item")[:5]:
                    title = item.findtext("title", "")
                    link = item.findtext("link", "")
                    desc = item.findtext("description", "")
                    print(f"[{plat}] Title: {title}")
                    print(f"[{plat}] Link: {link}")
                    print(f"[{plat}] Desc: {desc[:100]}")
                    print("-" * 30)

if __name__ == "__main__":
    find_profiles("narendra modi")
