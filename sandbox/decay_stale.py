import asyncio
import asyncpg
import sys
import os

sys.path.insert(0, r"E:\social_sherlock\sandbox")
from app.services.analysis.trend_store import _clean_pg_url
import config

async def inspect_db():
    dsn = _clean_pg_url(config.DATABASE_URL)
    conn = await asyncpg.connect(dsn)
    
    # 1. Total topics
    total = await conn.fetchval("SELECT COUNT(*) FROM trend_topics;")
    
    # 2. Count older than 24 hours
    older_24h = await conn.fetchval("SELECT COUNT(*) FROM trend_topics WHERE latest_activity_at < NOW() - INTERVAL '24 hours';")
    
    # 3. Count within last 24 hours
    within_24h = await conn.fetchval("SELECT COUNT(*) FROM trend_topics WHERE latest_activity_at >= NOW() - INTERVAL '24 hours';")
    
    print(f"Total topics in DB: {total}", flush=True)
    print(f"Topics older than 24h: {older_24h}", flush=True)
    print(f"Topics within last 24h: {within_24h}", flush=True)
    
    # Decayed older than 24h so they don't interfere
    if older_24h > 0:
        await conn.execute("""
            UPDATE trend_topics
            SET decayed_weight = 0.05,
                trajectory = 'SUBSIDING',
                virality_score = 15,
                velocity_per_hour = 0.0,
                acceleration_factor = 0.0
            WHERE latest_activity_at < NOW() - INTERVAL '24 hours';
        """)
        print(f"Decayed {older_24h} topics older than 24h to weight=0.05 and status=SUBSIDING.", flush=True)

    await conn.close()

if __name__ == '__main__':
    asyncio.run(inspect_db())
