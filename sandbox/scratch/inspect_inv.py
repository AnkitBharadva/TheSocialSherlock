import httpx
from collections import Counter

r = httpx.get('http://localhost:8000/api/investigate/89f5efb4-c804-4b85-b525-bf194705d5d3', timeout=60.0)
d = r.json().get('dossier', {})
news = d.get('news_articles', [])
posts = d.get('social_posts', [])
print(f"Total News Articles: {len(news)}")
print(f"Total Social Posts: {len(posts)}")
print("Platform distribution:", Counter(p.get('platform') for p in posts))
print("\nSample posts:")
for p in posts:
    print(f"- [{p.get('platform')}] @{p.get('author_handle')}: {p.get('content_text', '')[:100]}...")
