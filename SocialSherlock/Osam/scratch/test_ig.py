import os, sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json
from scrapling.fetchers import DynamicFetcher
from utils.cookies import parse_netscape_cookies
from scrapers.instagram import shortcode_to_media_id

cookies = parse_netscape_cookies('../cookies.txt')

js_test = """
async (mediaId) => {
    try {
        const res = await fetch(`/api/v1/media/${mediaId}/info/`, {
            headers: { 'x-ig-app-id': '936619743392459' }
        });
        if (res.status === 200) {
            return { status: 200, data: await res.json() };
        }
        return { status: res.status, error: await res.text() };
    } catch(e) { return { status: 500, error: e.toString() }; }
}
"""

def action(page):
    page.wait_for_timeout(4000)
    sc = 'Da-byI6Nwhc'
    media_id = shortcode_to_media_id(sc)
    print("SHORTCODE:", sc, "MEDIA ID:", media_id)
    res = page.evaluate(js_test, media_id)
    print("API STATUS:", res.get("status"))
    if res.get("status") == 200:
        items = res.get("data", {}).get("items", [])
        print("ITEMS FOUND:", len(items))
        if items:
            print("CAPTION:", items[0].get("caption", {}).get("text"))
            print("LIKE COUNT:", items[0].get("like_count"))
            print("COMMENT COUNT:", items[0].get("comment_count"))

res = DynamicFetcher.fetch('https://www.instagram.com/cockroachjantaparty/', cookies=cookies, headless=True, page_action=action)
