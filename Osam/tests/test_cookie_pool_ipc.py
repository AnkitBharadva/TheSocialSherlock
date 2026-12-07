import os
import sys
import time
import subprocess
import pytest
from utils.cookie_pool import CookiePool, CookieLease, is_pid_alive

def test_cookie_pool_basic_acquire_release(tmp_path):
    # Set up dummy cookies in temporary directory
    cookies_dir = tmp_path / "cookies" / "x"
    cookies_dir.mkdir(parents=True)
    cookie_file = cookies_dir / "test_user.txt"
    cookie_file.write_text("test cookie content", encoding="utf-8")

    db_path = tmp_path / "cookie_pool.db"
    pool = CookiePool(cookies_root=str(tmp_path / "cookies"), db_path=str(db_path))

    # Acquire lease
    lease = pool.acquire("x", timeout=2.0, job_id="test_job_1", worker_id=1)
    assert lease is not None
    assert lease.platform == "x"
    assert lease.cookie_name == "test_user"

    # Status check
    status = pool.get_status()
    assert "x" in status
    x_cookies = status["x"]
    assert len(x_cookies) == 1
    c = x_cookies[0]
    assert c["status"] == "in_use"
    assert c["holder_pid"] == os.getpid()
    assert c["holder_job_id"] == "test_job_1"

    # Second acquire should fail/timeout since cookie is in use
    lease2 = pool.acquire("x", timeout=0.5, job_id="test_job_2", worker_id=2)
    assert lease2 is None

    # Release lease with 10s cooldown
    pool.release(lease, penalty_cooldown=10.0)

    status2 = pool.get_status()
    c2 = status2["x"][0]
    assert c2["status"] == "cooling_down"
    assert c2["cooldown_remaining_sec"] > 0

def test_cookie_pool_multiprocess_mutex(tmp_path):
    cookies_dir = tmp_path / "cookies" / "x"
    cookies_dir.mkdir(parents=True)
    cookie_file = cookies_dir / "mp_user.txt"
    cookie_file.write_text("mp cookie", encoding="utf-8")

    db_path = tmp_path / "cookie_pool.db"
    
    # Python script that acquires cookie, holds it for 2 seconds, then exits with 15s cooldown
    child_script = f"""
import sys, time
sys.path.insert(0, r"{os.path.abspath('.')}")
from utils.cookie_pool import CookiePool
pool = CookiePool(cookies_root=r"{tmp_path / 'cookies'}", db_path=r"{db_path}")
lease = pool.acquire("x", timeout=2.0, job_id="child_job", worker_id=1)
if not lease:
    sys.exit(1)
time.sleep(1.5)
pool.release(lease, penalty_cooldown=15.0)
sys.exit(0)
"""
    # Spawn child process
    proc = subprocess.Popen(
        [sys.executable, "-c", child_script],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )

    try:
        # Give child a moment to acquire
        time.sleep(0.6)

        # Parent attempts to query status and acquire
        parent_pool = CookiePool(cookies_root=str(tmp_path / "cookies"), db_path=str(db_path))
        status = parent_pool.get_status()
        assert "x" in status
        c = status["x"][0]
        assert c["status"] == "in_use"
        assert c["holder_pid"] == proc.pid
        assert c["holder_job_id"] == "child_job"

        # Parent acquire should timeout while child holds it
        parent_lease = parent_pool.acquire("x", timeout=0.3, job_id="parent_job")
        assert parent_lease is None

        # Wait for child to exit
        proc.wait(timeout=5.0)
        assert proc.returncode == 0

        # Now status should reflect child release
        status_after = parent_pool.get_status()
        assert status_after["x"][0]["status"] == "cooling_down"
        assert status_after["x"][0]["cooldown_remaining_sec"] > 5
    finally:
        if proc.poll() is None:
            proc.kill()

def test_cookie_pool_self_heal_dead_pid(tmp_path):
    cookies_dir = tmp_path / "cookies" / "x"
    cookies_dir.mkdir(parents=True)
    cookie_file = cookies_dir / "orphan_user.txt"
    cookie_file.write_text("orphan cookie", encoding="utf-8")

    db_path = tmp_path / "cookie_pool.db"
    pool = CookiePool(cookies_root=str(tmp_path / "cookies"), db_path=str(db_path))

    # Mark the discovered cookie as in_use with a dead PID
    with pool._get_conn() as conn:
        conn.execute("""
            UPDATE cookie_leases 
            SET status = 'in_use', holder_pid = 999999, holder_job_id = 'dead_job'
            WHERE cookie_name = 'orphan_user'
        """)

    # Querying status triggers self-heal
    status = pool.get_status()
    c = status["x"][0]
    # Dead PID 999999 should be healed into cooling_down
    assert c["status"] == "cooling_down"
    assert c["holder_pid"] is None
    assert c["holder_job_id"] is None
