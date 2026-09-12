import asyncio
import sys
import os
import uuid
sys.path.insert(0, os.path.abspath("."))
from sqlalchemy import select, func
from app.db.database import AsyncSessionLocal
from app.db.models_vault import SocialPost

async def test():
    inv_id = "f38aac09-a1a9-4874-bb00-5e8541be892c"
    inv_uuid = uuid.UUID(inv_id)
    async with AsyncSessionLocal() as db:
        stmt = select(SocialPost).where(SocialPost.investigation_id == inv_uuid)
        c_stmt = select(func.count(SocialPost.id)).where(SocialPost.investigation_id == inv_uuid)
        total = (await db.execute(c_stmt)).scalar()
        rows = (await db.execute(stmt)).scalars().all()
        print(f"Total: {total}, Rows: {len(rows)}")
        for r in rows:
            print(f"Post: id={r.id}, plat={r.platform}, author={r.author_handle}, is_target={r.current_metrics.get('is_target_profile_post') if r.current_metrics else False}")

if __name__ == "__main__":
    asyncio.run(test())
