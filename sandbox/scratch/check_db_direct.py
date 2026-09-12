import asyncio
import sys
import os
sys.path.insert(0, os.path.abspath("."))
from sqlalchemy import select
from app.db.database import AsyncSessionLocal
from app.db.models_vault import Investigation, SocialPost, NewsArticle

async def check():
    inv_id = "f38aac09-a1a9-4874-bb00-5e8541be892c"
    async with AsyncSessionLocal() as session:
        res = await session.execute(select(Investigation).where(Investigation.id == inv_id))
        inv = res.scalars().first()
        if not inv:
            print("Investigation not found")
            return
        print(f"Investigation: {inv.raw_query}, Status: {inv.status}, last_scraped: {inv.last_scraped_at}")
        
        posts_res = await session.execute(select(SocialPost).where(SocialPost.investigation_id == inv_id))
        posts = posts_res.scalars().all()
        print(f"SocialPosts in DB for this inv: {len(posts)}")
        for p in posts:
            print("  *", p.platform, p.author_handle, (p.content_text or '')[:80])
        
        articles_res = await session.execute(select(NewsArticle).where(NewsArticle.investigation_id == inv_id))
        articles = articles_res.scalars().all()
        print(f"NewsArticles in DB for this inv: {len(articles)}")

if __name__ == "__main__":
    asyncio.run(check())
