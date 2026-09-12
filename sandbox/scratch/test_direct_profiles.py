import asyncio
import sys
import os
sys.path.insert(0, os.path.abspath("."))
from app.scrapers.social.social_engine import social_engine

async def test():
    print("Testing scrape_person_profiles directly for 'Narendra Modi'...")
    posts = await social_engine.scrape_person_profiles(
        person_name="Narendra Modi",
        target_accounts={"x_handle": "narendramodi", "instagram_handle": "narendramodi"},
        max_posts_per_account=8
    )
    print(f"Direct profile posts returned: {len(posts)}")
    for p in posts:
        print(" -", p.get("platform"), p.get("author_handle"), (p.get("content_text") or "").encode('ascii', 'replace').decode()[:80])

if __name__ == "__main__":
    asyncio.run(test())
