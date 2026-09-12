import asyncio, sys
from sqlalchemy import text
from app.db.database import sync_engine

sys.stdout.reconfigure(encoding='utf-8')

print("=" * 70)
print("TRINETRA OSINT INTELLIGENCE PIPELINE - VERIFIED OUTPUT REPORT")
print("=" * 70)

with sync_engine.connect() as conn:
    rows = conn.execute(text("""
        SELECT id, platform, status, title, body_text, duration_seconds, created_at 
        FROM scan_results 
        ORDER BY created_at DESC 
        LIMIT 3
    """)).fetchall()

    for idx, r in enumerate(rows, 1):
        scan_id, platform, status, title, body, duration, created_at = r
        print(f"\n[{idx}] PLATFORM: {platform} (Status: {status})")
        print(f"    Scan ID: {scan_id}")
        print(f"    Title: {title}")
        print(f"    Duration: {duration:.2f}s | Created: {created_at}")
        print(f"    Content Length: {len(body) if body else 0} characters")
        print("    --- Extracted Content Sample ---")
        lines = (body or "").split("\n")[:12]
        for line in lines:
            print(f"    {line}")
        print("    " + "-" * 50)
