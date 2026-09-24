import os
import re

def parse_netscape_cookies(file_path: str) -> list[dict]:
    """Parse Netscape/Mozilla format cookies.txt into Playwright-compatible cookie dictionaries."""
    cookies = []
    if not os.path.exists(file_path):
        return cookies
        
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.rstrip("\r\n")
            # Skip empty lines and comments, but preserve #HttpOnly_ prefixed cookies
            if not line or (line.startswith("#") and not line.startswith("#HttpOnly_")):
                continue
                
            is_httponly = False
            if line.startswith("#HttpOnly_"):
                line = line[len("#HttpOnly_"):]
                is_httponly = True
                
            parts = line.split("\t", 6)
            if len(parts) == 7:
                domain = parts[0].strip()
                # Strip protocol prefixes and port numbers
                domain = re.sub(r"^https?://", "", domain)
                if ":" in domain:
                    domain = domain.split(":")[0]
                    
                path = parts[2].strip() or "/"
                secure = parts[3].strip().upper() == "TRUE"
                
                try:
                    expires = float(parts[4])
                    if expires > 1e11:
                        expires = expires / 1000.0
                except (ValueError, TypeError):
                    expires = -1.0
                    
                name = parts[5].strip()
                value = parts[6].rstrip("\r\n")
                
                if not name:
                    continue
                
                cookie_dict = {
                    "name": name,
                    "value": value,
                    "domain": domain,
                    "path": path,
                    "secure": secure,
                    "httpOnly": is_httponly,
                    "sameSite": "None" if secure else "Lax"
                }
                
                if expires > 0:
                    cookie_dict["expires"] = expires
                    
                cookies.append(cookie_dict)
                
    return cookies


def parse_session_file(file_path: str) -> list[dict]:
    """Parse Netscape format .txt or Playwright storage_state .json into cookie dictionaries."""
    if not file_path or not os.path.exists(file_path):
        return []
    if file_path.lower().endswith(".json"):
        try:
            import json
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and "cookies" in data and isinstance(data["cookies"], list):
                return data["cookies"]
            elif isinstance(data, list):
                return data
        except Exception:
            return []
    return parse_netscape_cookies(file_path)


def cleanup_session_dir(session_dir: str) -> None:
    """Ensure the user data directory is clean before launching Chromium.
    1. Terminate any orphaned ms-playwright processes bound to this session_dir.
    2. Remove any stale lock files (lockfile, SingletonLock, SingletonCookie, SingletonSocket).
    """
    if not session_dir or not os.path.exists(session_dir):
        return

    abs_session = os.path.abspath(session_dir).lower()

    # 1. Terminate orphaned playwright browser processes bound to this session dir
    try:
        import psutil
        for proc in psutil.process_iter(["pid", "name", "exe", "cmdline"]):
            try:
                cmdline = proc.info.get("cmdline") or []
                cmd_str = " ".join(cmdline).lower()
                exe = (proc.info.get("exe") or "").lower()
                if ("ms-playwright" in exe or "ms-playwright" in cmd_str) and abs_session in cmd_str:
                    proc.kill()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
    except Exception:
        pass

    # 2. Remove stale lock files
    lock_files = ["lockfile", "SingletonLock", "SingletonCookie", "SingletonSocket"]
    for lf in lock_files:
        lock_path = os.path.join(session_dir, lf)
        if os.path.exists(lock_path):
            try:
                os.remove(lock_path)
            except Exception:
                pass
