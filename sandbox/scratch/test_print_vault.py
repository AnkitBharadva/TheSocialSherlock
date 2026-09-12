import httpx

url = 'http://localhost:8000/api/investigate/vault/records?table=social_posts&page_size=50'
r = httpx.get(url, timeout=30.0)
print("Status:", r.status_code)
data = r.json()
records = data.get('records', [])
print("Total records returned:", len(records))
target_items = [p for p in records if (p.get("current_metrics") or {}).get("post_type") == "target_account"]
print(f"Target profile posts found: {len(target_items)}")
for p in target_items[:8]:
    print(f" - [{p.get('platform')}] {p.get('author_handle')}: {p.get('content_text', '')[:75]}...")
