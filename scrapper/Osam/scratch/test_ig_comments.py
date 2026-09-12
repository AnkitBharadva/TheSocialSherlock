import os
import sys
import glob
import json

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scrapling.engines._browsers._controllers import DynamicSession
from utils.cookies import parse_netscape_cookies

cookies_files = glob.glob('cookies/instagram/*.txt')
cookies_file = cookies_files[0] if cookies_files else None
cookies = parse_netscape_cookies(cookies_file) if cookies_file else []

print(f"Using cookie file: {cookies_file} (loaded {len(cookies)} cookies)")

kwargs = {
    'headless': True,
    'google_search': True,
    'block_ads': True,
}
if cookies:
    kwargs['cookies'] = cookies

with DynamicSession(**kwargs) as session:
    page = session.context.new_page()
    page.goto('https://www.instagram.com/p/CsJPIAoylaB/', wait_until='domcontentloaded')
    page.wait_for_timeout(3000)
    print("Current URL:", page.url)

    # Test complete comments pagination
    all_comments = []
    cursor = None
    page_num = 1
    
    while True:
        res = page.evaluate("""
        async (args) => {
            const [mediaId, cur] = args;
            const csrfToken = document.cookie.match(/csrftoken=([^;]+)/)?.[1] || "";
            let url = `/api/v1/media/${mediaId}/comments/?can_support_threading=true`;
            if (cur) {
                url += `&min_id=${encodeURIComponent(cur)}`;
            }
            try {
                const r = await fetch(url, {
                    headers: {
                        'x-ig-app-id': '936619743392459',
                        'x-csrftoken': csrfToken,
                        'x-requested-with': 'XMLHttpRequest'
                    }
                });
                const t = await r.text();
                if (r.status === 200) {
                    return { status: 200, data: JSON.parse(t) };
                }
                return { status: r.status, error: t.slice(0, 200) };
            } catch(e) {
                return { status: 500, error: e.toString() };
            }
        }
        """, ["3101076339559126657", cursor])
        
        if res.get("status") != 200:
            print(f"Page {page_num} failed:", res)
            break
            
        data = res.get("data", {})
        cmts = data.get("comments", [])
        all_comments.extend(cmts)
        print(f"Page {page_num}: got {len(cmts)} comments (total: {len(all_comments)})")
        
        cursor = data.get("next_min_id")
        if not cursor or not cmts:
            print("No more pages.")
            break
        page_num += 1
        page.wait_for_timeout(500)
        
    print(f"\nSuccessfully fetched {len(all_comments)} comments in total!")
    if all_comments:
        print("First comment:", all_comments[0].get("user", {}).get("username"), "-", all_comments[0].get("text"))
        print("Last comment:", all_comments[-1].get("user", {}).get("username"), "-", all_comments[-1].get("text"))


    # 2. Test GraphQL query hash b301414071488c9a6d3663a767420ee9
    res2 = page.evaluate("""
    async () => {
        const csrfToken = document.cookie.match(/csrftoken=([^;]+)/)?.[1] || "";
        const variables = JSON.stringify({ shortcode: "CsJPIAoylaB", first: 20 });
        const url = `/graphql/query/?query_hash=b301414071488c9a6d3663a767420ee9&variables=${encodeURIComponent(variables)}`;
        const r = await fetch(url, {
            headers: {
                'x-ig-app-id': '936619743392459',
                'x-csrftoken': csrfToken,
                'x-requested-with': 'XMLHttpRequest'
            }
        });
        const t = await r.text();
        return { status: r.status, len: t.length, text: t.slice(0, 400) };
    }
    """)
    print("\n[2] GraphQL hash response:", res2)

    # 3. Test GraphQL doc_id queries (newer web query doc_id)
    res3 = page.evaluate("""
    async () => {
        const csrfToken = document.cookie.match(/csrftoken=([^;]+)/)?.[1] || "";
        // Instagram Comments Pagination Query doc_id
        const doc_ids = ["7488251034581519", "17991238324573420", "2538174416335198"];
        const results = [];
        for (const doc_id of doc_ids) {
            try {
                const variables = JSON.stringify({ shortcode: "CsJPIAoylaB", first: 20, fetch_comment_badge_count: false });
                const r = await fetch(`/graphql/query/?doc_id=${doc_id}&variables=${encodeURIComponent(variables)}`, {
                    headers: {
                        'x-ig-app-id': '936619743392459',
                        'x-csrftoken': csrfToken,
                        'x-requested-with': 'XMLHttpRequest'
                    }
                });
                const t = await r.text();
                results.push({ doc_id, status: r.status, len: t.length, text: t.slice(0, 200) });
            } catch(e) {
                results.push({ doc_id, error: e.toString() });
            }
        }
        return results;
    }
    """)
    print("\n[3] GraphQL doc_id responses:", json.dumps(res3, indent=2))

    # 4. Check HTML / DOM elements
    res4 = page.evaluate("""
    () => {
        // Inspect DOM structure on post page
        const scripts = Array.from(document.querySelectorAll('script')).map(s => s.innerText);
        const jsonScripts = scripts.filter(s => s.includes('comment') || s.includes('xdt_api') || s.includes('edge_media_to_parent_comment'));
        
        // Inspect article / ul / list items
        const listItems = Array.from(document.querySelectorAll('article ul li, main ul li, div[role="dialog"] ul li'));
        const extracted = [];
        for (const li of listItems) {
            const userEl = li.querySelector('h3, h2, a[role="link"]');
            const textEl = li.querySelector('span[dir="auto"], span._ap3a, div > span');
            if (userEl && textEl) {
                extracted.push({
                    user: userEl.innerText.trim(),
                    text: textEl.innerText.trim()
                });
            }
        }
        return {
            jsonScriptCount: jsonScripts.length,
            listItemCount: listItems.length,
            extractedCount: extracted.length,
            sample: extracted.slice(0, 5)
        };
    }
    """)
    print("\n[4] DOM inspection:", json.dumps(res4, indent=2))
