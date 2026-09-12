import asyncio
import sys
import os
sys.path.insert(0, os.path.abspath("."))
from app.scrapers.social.authenticated_fleet import InstagramAuthenticatedScraper

async def test():
    scraper = InstagramAuthenticatedScraper()
    user_data = await scraper.get_user_profile("narendramodi")
    if user_data:
        print("Successfully fetched user profile for narendramodi!")
        print("Full name:", user_data.get("full_name"))
        print("Bio:", user_data.get("biography"))
        print("Followers:", user_data.get("edge_followed_by", {}).get("count"))
        timeline = user_data.get("edge_owner_to_timeline_media", {}).get("edges", [])
        print(f"Latest timeline posts count: {len(timeline)}")
        for edge in timeline[:3]:
            node = edge.get("node", {})
            caption = node.get("edge_media_to_caption", {}).get("edges", [])
            cap_text = caption[0].get("node", {}).get("text", "") if caption else ""
            print(f" - Post shortcode: {node.get('shortcode')}, Likes: {node.get('edge_liked_by', {}).get('count')}")
            print(f"   Caption: {cap_text[:80]}...")
    else:
        print("Failed to fetch profile via session or no session available")

if __name__ == "__main__":
    asyncio.run(test())
