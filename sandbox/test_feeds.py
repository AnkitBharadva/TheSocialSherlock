import httpx
import feedparser

headers = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    )
}

urls = [
    ('Google News India Top', 'https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en'),
    ('Google News Tech', 'https://news.google.com/rss/headlines/section/topic/TECHNOLOGY?hl=en-IN&gl=IN&ceid=IN:en'),
    ('Google News Sports', 'https://news.google.com/rss/headlines/section/topic/SPORTS?hl=en-IN&gl=IN&ceid=IN:en'),
    ('Google Trends India', 'https://trends.google.com/trending/rss?geo=IN'),
    ('NDTV Top Stories', 'https://feeds.feedburner.com/ndtvnews-top-stories'),
]

with httpx.Client(headers=headers, timeout=10.0, follow_redirects=True) as client:
    for name, url in urls:
        try:
            resp = client.get(url)
            f = feedparser.parse(resp.content)
            print(f"=== {name}: {resp.status_code} | {len(f.entries)} entries ===")
            for e in f.entries[:3]:
                pub = e.get('published', 'no date')
                print(f"  - {e.title[:70]} ({pub[:25]})")
        except Exception as exc:
            print(f"=== {name} FAILED: {exc} ===")
