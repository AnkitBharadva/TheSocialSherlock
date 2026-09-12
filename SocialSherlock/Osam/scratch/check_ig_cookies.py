import os
import sys
import time
from datetime import datetime, timezone
import requests

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.cookies import parse_netscape_cookies
from config import USER_AGENTS, PROXY_URL

COOKIE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cookies", "instagram")

def test_cookie_file_http(cookie_path):
    filename = os.path.basename(cookie_path)
    print(f"\n==================================================")
    print(f"Testing Cookie File: {filename}")
    print(f"Path: {cookie_path}")
    print(f"==================================================")
    
    cookies = parse_netscape_cookies(cookie_path)
    if not cookies:
        print(f"[-] ERROR: No cookies parsed or file is empty!")
        return {"file": filename, "status": "EMPTY / UNPARSEABLE", "details": {}}
        
    cookie_dict = {c["name"]: c["value"] for c in cookies}
    print(f"[+] Total cookies loaded: {len(cookies)}")
    
    # Check essential keys
    essential_keys = ["sessionid", "ds_user_id", "csrftoken", "mid", "datr"]
    present_keys = [k for k in essential_keys if k in cookie_dict]
    missing_keys = [k for k in essential_keys if k not in cookie_dict]
    print(f"[+] Present essential keys: {present_keys}")
    if missing_keys:
        print(f"[!] Warning - Missing keys: {missing_keys}")
        
    # Check sessionid expiration
    for c in cookies:
        if c["name"] == "sessionid":
            exp = c.get("expires")
            if exp and exp > 0:
                exp_dt = datetime.fromtimestamp(exp, tz=timezone.utc)
                now_dt = datetime.now(timezone.utc)
                is_expired = now_dt > exp_dt
                print(f"[+] sessionid expires at: {exp_dt.isoformat()} (Expired: {is_expired})")
            else:
                print(f"[+] sessionid expiration: Not set or session cookie")
                
    ds_user_id = cookie_dict.get("ds_user_id", "Unknown")
    print(f"[+] ds_user_id: {ds_user_id}")
    
    # Test HTTP request
    headers = {
        "User-Agent": USER_AGENTS[0],
        "X-IG-App-ID": "936619743392459",
        "X-CSRFToken": cookie_dict.get("csrftoken", ""),
        "X-Requested-With": "XMLHttpRequest",
        "Referer": "https://www.instagram.com/",
        "Accept": "*/*",
        "Accept-Language": "en-US,en;q=0.9",
    }
    
    proxies = {"http": PROXY_URL, "https": PROXY_URL} if PROXY_URL else None
    session = requests.Session()
    for c in cookies:
        session.cookies.set(c["name"], c["value"], domain=c.get("domain", ".instagram.com"), path=c.get("path", "/"))
        
    results = {}
    
    # 1. Current user endpoint
    try:
        url_curr = "https://www.instagram.com/api/v1/accounts/current_user/?edit=true"
        resp = session.get(url_curr, headers=headers, proxies=proxies, timeout=15)
        print(f"\n[Endpoint 1] accounts/current_user -> HTTP {resp.status_code}")
        if resp.status_code == 200:
            try:
                data = resp.json()
                user = data.get("user", {})
                username = user.get("username", "Unknown")
                full_name = user.get("full_name", "")
                pk = user.get("pk", "")
                is_private = user.get("is_private", False)
                print(f"  -> SUCCESS! Authenticated as @{username} (Name: '{full_name}', PK: {pk}, Private: {is_private})")
                results["current_user"] = {"status": "SUCCESS", "username": username, "full_name": full_name, "pk": pk}
            except Exception as e:
                print(f"  -> HTTP 200 but JSON parse error: {e}, Text: {resp.text[:200]}")
                results["current_user"] = {"status": "JSON_ERROR", "text": resp.text[:200]}
        else:
            print(f"  -> Failed (Status: {resp.status_code}). Response snippet: {resp.text[:200]}")
            results["current_user"] = {"status": f"HTTP_{resp.status_code}", "text": resp.text[:200]}
    except Exception as e:
        print(f"  -> Request exception: {e}")
        results["current_user"] = {"status": "EXCEPTION", "error": str(e)}

    # 2. Web profile info endpoint
    try:
        url_prof = "https://www.instagram.com/api/v1/users/web_profile_info/?username=instagram"
        resp2 = session.get(url_prof, headers=headers, proxies=proxies, timeout=15)
        print(f"\n[Endpoint 2] users/web_profile_info/?username=instagram -> HTTP {resp2.status_code}")
        if resp2.status_code == 200:
            try:
                data2 = resp2.json()
                if data2 and data2.get("data", {}).get("user"):
                    print(f"  -> SUCCESS! Successfully fetched target profile data via authenticated API.")
                    results["web_profile_info"] = {"status": "SUCCESS"}
                else:
                    print(f"  -> Warning: Response didn't contain expected user data structure.")
                    results["web_profile_info"] = {"status": "UNEXPECTED_DATA", "text": resp2.text[:200]}
            except Exception as e:
                print(f"  -> JSON parse error: {e}")
                results["web_profile_info"] = {"status": "JSON_ERROR"}
        else:
            print(f"  -> Failed (Status: {resp2.status_code}). Response snippet: {resp2.text[:200]}")
            results["web_profile_info"] = {"status": f"HTTP_{resp2.status_code}", "text": resp2.text[:200]}
    except Exception as e:
        print(f"  -> Request exception: {e}")
        results["web_profile_info"] = {"status": "EXCEPTION", "error": str(e)}
        
    return {
        "file": filename,
        "ds_user_id": ds_user_id,
        "results": results
    }

def main():
    if not os.path.exists(COOKIE_DIR):
        print(f"Directory not found: {COOKIE_DIR}")
        return
        
    files = sorted([os.path.join(COOKIE_DIR, f) for f in os.listdir(COOKIE_DIR) if f.endswith(".txt")])
    print(f"Found {len(files)} Instagram cookie files: {[os.path.basename(f) for f in files]}")
    
    summary = []
    for f in files:
        res = test_cookie_file_http(f)
        summary.append(res)
        time.sleep(2)
        
    print("\n" + "="*60)
    print("FINAL INSTAGRAM COOKIE HEALTH REPORT (HTTP CHECK)")
    print("="*60)
    for item in summary:
        fname = item["file"]
        uid = item.get("ds_user_id", "N/A")
        c_user = item.get("results", {}).get("current_user", {})
        c_status = c_user.get("status", "FAILED")
        uname = c_user.get("username", "N/A")
        p_info = item.get("results", {}).get("web_profile_info", {}).get("status", "FAILED")
        
        is_healthy = (c_status == "SUCCESS" and p_info == "SUCCESS")
        health_str = "HEALTHY (VALID)" if is_healthy else "UNHEALTHY / EXPIRED"
        print(f"File: {fname:15} | UID: {uid:15} | Logged In: @{uname:15} | Status: {health_str}")

if __name__ == "__main__":
    main()
