import httpx
import re
import urllib.parse
from bs4 import BeautifulSoup

def discover_handles(name: str):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    }
    
    # 1. Search for X handle
    query_x = f'"{name}" (site:twitter.com OR site:x.com)'
    url_x = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(query_x)}"
    
    handles = {"x": None, "instagram": None}
    
    with httpx.Client(headers=headers, timeout=10.0, follow_redirects=True) as client:
        try:
            resp = client.get(url_x)
            # Find URLs like twitter.com/username or x.com/username
            matches = re.findall(r'(?:twitter\.com|x\.com)/([a-zA-Z0-9_]{3,20})', resp.text)
            skip = {'search', 'home', 'explore', 'login', 'signup', 'intent', 'hashtag', 'i', 'tos', 'privacy', 'about'}
            valid_x = [m for m in matches if m.lower() not in skip]
            if valid_x:
                handles["x"] = valid_x[0]
        except Exception as e:
            print("DDG X error:", e)
            
        # 2. Search for Instagram handle
        query_ig = f'"{name}" site:instagram.com'
        url_ig = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(query_ig)}"
        try:
            resp = client.get(url_ig)
            matches = re.findall(r'instagram\.com/([a-zA-Z0-9_\.]{3,30})', resp.text)
            skip_ig = {'p', 'reel', 'explore', 'stories', 'accounts', 'about', 'developer', 'legal'}
            valid_ig = [m for m in matches if m.lower() not in skip_ig]
            if valid_ig:
                handles["instagram"] = valid_ig[0]
        except Exception as e:
            print("DDG IG error:", e)
            
    print(f"Discovered handles for '{name}':", handles)

if __name__ == "__main__":
    discover_handles("Narendra Modi")
    discover_handles("Elon Musk")
