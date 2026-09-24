import asyncio
import os
import sys

BASE_DIR = r"E:\social_sherlock\sandbox"
sys.path.insert(0, BASE_DIR)
os.chdir(BASE_DIR)

from app.services.analysis.semantic_trend_engine import global_semantic_engine

async def main():
    print("=== RUNNING FRESH SWEEP WITH INDIA PIPELINE ===")
    master_trends = await global_semantic_engine.run_trend_detection_cycle()
    print(f"Total Synthesized Master Trends: {len(master_trends)}")
    
    india_trends = [t for t in master_trends if t.get("is_india_relevant") or t.get("region") == "IN"]
    print(f"\nTotal India-Specific Master Trends: {len(india_trends)} / {len(master_trends)}")
    
    print("\n" + "=" * 90)
    print(f"{'TYPE':<16} | {'VIRALITY':<8} | {'PLATFORMS':<24} | {'HEADLINE'}")
    print("=" * 90)
    
    for t in india_trends[:12]:
        sub_c = t.get("sub_trends_count", 1)
        sub_str = f"MASTER ({sub_c} ev)" if sub_c > 1 else "SINGLETON"
        vir = t.get("virality_score", 0)
        plat = str(t.get("platforms", []))[:23]
        h = (t.get("topic_name") or "").encode("ascii", "replace").decode()[:48]
        print(f"{sub_str:<16} | {vir:<8} | {plat:<24} | {h}")
        brief = (t.get("executive_summary") or "").encode("ascii", "replace").decode()
        if brief:
            print(f"   Brief: {brief[:95]}...")
        if sub_c > 1:
            for s in t.get("sub_trends", [])[:3]:
                s_plat = s.get("platform", "").upper()
                s_title = (s.get("title") or "").encode("ascii", "replace").decode()[:50]
                print(f"     -> [{s_plat}] {s_title}")
    print("=" * 90)

if __name__ == "__main__":
    asyncio.run(main())


