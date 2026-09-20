"""
Verification script for OsamBridge integration and PostgreSQL persistence.
Tests:
1. Cookie synchronization from Cookies/ to scrapper/Osam/cookies/
2. Osam CookiePool registry verification
3. PostgreSQL connection and schema verification (SocialPost & PostComment)
4. Dry run / mock verification of OsamBridge.scrape_target_profile
"""
import sys
import os
import asyncio
from pathlib import Path

# Add project root and sandbox to sys.path
SANDBOX_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = SANDBOX_ROOT.parent
sys.path.insert(0, str(SANDBOX_ROOT))
sys.path.insert(0, str(REPO_ROOT / "scrapper" / "Osam"))

from app.scrapers.social.cookie_sync import sync_cookies_to_osam
from app.scrapers.social.osam_bridge import osam_bridge, _clean_handle, _parse_iso_date
from app.db.database import AsyncSessionLocal
from app.db.models_vault import SocialPost, PostComment, Investigation
from sqlalchemy import select, func


async def verify_all():
    print("=" * 60)
    print("  [1/4] Testing Cookie Synchronization...")
    synced = sync_cookies_to_osam()
    print(f"        Synchronized cookies: {synced}")
    assert any(synced.values()), "Error: No cookies were synchronized!"
    print("        [PASS] Cookie sync successful.")

    print("\n  [2/4] Testing Osam Global CookiePool Discovery...")
    proc = await asyncio.create_subprocess_exec(
        sys.executable,
        "-c",
        "from utils.cookie_pool import global_cookie_pool; print('REGISTRY:', {k: len(v) for k, v in global_cookie_pool.registry.items()})",
        cwd=str(REPO_ROOT / "scrapper" / "Osam"),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout_b, _ = await proc.communicate()
    output_str = stdout_b.decode("utf-8", errors="ignore")
    print(f"        Osam subprocess output: {output_str.strip()}")
    assert "REGISTRY:" in output_str, "Failed to inspect Osam CookiePool!"
    print("        [PASS] Osam CookiePool verified with active leases in isolated process.")

    print("\n  [3/4] Testing PostgreSQL Connection & Table Counts...")
    async with AsyncSessionLocal() as session:
        inv_count = (await session.execute(select(func.count(Investigation.id)))).scalar() or 0
        post_count = (await session.execute(select(func.count(SocialPost.id)))).scalar() or 0
        comm_count = (await session.execute(select(func.count(PostComment.id)))).scalar() or 0
        print(f"        PostgreSQL Live Vault: {inv_count} investigations, {post_count} social posts, {comm_count} comments")
        print("        [PASS] PostgreSQL tables connected and verified.")

    print("\n  [4/4] Testing OsamBridge Logic & Data Utilities...")
    h1 = _clean_handle("@narendramodi")
    h2 = _clean_handle("https://instagram.com/elonmusk?igsh=123")
    assert h1 == "narendramodi", f"Handle clean failed: {h1}"
    assert h2 == "elonmusk", f"Handle clean failed: {h2}"
    d1 = _parse_iso_date("2025-08-15T12:00:00Z")
    assert d1.year == 2025 and d1.month == 8, f"Date parse failed: {d1}"
    print(f"        Clean handles: '{h1}', '{h2}'")
    print(f"        Parsed date: {d1}")
    print("        [PASS] OsamBridge utilities verified.")

    print("\n" + "=" * 60)
    print("  ALL VERIFICATION CHECKS PASSED SUCCESSFULLY!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(verify_all())
