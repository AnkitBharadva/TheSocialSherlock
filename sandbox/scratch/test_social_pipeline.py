import sys, asyncio
sys.stdout.reconfigure(encoding='utf-8')
from app.graph.workflow import run_pipeline

async def test():
    targets = [
        ("Telegram", "https://t.me/durov"),
        ("Twitter / X", "https://x.com/elonmusk"),
        ("Instagram", "https://www.instagram.com/instagram/"),
    ]
    for name, url in targets:
        print(f"\n=========================================", flush=True)
        print(f"Testing {name} Pipeline: {url}", flush=True)
        print(f"=========================================", flush=True)
        try:
            state = await run_pipeline(url)
            print(f"[OK] {name} completed!", flush=True)
            print(f"  Platform: {state.get('platform_type')}", flush=True)
            print(f"  Raw markdown length: {len(state.get('raw_markdown', ''))} chars", flush=True)
            print(f"  Extracted text length: {len(state.get('extracted_text', ''))} chars", flush=True)
            print(f"  Normalized title: {state.get('normalized_output', {}).get('title', 'N/A')}", flush=True)
            print(f"  Errors encountered: {len(state.get('errors', []))}", flush=True)
            if state.get('errors'):
                print(f"  Error sample: {state.get('errors')[:2]}", flush=True)
        except Exception as e:
            print(f"[FAIL] {name} raised exception: {e}", flush=True)

if __name__ == "__main__":
    asyncio.run(test())
