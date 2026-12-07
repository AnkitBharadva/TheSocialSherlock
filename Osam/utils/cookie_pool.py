import os
import re
import time
import queue
import threading
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Optional, Dict, List, Set, Any
from config import SESSION_DIR, COOKIE_COOLDOWN_SEC

WINDOWS_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10))
}

@dataclass
class CookieLease:
    platform: str
    cookie_path: str
    cookie_name: str
    user_data_dir: str
    leased_at: float = field(default_factory=time.time)
    last_released_at: float = 0.0
    cooldown_until: float = 0.0
    use_count: int = 0
    is_compromised: bool = False

class CookiePool:
    """
    Thread-safe Cookie Lease Manager enforcing strict 1:1 worker assignment.
    Guarantees that a single cookie file / session directory is never used
    by two concurrent browser sessions simultaneously.
    """
    
    def __init__(
        self,
        cookies_root: str = "cookies",
        session_root: str = SESSION_DIR,
        default_cooldown_sec: float = 30.0
    ):
        self.cookies_root = cookies_root
        self.session_root = session_root
        self.default_cooldown_sec = default_cooldown_sec
        self.lock = threading.RLock()
        self.cond = threading.Condition(self.lock)
        
        # Platform -> List of CookieLease objects
        self.registry: Dict[str, List[CookieLease]] = {}
        # Active locked leases: Set of cookie_path
        self.active_leases: Set[str] = set()
        
        self.discover_cookies()

    def discover_cookies(self):
        """Scans the cookies directory and registers all Netscape .txt files per platform."""
        with self.lock:
            if not os.path.exists(self.cookies_root):
                return
            for platform in ("instagram", "facebook", "x", "twitter", "telegram", "reddit"):
                plat_key = "x" if platform.lower() in ("x", "twitter") else platform.lower()
                if plat_key not in self.registry:
                    self.registry[plat_key] = []
                    
                plat_dir = os.path.join(self.cookies_root, platform)
                if os.path.isdir(plat_dir):
                    txt_files = sorted([
                        os.path.join(plat_dir, f)
                        for f in os.listdir(plat_dir)
                        if f.endswith(".txt")
                    ])
                    # Preserve existing lease states if re-discovering
                    existing_by_path = {
                        l.cookie_path: l
                        for l in self.registry.get(plat_key, [])
                    }
                    new_list = []
                    for f in txt_files:
                        if f in existing_by_path:
                            new_list.append(existing_by_path[f])
                        else:
                            c_name = os.path.splitext(os.path.basename(f))[0]
                            c_name_safe = re.sub(r'[\\/*?:"<>|]', '_', c_name).strip(" .")
                            if c_name_safe.upper() in WINDOWS_RESERVED_NAMES:
                                c_name_safe = f"_{c_name_safe}"
                            u_dir = os.path.join(self.session_root, plat_key, c_name_safe)
                            os.makedirs(u_dir, exist_ok=True)
                            new_list.append(
                                CookieLease(
                                    platform=plat_key,
                                    cookie_path=f,
                                    cookie_name=c_name,
                                    user_data_dir=u_dir
                                )
                            )
                    # Merge uniquely into platform registry
                    existing_paths = {l.cookie_path for l in self.registry[plat_key]}
                    for item in new_list:
                        if item.cookie_path not in existing_paths:
                            self.registry[plat_key].append(item)
                            existing_paths.add(item.cookie_path)

    def acquire(self, platform: str, timeout: float = 60.0) -> Optional[CookieLease]:
        """
        Exclusively acquire an available, cooled-down cookie for the platform.
        Blocks until one is ready or timeout expires.
        """
        deadline = time.time() + timeout
        plat_key = "x" if platform.lower() in ("x", "twitter") else platform.lower()
        
        with self.lock:
            while time.time() < deadline:
                now = time.time()
                candidates = self.registry.get(plat_key, [])
                for lease in candidates:
                    if lease.cookie_path not in self.active_leases:
                        # Auto-recover compromised cookies once penalty duration has elapsed
                        if lease.is_compromised and now >= lease.cooldown_until:
                            lease.is_compromised = False
                        if not lease.is_compromised and now >= lease.cooldown_until:
                            # Grant exclusive lock
                            self.active_leases.add(lease.cookie_path)
                            lease.leased_at = now
                            lease.use_count += 1
                            return lease
                
                remaining = deadline - time.time()
                if remaining <= 0:
                    break
                self.cond.wait(timeout=min(0.5, remaining))
        return None

    def release(self, lease: CookieLease, penalty_cooldown: Optional[float] = None):
        """Release a cookie lease and trigger cooldown timer."""
        with self.lock:
            if lease and lease.cookie_path in self.active_leases:
                self.active_leases.remove(lease.cookie_path)
                now = time.time()
                lease.last_released_at = now
                cd = penalty_cooldown if penalty_cooldown is not None else self.default_cooldown_sec
                lease.cooldown_until = now + cd
                self.cond.notify_all()

    def mark_compromised(self, lease: CookieLease, penalty_sec: float = 300.0):
        """Put a rate-limited or challenged cookie into extended quarantine."""
        with self.lock:
            if lease:
                lease.is_compromised = True
                self.release(lease, penalty_cooldown=penalty_sec)

    @contextmanager
    def lease_cookie(self, platform: str, timeout: float = 60.0):
        """Exception-safe context manager for acquiring and releasing cookie leases."""
        lease = self.acquire(platform, timeout=timeout)
        try:
            yield lease
        finally:
            if lease:
                self.release(lease)

    def get_status(self) -> Dict[str, Any]:
        """Return real-time snapshot of all cookie states for GUI/monitoring."""
        with self.lock:
            now = time.time()
            status = {}
            for plat, leases in self.registry.items():
                status[plat] = []
                for l in leases:
                    is_leased = l.cookie_path in self.active_leases
                    is_cooling = (now < l.cooldown_until) and not is_leased
                    rel_path = os.path.relpath(l.cookie_path, self.cookies_root).replace("\\", "/") if self.cookies_root in l.cookie_path else os.path.basename(l.cookie_path)
                    status[plat].append({
                        "name": l.cookie_name,
                        "path": rel_path,
                        "status": "in_use" if is_leased else ("cooling_down" if is_cooling else "available"),
                        "cooldown_remaining_sec": max(0, int(l.cooldown_until - now)) if is_cooling else 0,
                        "use_count": l.use_count,
                        "is_compromised": l.is_compromised
                    })
            return status

# Global singleton cookie pool
global_cookie_pool = CookiePool(default_cooldown_sec=COOKIE_COOLDOWN_SEC)
