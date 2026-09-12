import httpx

with httpx.Client(timeout=30.0) as client:
    v = client.get("http://localhost:8000/api/investigate/vault/records?table=social_posts&search=modi&limit=50")
    items = v.json().get("items", [])
    print(f"Total Social Posts in DB matching 'modi': {len(items)}")
    for it in items:
        metrics = it.get("current_metrics") or {}
        is_target = metrics.get("post_type") == "target_account" or metrics.get("is_target_profile_post")
        tag = "[TARGET PROFILE]" if is_target else "[COMMUNITY]"
        author = it.get("author_handle") or "unknown"
        plat = it.get("platform")
        snippet = (it.get("content_text") or "").encode('ascii', 'replace').decode()[:85]
        print(f"  * {tag} [{plat}] {author}: {snippet}...")
