import asyncio
from sqlalchemy import text
from app.db.database import AsyncSessionLocal

async def main():
    async with AsyncSessionLocal() as s:
        try:
            r = await s.execute(text("SELECT unnest(enum_range(NULL::platformtype))"))
            vals = [row[0] for row in r.fetchall()]
            print("Current platformtype enum values:", vals)
            if "twitter" not in vals:
                print("Adding 'twitter' to platformtype enum...")
                await s.execute(text("ALTER TYPE platformtype ADD VALUE IF NOT EXISTS 'twitter'"))
                await s.commit()
                print("Successfully added 'twitter' to enum!")
        except Exception as e:
            print("Enum check error:", e)

if __name__ == "__main__":
    asyncio.run(main())
