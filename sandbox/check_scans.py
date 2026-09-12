import asyncio
from app.db.database import AsyncSessionLocal
from app.db.schemas import ScanResult, ScanStatus
from sqlalchemy import select, func

async def run():
    async with AsyncSessionLocal() as db:
        total = (await db.execute(select(func.count(ScanResult.id)))).scalar()
        completed = (await db.execute(
            select(func.count(ScanResult.id)).where(ScanResult.status == ScanStatus.COMPLETED)
        )).scalar()
        print(f"Total scans: {total}")
        print(f"Completed:   {completed}")
        print()

        res = await db.execute(
            select(
                ScanResult.source_url,
                func.max(ScanResult.completed_at).label("last_crawled"),
                func.count(ScanResult.id).label("crawl_count"),
            )
            .where(ScanResult.status == ScanStatus.COMPLETED)
            .group_by(ScanResult.source_url)
            .order_by(func.max(ScanResult.completed_at).desc())
        )
        for r in res:
            ts = r.last_crawled.strftime("%Y-%m-%d %H:%M UTC") if r.last_crawled else "never"
            print(f"[{r.crawl_count}x] {ts} | {r.source_url}")

asyncio.run(run())
