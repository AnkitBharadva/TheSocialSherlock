import os
import sys
import glob
import json

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scrapers.instagram import InstagramScraper
from scrapling.engines._browsers._controllers import DynamicSession
from utils.storage import save_post_isolated

# Use valid cookie file jaman.txt
cookies_file = "cookies/instagram/jaman.txt"

scraper = InstagramScraper(
    cookies_file=cookies_file,
    max_posts=1,
    max_comments=999999,  # unlimited comments
    download_media=False,
    output_dir="./data"
)

kwargs = scraper.get_fetcher_kwargs()

with DynamicSession(**kwargs) as session:
    page = session.context.pages[0] if session.context.pages else session.context.new_page()
    post_obj = scraper.scrape_post("namaskarprasad", "CsJPIAoylaB", page)
    
    if post_obj:
        post_dir = save_post_isolated("instagram", "namaskarprasad", post_obj, "./data")
        print(f"\nSaved post and comments to: {post_dir}")
        print(f"Total Comments in Post object: {len(post_obj.comments)}")
        
        # Verify saved comments.json
        comments_json_path = os.path.join(post_dir, "comments.json")
        with open(comments_json_path, "r", encoding="utf-8") as f:
            saved_comments = json.load(f)
        print(f"Total Comments saved in comments.json: {len(saved_comments)}")
        if saved_comments:
            print("First saved comment text:", repr(saved_comments[0].get("text")[:60]))
