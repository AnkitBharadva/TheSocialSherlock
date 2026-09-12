import asyncio
import sys
sys.stdout.reconfigure(encoding='utf-8')

from app.scrapers.dork.dork_engine import dork_engine

async def test():
    queries = [
        'site:t.me/s/ "shahzad bhatti"',
        'site:t.me/s/ shahzad bhatti',
        'site:t.me/s/ "abid jutt"',
        'site:x.com "shahzad bhatti"',
        'site:twitter.com "shahzad bhatti"',
        'site:reddit.com "shahzad bhatti"',
        'site:instagram.com "shahzad bhatti"'
    ]
    for q in queries:
        print(f"\n--- Testing Dork: {q} ---")
        try:
            results = await dork_engine.execute_dork(q, max_results=3)
            print(f"Found {len(results)} results:")
            for r in results:
                print(f"  Title: {r.get('title')}")
                print(f"  URL: {r.get('url')}")
                print(f"  Snippet: {r.get('snippet', '')[:120]}...")
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(test())
