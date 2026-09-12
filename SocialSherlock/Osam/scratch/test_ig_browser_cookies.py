import os
import sys
import json
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.cookies import parse_netscape_cookies
from scrapling.fetchers import DynamicFetcher
from config import PROXY_URL, USER_AGENTS

COOKIE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cookies", "instagram")

js_check_auth = """
async () => {
    try {
        const csrfMatch = document.cookie.match(/csrftoken=([^;]+)/);
        const csrfToken = csrfMatch ? csrfMatch[1] : '';
        const dsMatch = document.cookie.match(/ds_user_id=([^;]+)/);
        const dsUserId = dsMatch ? dsMatch[1] : '';
        const sessionMatch = document.cookie.match(/sessionid=([^;]+)/);
        const hasSession = !!sessionMatch;

        const headers = {
            'x-ig-app-id': '936619743392459',
            'x-csrftoken': csrfToken,
            'x-requested-with': 'XMLHttpRequest'
        };

        // 1. Check current logged-in user
        let currentUser = null;
        let currentUserStatus = 0;
        try {
            const res = await fetch('/api/v1/accounts/current_user/?edit=true', { headers });
            currentUserStatus = res.status;
            if (res.status === 200) {
                currentUser = await res.json();
            }
        } catch (e) {
            currentUserStatus = -1;
        }

        // 2. Check profile info query
        let profileInfoStatus = 0;
        let profileInfoOk = false;
        try {
            const res2 = await fetch('/api/v1/users/web_profile_info/?username=instagram', { headers });
            profileInfoStatus = res2.status;
            if (res2.status === 200) {
                const pdata = await res2.json();
                profileInfoOk = !!(pdata && pdata.data && pdata.data.user);
            }
        } catch (e) {
            profileInfoStatus = -1;
        }

        // 3. Check page DOM indicators
        const bodyText = document.body ? document.body.innerText.slice(0, 500) : '';
        const currentUrl = window.location.href;

        return {
            currentUrl: currentUrl,
            hasSessionCookie: hasSession,
            dsUserId: dsUserId,
            csrfToken: csrfToken,
            currentUserStatus: currentUserStatus,
            currentUser: currentUser,
            profileInfoStatus: profileInfoStatus,
            profileInfoOk: profileInfoOk,
            bodySnippet: bodyText
        };
    } catch (err) {
        return { error: err.toString() };
    }
}
"""

def test_single_cookie(cookie_file):
    filename = os.path.basename(cookie_file)
    print(f"\n=======================================================")
    print(f"Testing Cookie via Browser Fetcher: {filename}")
    print(f"=======================================================")
    
    cookies = parse_netscape_cookies(cookie_file)
    if not cookies:
        print("[-] Failed to parse cookies.")
        return {"file": filename, "status": "INVALID_FILE"}
        
    eval_result = {}
    
    def page_action(page):
        page.wait_for_timeout(4000)
        nonlocal eval_result
        eval_result = page.evaluate(js_check_auth)
        
    fetcher_kwargs = {
        "headless": True,
        "google_search": False,
        "block_ads": True,
        "cookies": cookies,
        "page_action": page_action,
        "timeout": 30000
    }
    if PROXY_URL:
        fetcher_kwargs["proxy"] = PROXY_URL
        
    try:
        response = DynamicFetcher.fetch("https://www.instagram.com/", **fetcher_kwargs)
        print(f"[+] Page fetched. Final URL: {response.url}, Status: {response.status}")
        
        # Analyze evaluation result
        curr_status = eval_result.get("currentUserStatus")
        curr_user = eval_result.get("currentUser", {})
        user_info = curr_user.get("user", {}) if curr_user else {}
        uname = user_info.get("username")
        full_name = user_info.get("full_name")
        pk = user_info.get("pk")
        p_ok = eval_result.get("profileInfoOk")
        p_status = eval_result.get("profileInfoStatus")
        curr_url = eval_result.get("currentUrl", response.url)
        
        print(f"[+] In-Browser Current URL: {curr_url}")
        print(f"[+] accounts/current_user status: {curr_status}")
        if uname:
            print(f"[+] LOGGED IN AS: @{uname} (Name: {full_name}, ID: {pk})")
        else:
            print(f"[-] No logged-in username returned (Status: {curr_status})")
            
        print(f"[+] users/web_profile_info status: {p_status}, success: {p_ok}")
        
        is_healthy = False
        if curr_status == 200 and uname:
            is_healthy = True
        elif "/accounts/login" in curr_url or "challenge" in curr_url or "checkpoint" in curr_url:
            is_healthy = False
        elif p_ok:
            is_healthy = True
            
        return {
            "file": filename,
            "healthy": is_healthy,
            "username": uname,
            "user_id": pk or eval_result.get("dsUserId"),
            "url": curr_url,
            "api_user_status": curr_status,
            "api_profile_status": p_status,
            "eval_result": eval_result
        }
    except Exception as e:
        print(f"[-] Fetch exception: {e}")
        return {
            "file": filename,
            "healthy": False,
            "error": str(e)
        }

def main():
    files = sorted([os.path.join(COOKIE_DIR, f) for f in os.listdir(COOKIE_DIR) if f.endswith(".txt")])
    print(f"Found {len(files)} cookie files: {[os.path.basename(f) for f in files]}")
    
    results = []
    for f in files:
        res = test_single_cookie(f)
        results.append(res)
        time.sleep(2)
        
    print("\n" + "="*70)
    print("                INSTAGRAM COOKIES HEALTH REPORT")
    print("="*70)
    for r in results:
        fname = r.get("file", "unknown")
        healthy = r.get("healthy", False)
        uname = r.get("username") or "N/A"
        uid = r.get("user_id") or "N/A"
        status_str = "HEALTHY (ACTIVE)" if healthy else "UNHEALTHY (EXPIRED / BLOCKED)"
        print(f"File: {fname:15} | Status: {status_str:28} | User: @{uname:15} | ID: {uid}")
    print("="*70)

if __name__ == "__main__":
    main()
