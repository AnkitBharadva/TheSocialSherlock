import time
import pytest
from utils.proxies import ProxyPool, CircuitBreakerState, ProxyHealth

def test_proxy_circuit_breaker_normal_flow(tmp_path):
    storage = str(tmp_path / "proxies.json")
    pool = ProxyPool(storage_file=storage)
    pool.add_raw_proxies("http://user:pass@1.2.3.4:8080\nhttp://user:pass@5.6.7.8:8080")

    p1 = pool.proxies[0]["url"]
    p2 = pool.proxies[1]["url"]

    # Record success for p1
    pool.record_outcome(p1, success=True)
    assert pool.is_quarantined(p1) is False

    proxies_list = pool.list_proxies()
    assert proxies_list[0]["circuit_state"] == CircuitBreakerState.CLOSED
    assert proxies_list[0]["successful_requests"] == 1
    assert proxies_list[0]["consecutive_failures"] == 0

def test_proxy_circuit_breaker_quarantine_on_429(tmp_path):
    storage = str(tmp_path / "proxies.json")
    pool = ProxyPool(storage_file=storage)
    pool.add_raw_proxies("http://user:pass@1.2.3.4:8080\nhttp://user:pass@5.6.7.8:8080")

    p1 = pool.proxies[0]["url"]
    p2 = pool.proxies[1]["url"]

    # A single 429 should immediately trip quarantine
    pool.record_outcome(p1, success=False, status_code=429, error_type="rate_limit")
    assert pool.is_quarantined(p1) is True

    # When requesting next proxy, quarantined p1 is skipped, p2 is returned
    next_p = pool.get_next_proxy()
    assert next_p == p2

    proxies_list = pool.list_proxies()
    p1_info = next(p for p in proxies_list if p["id"] == pool.proxies[0]["id"])
    assert p1_info["circuit_state"] == CircuitBreakerState.OPEN
    assert p1_info["quarantine_remaining_sec"] > 0

def test_proxy_circuit_breaker_consecutive_failures(tmp_path):
    storage = str(tmp_path / "proxies.json")
    pool = ProxyPool(storage_file=storage)
    pool.add_raw_proxies("http://user:pass@1.2.3.4:8080")
    p1 = pool.proxies[0]["url"]

    # 1st failure: still closed
    pool.record_outcome(p1, success=False, error_type="timeout")
    assert pool.is_quarantined(p1) is False

    # 2nd failure: still closed
    pool.record_outcome(p1, success=False, error_type="timeout")
    assert pool.is_quarantined(p1) is False

    # 3rd failure: trips breaker
    pool.record_outcome(p1, success=False, error_type="timeout")
    assert pool.is_quarantined(p1) is True

    # Recovery test: artificially expire quarantine
    pid = pool.proxies[0]["id"]
    pool._health_tracker[pid].quarantined_until = time.time() - 1.0
    assert pool.is_quarantined(p1) is False
    assert pool._health_tracker[pid].state == CircuitBreakerState.HALF_OPEN
