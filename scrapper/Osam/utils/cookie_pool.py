import os
import re
import sys
import time
import queue
import sqlite3
import threading
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Optional, Dict, List, Set, Any
from config import SESSION_DIR, COOKIE_COOLDOWN_SEC, OUTPUT_DIR
from utils.cookies import cleanup_session_dir

WINDOWS_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10))
}


def is_pid_alive(pid: Optional[int]) -> bool:
    """Check whether an operating system process with the given PID is actively running."""
    if not pid or pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            kernel32 = ctypes.windll.kernel32
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            h_process = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, 0, pid)
            if h_process:
                exit_code = ctypes.c_ulong()
                kernel32.GetExitCodeProcess(h_process, ctypes.byref(exit_code))
                kernel32.CloseHandle(h_process)
                STILL_ACTIVE = 259
                return exit_code.value == STILL_ACTIVE
            return False
        except Exception:
            pass
    try:
        import psutil
        return psutil.pid_exists(pid)
    except Exception:
        pass
    try:
        os.kill(pid, 0)
        return True
    except (OSError, ProcessLookupError):
        return False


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
    holder_pid: Optional[int] = None
    holder_job_id: Optional[str] = None
    holder_worker_id: Optional[int] = None


class CookiePool:
    """
    Thread-safe and Process-safe Cookie Lease Manager enforcing strict 1:1 worker assignment.
    Guarantees that a single cookie file / session directory is never used
    by two concurrent browser sessions simultaneously across threads or OS processes.
    Backed by an atomic SQLite registry (data/cookie_pool.db).
    """

    def __init__(
        self,
        cookies_root: str = "cookies",
        session_root: str = SESSION_DIR,
        default_cooldown_sec: float = 30.0,
        db_path: Optional[str] = None
    ):
        self.cookies_root = cookies_root
        self.session_root = session_root
        self.default_cooldown_sec = default_cooldown_sec
        self.db_path = db_path or os.path.join(OUTPUT_DIR, "cookie_pool.db")
        self.lock = threading.RLock()
        self.cond = threading.Condition(self.lock)

        # In-memory platform -> List of CookieLease objects (cached view)
        self.registry: Dict[str, List[CookieLease]] = {}
        # Set of cookie_path leased by this process instance
        self.active_leases: Set[str] = set()

        self._init_db()
        self.discover_cookies()

    def _get_conn(self) -> sqlite3.Connection:
        """Create a sqlite3 connection configured for WAL mode and multi-process concurrency."""
        os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)
        conn = sqlite3.connect(self.db_path, timeout=15.0, isolation_level=None)
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA busy_timeout = 5000;")
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        """Initialize the persistent SQLite cookie registry schema."""
        with self.lock:
            with self._get_conn() as conn:
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS cookie_leases (
                        cookie_path TEXT PRIMARY KEY,
                        platform TEXT NOT NULL,
                        cookie_name TEXT NOT NULL,
                        user_data_dir TEXT NOT NULL,
                        status TEXT NOT NULL DEFAULT 'available',
                        holder_pid INTEGER DEFAULT NULL,
                        holder_job_id TEXT DEFAULT NULL,
                        holder_worker_id INTEGER DEFAULT NULL,
                        leased_at REAL DEFAULT 0.0,
                        last_released_at REAL DEFAULT 0.0,
                        cooldown_until REAL DEFAULT 0.0,
                        use_count INTEGER DEFAULT 0,
                        is_compromised INTEGER DEFAULT 0,
                        last_heartbeat REAL DEFAULT 0.0
                    );
                """)
                conn.execute("CREATE INDEX IF NOT EXISTS idx_cookie_plat_status ON cookie_leases (platform, status);")
                conn.execute("CREATE INDEX IF NOT EXISTS idx_cookie_job_id ON cookie_leases (holder_job_id);")

    def _self_heal_orphans(self, conn: sqlite3.Connection):
        """Detect and reclaim leases held by dead processes (e.g. killed via taskkill or crash)."""
        now = time.time()
        cur = conn.execute("SELECT cookie_path, user_data_dir, holder_pid FROM cookie_leases WHERE status = 'in_use'")
        orphaned = []
        for row in cur.fetchall():
            pid = row["holder_pid"]
            if not is_pid_alive(pid):
                orphaned.append((row["cookie_path"], row["user_data_dir"]))

        for c_path, u_dir in orphaned:
            conn.execute("""
                UPDATE cookie_leases
                SET status = 'cooling_down',
                    holder_pid = NULL,
                    holder_job_id = NULL,
                    holder_worker_id = NULL,
                    last_released_at = ?,
                    cooldown_until = ?
                WHERE cookie_path = ?
            """, (now, now + self.default_cooldown_sec, c_path))
            try:
                cleanup_session_dir(u_dir)
            except Exception:
                pass

    def discover_cookies(self):
        """Scans the cookies directory and registers all Netscape .txt files per platform into SQLite."""
        with self.lock:
            if not os.path.exists(self.cookies_root):
                return

            with self._get_conn() as conn:
                self._self_heal_orphans(conn)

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

                        for f in txt_files:
                            norm_path = os.path.abspath(f).replace("\\", "/")
                            c_name = os.path.splitext(os.path.basename(f))[0]
                            c_name_safe = re.sub(r'[\\/*?:"<>|]', '_', c_name).strip(" .")
                            if c_name_safe.upper() in WINDOWS_RESERVED_NAMES:
                                c_name_safe = f"_{c_name_safe}"
                            u_dir = os.path.join(self.session_root, plat_key, c_name_safe)
                            os.makedirs(u_dir, exist_ok=True)

                            conn.execute("""
                                INSERT INTO cookie_leases (cookie_path, platform, cookie_name, user_data_dir, status)
                                VALUES (?, ?, ?, ?, 'available')
                                ON CONFLICT(cookie_path) DO UPDATE SET
                                    platform = excluded.platform,
                                    cookie_name = excluded.cookie_name,
                                    user_data_dir = excluded.user_data_dir
                            """, (norm_path, plat_key, c_name, u_dir))

                # Update local in-memory registry from DB
                cur = conn.execute("SELECT * FROM cookie_leases")
                db_rows = cur.fetchall()
                self.registry.clear()
                for row in db_rows:
                    plat = row["platform"]
                    if plat not in self.registry:
                        self.registry[plat] = []
                    self.registry[plat].append(CookieLease(
                        platform=plat,
                        cookie_path=row["cookie_path"],
                        cookie_name=row["cookie_name"],
                        user_data_dir=row["user_data_dir"],
                        leased_at=row["leased_at"],
                        last_released_at=row["last_released_at"],
                        cooldown_until=row["cooldown_until"],
                        use_count=row["use_count"],
                        is_compromised=bool(row["is_compromised"]),
                        holder_pid=row["holder_pid"],
                        holder_job_id=row["holder_job_id"],
                        holder_worker_id=row["holder_worker_id"]
                    ))

    def acquire(
        self,
        platform: str,
        timeout: float = 60.0,
        job_id: Optional[str] = None,
        worker_id: Optional[int] = None
    ) -> Optional[CookieLease]:
        """
        Exclusively acquire an available, cooled-down cookie for the platform across processes.
        Blocks atomically until one is ready or timeout expires.
        """
        deadline = time.time() + timeout
        plat_key = "x" if platform.lower() in ("x", "twitter") else platform.lower()
        my_pid = os.getpid()

        with self.lock:
            with self._get_conn() as conn:
                while time.time() < deadline:
                    now = time.time()
                    self._self_heal_orphans(conn)

                    # Auto-recover compromised cookies whose penalty duration has elapsed
                    conn.execute("""
                        UPDATE cookie_leases
                        SET is_compromised = 0, status = 'available'
                        WHERE platform = ? AND is_compromised = 1 AND cooldown_until <= ? AND status != 'in_use'
                    """, (plat_key, now))

                    # Find candidate cookies: available or cooled down
                    cur = conn.execute("""
                        SELECT * FROM cookie_leases
                        WHERE platform = ?
                          AND is_compromised = 0
                          AND (status = 'available' OR (status = 'cooling_down' AND cooldown_until <= ?))
                        ORDER BY last_released_at ASC, use_count ASC
                    """, (plat_key, now))
                    candidates = cur.fetchall()

                    for cand in candidates:
                        c_path = cand["cookie_path"]
                        # Atomic compare-and-swap update
                        up_cur = conn.execute("""
                            UPDATE cookie_leases
                            SET status = 'in_use',
                                holder_pid = ?,
                                holder_job_id = ?,
                                holder_worker_id = ?,
                                leased_at = ?,
                                last_heartbeat = ?,
                                use_count = use_count + 1
                            WHERE cookie_path = ? AND status != 'in_use'
                        """, (my_pid, job_id, worker_id, now, now, c_path))

                        if up_cur.rowcount == 1:
                            # Granted exclusive lock
                            self.active_leases.add(c_path)
                            return CookieLease(
                                platform=plat_key,
                                cookie_path=c_path,
                                cookie_name=cand["cookie_name"],
                                user_data_dir=cand["user_data_dir"],
                                leased_at=now,
                                last_released_at=cand["last_released_at"],
                                cooldown_until=cand["cooldown_until"],
                                use_count=cand["use_count"] + 1,
                                is_compromised=False,
                                holder_pid=my_pid,
                                holder_job_id=job_id,
                                holder_worker_id=worker_id
                            )

                    remaining = deadline - time.time()
                    if remaining <= 0:
                        break
                    time.sleep(min(0.5, max(0.1, remaining)))

        return None

    def release(self, lease: CookieLease, penalty_cooldown: Optional[float] = None):
        """Release a cookie lease and trigger cooldown timer in shared SQLite database."""
        with self.lock:
            if not lease:
                return

            c_path = os.path.abspath(lease.cookie_path).replace("\\", "/")
            if c_path in self.active_leases:
                self.active_leases.remove(c_path)

            now = time.time()
            cd = penalty_cooldown if penalty_cooldown is not None else self.default_cooldown_sec
            cooldown_target = now + cd

            with self._get_conn() as conn:
                conn.execute("""
                    UPDATE cookie_leases
                    SET status = 'cooling_down',
                        holder_pid = NULL,
                        holder_job_id = NULL,
                        holder_worker_id = NULL,
                        last_released_at = ?,
                        cooldown_until = ?
                    WHERE cookie_path = ?
                """, (now, cooldown_target, c_path))

            lease.last_released_at = now
            lease.cooldown_until = cooldown_target
            lease.holder_pid = None
            lease.holder_job_id = None
            lease.holder_worker_id = None

            self.cond.notify_all()

    def mark_compromised(self, lease: CookieLease, penalty_sec: float = 300.0):
        """Put a rate-limited or challenged cookie into extended quarantine."""
        with self.lock:
            if not lease:
                return

            lease.is_compromised = True
            c_path = os.path.abspath(lease.cookie_path).replace("\\", "/")
            now = time.time()
            cooldown_target = now + penalty_sec

            with self._get_conn() as conn:
                conn.execute("""
                    UPDATE cookie_leases
                    SET status = 'cooling_down',
                        is_compromised = 1,
                        holder_pid = NULL,
                        holder_job_id = NULL,
                        holder_worker_id = NULL,
                        last_released_at = ?,
                        cooldown_until = ?
                    WHERE cookie_path = ?
                """, (now, cooldown_target, c_path))

            if c_path in self.active_leases:
                self.active_leases.remove(c_path)

            self.cond.notify_all()

    def release_by_job(self, job_id: str) -> int:
        """Reclaim all leases held by a specific job ID (used during stop/cancellation cleanup)."""
        if not job_id:
            return 0
        now = time.time()
        with self.lock:
            with self._get_conn() as conn:
                cur = conn.execute("SELECT cookie_path, user_data_dir FROM cookie_leases WHERE holder_job_id = ?", (job_id,))
                rows = cur.fetchall()
                for row in rows:
                    c_path = row["cookie_path"]
                    if c_path in self.active_leases:
                        self.active_leases.remove(c_path)
                    try:
                        cleanup_session_dir(row["user_data_dir"])
                    except Exception:
                        pass
                conn.execute("""
                    UPDATE cookie_leases
                    SET status = 'cooling_down',
                        holder_pid = NULL,
                        holder_job_id = NULL,
                        holder_worker_id = NULL,
                        last_released_at = ?,
                        cooldown_until = ?
                    WHERE holder_job_id = ?
                """, (now, now + self.default_cooldown_sec, job_id))

            self.cond.notify_all()
            return len(rows)

    @contextmanager
    def lease_cookie(
        self,
        platform: str,
        timeout: float = 60.0,
        job_id: Optional[str] = None,
        worker_id: Optional[int] = None
    ):
        """Exception-safe context manager for acquiring and releasing cookie leases."""
        lease = self.acquire(platform, timeout=timeout, job_id=job_id, worker_id=worker_id)
        try:
            yield lease
        finally:
            if lease:
                self.release(lease)

    def get_status(self) -> Dict[str, Any]:
        """Return real-time snapshot of all cookie states across processes for GUI/monitoring."""
        with self.lock:
            now = time.time()
            status: Dict[str, List[Dict[str, Any]]] = {}

            with self._get_conn() as conn:
                self._self_heal_orphans(conn)
                cur = conn.execute("SELECT * FROM cookie_leases ORDER BY platform ASC, cookie_name ASC")
                rows = cur.fetchall()

                for row in rows:
                    plat = row["platform"]
                    if plat not in status:
                        status[plat] = []

                    raw_status = row["status"]
                    is_in_use = raw_status == "in_use"
                    cooldown_rem = max(0, int(row["cooldown_until"] - now))
                    is_cooling = (raw_status == "cooling_down" and cooldown_rem > 0)
                    is_comp = bool(row["is_compromised"])

                    display_status = "in_use" if is_in_use else ("cooling_down" if is_cooling else "available")
                    if is_comp and not is_in_use:
                        display_status = "compromised"

                    rel_path = os.path.basename(row["cookie_path"])

                    status[plat].append({
                        "name": row["cookie_name"],
                        "path": rel_path,
                        "status": display_status,
                        "cooldown_remaining_sec": cooldown_rem if is_cooling else 0,
                        "use_count": row["use_count"],
                        "is_compromised": is_comp,
                        "holder_pid": row["holder_pid"],
                        "holder_job_id": row["holder_job_id"],
                        "holder_worker_id": row["holder_worker_id"]
                    })

            return status


# Global singleton cookie pool backed by persistent SQLite registry
global_cookie_pool = CookiePool(default_cooldown_sec=COOKIE_COOLDOWN_SEC)
