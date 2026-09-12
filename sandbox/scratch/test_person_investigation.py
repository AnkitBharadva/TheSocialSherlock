import asyncio
import httpx

async def test_person_investigation():
    query = "Narendra Modi"
    print(f"Triggering investigation for person target: '{query}'")
    
    async with httpx.AsyncClient(timeout=120.0) as client:
        res = await client.post(
            "http://localhost:8000/api/investigate/",
            json={"query": query, "force_refresh": True}
        )
        print("Dispatch response:", res.status_code, res.json())
        inv_id = res.json().get("investigation_id")
        if not inv_id:
            print("Failed to dispatch investigation")
            return
            
        print(f"Polling investigation ID {inv_id}...")
        for i in range(70):
            await asyncio.sleep(2)
            check = await client.get(f"http://localhost:8000/api/investigate/{inv_id}")
            st = check.json().get("status")
            print(f"  [{i*2}s] Status: {st}")
            if st in ("COMPLETED", "FAILED"):
                break
                
        # Now query the vault records directly to inspect saved social posts
        v_res = await client.get(
            f"http://localhost:8000/api/investigate/vault/records?table=social_posts&investigation_id={inv_id}&limit=25"
        )
        data = v_res.json()
        items = data.get("items", [])
        print(f"\n[VAULT DB RESULT] Total Social Posts saved in PostgreSQL for '{query}': {len(items)}")
        target_posts = [p for p in items if p.get("current_metrics", {}).get("post_type") == "target_account" or p.get("current_metrics", {}).get("is_target_profile_post")]
        print(f"Direct Target Account Posts: {len(target_posts)}")
        for p in items[:8]:
            is_target = p.get("current_metrics", {}).get("post_type") == "target_account" or p.get("current_metrics", {}).get("is_target_profile_post")
            tag = "[TARGET ACCOUNT]" if is_target else "[COMMUNITY]"
            print(f"  * {tag} [{p.get('platform')}] @{p.get('author_handle')}: {p.get('content_text', '')[:80]}...")

if __name__ == "__main__":
    asyncio.run(test_person_investigation())
