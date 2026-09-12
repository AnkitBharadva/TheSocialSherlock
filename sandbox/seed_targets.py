"""
Seed Targets — Populates the database with India/Pakistan news sources.
Run inside the container: python seed_targets.py
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.db.database import AsyncSessionLocal, init_db
from app.db.schemas import Target, PlatformType
from sqlalchemy import select


NEWS_SOURCES = [
    {"url": "https://timesofindia.indiatimes.com/", "label": "Times of India", "platform": "web"},
    {"url": "https://indianexpress.com/", "label": "Indian Express", "platform": "web"},
    {"url": "https://www.hindustantimes.com/", "label": "Hindustan Times", "platform": "web"},
    {"url": "https://www.thehindu.com/", "label": "The Hindu", "platform": "web"},
    {"url": "https://www.livemint.com/", "label": "Live Mint", "platform": "web"},
    {"url": "https://www.ndtv.com/", "label": "NDTV", "platform": "web"},
    {"url": "https://www.indiatoday.in/", "label": "India Today", "platform": "web"},
    {"url": "https://www.firstpost.com/", "label": "Firstpost", "platform": "web"},
    {"url": "https://www.dawn.com/", "label": "Dawn (Pakistan)", "platform": "web"},
    {"url": "https://dailytimes.com.pk/", "label": "Daily Times Pakistan", "platform": "web"},
    {"url": "https://tribune.com.pk/pakistan", "label": "Express Tribune Pakistan", "platform": "web"},
    {"url": "https://jang.com.pk/", "label": "Jang News (Urdu)", "platform": "web"},
    {"url": "https://www.brecorder.com/", "label": "Business Recorder Pakistan", "platform": "web"},
    {"url": "https://www.urdupoint.com/", "label": "UrduPoint (Urdu)", "platform": "web"},
]


async def seed():
    """Insert news targets if they don't already exist."""
    await init_db()

    async with AsyncSessionLocal() as session:
        async with session.begin():
            inserted = 0
            skipped = 0

            for src in NEWS_SOURCES:
                # Check if URL already exists
                existing = await session.execute(
                    select(Target).where(Target.url == src["url"])
                )
                if existing.scalar_one_or_none():
                    print(f"  ⏭️  Already exists: {src['label']}")
                    skipped += 1
                    continue

                target = Target(
                    url=src["url"],
                    platform=PlatformType.WEB,
                    label=src["label"],
                    is_active=True,
                    schedule_cron="0 * * * *",  # Every hour
                )
                session.add(target)
                print(f"  ✅ Added: {src['label']} — {src['url']}")
                inserted += 1

            await session.commit()

    print(f"\n{'='*50}")
    print(f"  Seeding complete: {inserted} added, {skipped} skipped")
    print(f"{'='*50}")


if __name__ == "__main__":
    asyncio.run(seed())
