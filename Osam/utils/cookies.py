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
