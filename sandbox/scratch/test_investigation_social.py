import asyncio
import sys
sys.stdout.reconfigure(encoding='utf-8')

from app.services.dispatcher import expand_query
from app.scrapers.social.social_engine import social_engine
from app.scrapers.news.news_engine import news_engine
from app.scrapers.dork.dork_engine import dork_engine

async def test_investigation():
    query = "abid jutt connection with shahzad bhatti"
    print(f"=== TESTING INVESTIGATION QUERY: '{query}' ===")
    
    # 1. Expand query
    print("\n--- 1. Expanding query via dispatcher ---")
    matrix = await expand_query(query)
    print(f"Summary: {matrix.get('summary')}")
    print(f"News queries: {matrix.get('news_queries')}")
    print(f"Reddit subreddits: {matrix.get('reddit_subreddits')}")
    print(f"Reddit queries: {matrix.get('reddit_queries')}")
    print(f"X hashtags: {matrix.get('x_hashtags')}")
    print(f"Dork queries: {matrix.get('dork_queries')}")
    
    # 2. Social scraping
    print("\n--- 2. Scraping Social Media Fleet ---")
    subreddits = matrix.get("reddit_subreddits", [])
    reddit_queries = matrix.get("reddit_queries", [query])
    
    # Check significant words logic from investigate.py
    for ent in matrix.get("key_entities", []):
        ename = ent.get("name", "").strip()
        if ename and len(ename) > 2 and ename not in reddit_queries:
            reddit_queries.append(ename)
            
    print(f"Final queries sent to social fleet: {reddit_queries}")
    
    posts = await social_engine.ingest_social_fleet(
        subreddits=subreddits,
        reddit_queries=reddit_queries,
        max_posts_per_source=5,
    )
    print(f"\nTotal social posts collected: {len(posts)}")
    for p in posts:
        print(f"  [{p.get('platform').upper()}] @{p.get('author_handle')}: {p.get('content_text', '')[:100]}... (URL: {p.get('post_url')})")

if __name__ == "__main__":
    asyncio.run(test_investigation())
