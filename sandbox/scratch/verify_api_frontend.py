import httpx

url = "http://localhost:8000/api/investigate/vault/records?table=social_posts&platform=x&search=narendramodi&page_size=10"
r = httpx.get(url, timeout=20.0)
print("X API Response Status:", r.status_code)
data = r.json()
print("Total X records found for '@narendramodi':", data.get("total"))
for r in data.get("records", [])[:4]:
    metrics = r.get("current_metrics") or {}
    clean_snip = (r.get("content_text") or "").encode('ascii', 'replace').decode()[:90]
    print(f" - [{r.get('platform')}] {r.get('author_handle')}: {clean_snip} (Target: {metrics.get('is_target_profile_post')})")
