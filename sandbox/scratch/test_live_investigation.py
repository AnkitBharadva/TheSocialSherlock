import asyncio
import time
import httpx

async def run_investigation():
    query = "abid jutt connection with shahzad bhatti"
    print(f"Triggering live investigation for: '{query}'")
    
    async with httpx.AsyncClient(timeout=120.0) as client:
        # Trigger investigation with force_refresh
        res = await client.post(
            "http://localhost:8000/api/investigate/",
            json={"query": query, "force_refresh": True}
        )
        print("Dispatch response:", res.status_code, res.json())
        data = res.json()
        inv_id = data.get("investigation_id")
        if not inv_id:
            print("Failed to obtain investigation ID")
            return
            
        print(f"Investigation ID: {inv_id}. Polling for completion...")
        for i in range(40):
            await asyncio.sleep(2)
            check = await client.get(f"http://localhost:8000/api/investigate/{inv_id}")
            st = check.json().get("status")
            print(f"  [{i*2}s] Status: {st}")
            if st in ("COMPLETED", "FAILED", "CACHED"):
                if st == "COMPLETED":
                    dossier = check.json().get("dossier", {})
                    posts = dossier.get("social_posts", [])
                    news = dossier.get("news_articles", [])
                    brief = dossier.get("executive_brief", {})
                    print(f"\n[SUCCESS] Completed! Ingested {len(news)} news articles and {len(posts)} social posts.")
                    print("\nSocial Posts by platform:")
                    for p in posts:
                        print(f"  * [{p.get('platform')}] @{p.get('author_handle')}: {p.get('content_text', '')[:90]}...")
                break

if __name__ == "__main__":
    asyncio.run(run_investigation())
