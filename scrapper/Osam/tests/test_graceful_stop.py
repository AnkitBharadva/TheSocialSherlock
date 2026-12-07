import os
import time
import pytest
from main import is_stop_requested
from utils.cookie_pool import CookiePool

def test_stop_flag_detection(tmp_path):
    job_id = "test_graceful_job_99"
    control_dir = os.path.join("data", ".control")
    os.makedirs(control_dir, exist_ok=True)
    stop_file = os.path.join(control_dir, f"{job_id}.stop")

    if os.path.exists(stop_file):
        os.remove(stop_file)

    try:
        # Before creation: should return False
        assert not is_stop_requested(job_id)

        # Create control stop flag
        with open(stop_file, "w", encoding="utf-8") as f:
            f.write(f"STOP {time.time()}\n")

        # After creation: should return True
        assert is_stop_requested(job_id)
    finally:
        if os.path.exists(stop_file):
            os.remove(stop_file)

def test_cookie_pool_release_by_job(tmp_path):
    cookies_dir = tmp_path / "cookies" / "instagram"
    cookies_dir.mkdir(parents=True)
    cookie_file = cookies_dir / "user_ig.txt"
    cookie_file.write_text("dummy ig cookie", encoding="utf-8")

    db_path = tmp_path / "cookie_pool.db"
    pool = CookiePool(cookies_root=str(tmp_path / "cookies"), db_path=str(db_path))

    job_id = "job_cancel_me_123"
    lease = pool.acquire("instagram", timeout=2.0, job_id=job_id, worker_id=1)
    assert lease is not None

    status = pool.get_status()
    assert status["instagram"][0]["status"] == "in_use"
    assert status["instagram"][0]["holder_job_id"] == job_id

    # Release by job ID (as invoked during graceful or emergency stop)
    released_count = pool.release_by_job(job_id)
    assert released_count == 1

    status_after = pool.get_status()
    assert status_after["instagram"][0]["status"] == "cooling_down"
    assert status_after["instagram"][0]["holder_job_id"] is None
