import os
import sys
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scrapers.instagram import InstagramScraper

COOKIE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cookies", "instagram")

def test_scraper_with_cookie(cookie_path):
    cookie_name = os.path.basename(cookie_path)
    print(f"\n=======================================================")
    print(f"Testing InstagramScraper with: {cookie_name}")
    print(f"=======================================================")
    
    scraper = InstagramScraper(
        cookies_file=cookie_path,
        max_posts=2,
        max_comments=2,
        download_media=False,
        output_dir="./scratch/test_output"
    )
    
    try:
        # Test scraping a public profile (e.g. 'instagram')
        data = scraper.scrape_profile("instagram")
        profile = data.get("profile")
        posts = data.get("posts", [])
        
        if profile and hasattr(profile, "identity"):
            username = profile.identity.username
            followers = profile.bio_stats.followers_count if hasattr(profile, "bio_stats") else "N/A"
            posts_count = len(posts)
            print(f"[+] SUCCESS! Profile scraped: @{username}")
            print(f"[+] Followers: {followers}")
            print(f"[+] Posts retrieved: {posts_count}")
            return {"file": cookie_name, "healthy": True, "details": f"Successfully scraped @{username} ({posts_count} posts)"}
        else:
            print(f"[-] Scrape returned no profile object.")
            return {"file": cookie_name, "healthy": False, "details": "Profile object empty"}
            
    except Exception as e:
        print(f"[-] Scraper failed with exception: {e}")
        return {"file": cookie_name, "healthy": False, "details": str(e)}

def main():
    cookie_files = sorted([
        os.path.join(COOKIE_DIR, f) 
        for f in os.listdir(COOKIE_DIR) 
        if f.endswith(".txt")
    ])
    
    results = []
    for f in cookie_files:
        res = test_scraper_with_cookie(f)
        results.append(res)
        time.sleep(2)
        
    print("\n" + "="*70)
    print("       END-TO-END INSTAGRAM SCRAPER HEALTH CHECK RESULTS")
    print("="*70)
    for r in results:
        status = "HEALTHY (ACTIVE & FUNCTIONAL)" if r["healthy"] else "FAILED / UNHEALTHY"
        print(f"Cookie: {r['file']:15} | Status: {status:30} | {r['details']}")
    print("="*70)

if __name__ == "__main__":
    main()
