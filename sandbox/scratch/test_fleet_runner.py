import asyncio
import sys
sys.stdout.reconfigure(encoding='utf-8')
from app.scrapers.social.social_engine import social_engine

async def main():
    query = "abid jutt connection with shahzad bhatti"
    print(f"Testing social fleet for query: '{query}'")
    posts = await social_engine.ingest_social_fleet(
        raw_query=query,
        max_posts_per_source=3
    )
    print(f"\nTotal ingested posts: {len(posts)}")
    by_plat = {}
    for p in posts:
        by_plat.setdefault(p["platform"], []).append(p)
        
    for plat, plist in by_plat.items():
        print(f"\n--- Platform [{plat.upper()}] ({len(plist)} posts) ---")
        for p in plist:
            clean_txt = p["content_text"].replace("\n", " ")[:110]
            print(f"  * {p['author_handle']} | {clean_txt}...")

if __name__ == "__main__":
    asyncio.run(main())
