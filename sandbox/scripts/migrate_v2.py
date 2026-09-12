import asyncio
import sys
import os
from sqlalchemy import text

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from app.db.database import async_engine

async def migrate():
    print("Connecting to PostgreSQL container to migrate schema...")
    async with async_engine.begin() as conn:
        try:
            await conn.execute(text("ALTER TABLE scan_results ADD COLUMN max_depth_reached INTEGER DEFAULT 0;"))
            print("[+] Successfully added max_depth_reached column.")
        except Exception as e:
            print(f"[-] Missing/conflict adding max_depth_reached: {e}")
            
        try:
            await conn.execute(text("ALTER TABLE scan_results ADD COLUMN spider_tree JSONB;"))
            print("[+] Successfully added spider_tree JSONB column.")
        except Exception as e:
            print(f"[-] Missing/conflict adding spider_tree: {e}")
            
    print("Migration complete! You can safely restart the app.")

if __name__ == "__main__":
    asyncio.run(migrate())
