import asyncio
import os
import sys

# Ensure UTF-8 output on Windows terminal
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

sys.path.insert(0, r"E:\social_sherlock\sandbox")
import config

async def main():
    from app.services.analysis.semantic_trend_engine import global_semantic_engine
    print("[*] Starting fresh trend detection cycle with upgraded methods and sources...", flush=True)
    master_trends = await global_semantic_engine.run_trend_detection_cycle()
    print(f"\n[✓] Cycle Complete! Total Master Trends: {len(master_trends)}\n", flush=True)

    for i, t in enumerate(master_trends[:15]):
        topic = t.get("topic_name")
        cat = t.get("category")
        traj = t.get("trajectory")
        vel = t.get("velocity_per_hour")
        vir = t.get("virality_score")
        subs = t.get("sub_trends", [])
        sub_titles = [s.get("title") for s in subs[:4]]
        is_in = t.get("is_india_relevant")

        print(f"[{i+1}] {topic}", flush=True)
        print(f"    Category: {cat} | Trajectory: {traj} | Velocity: +{vel}/hr | Virality: {vir}/100 | India: {is_in}", flush=True)
        if subs:
            print(f"    Sub-trends ({len(subs)}):", flush=True)
            for st in sub_titles:
                print(f"      • {st}", flush=True)
        print("-" * 75, flush=True)

if __name__ == '__main__':
    asyncio.run(main())
