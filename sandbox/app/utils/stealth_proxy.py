import time
import random
import string
try:
    from stem import Signal
    from stem.control import Controller
except ImportError:
    Signal = None
    Controller = None

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import config

import asyncio

# Global lock to prevent multiple agents from rotating Tor at the exact same millisecond
rotation_lock = asyncio.Lock()

async def async_rotate_tor_ip():
    """Forces Tor to use a new circuit by using unique credentials for isolation."""
    return True # Handled automatically by unique usernames in get_swarm_proxy

def rotate_tor_ip():
    """Legacy compatibility."""
    return True

def get_swarm_proxy(circuit_id: str = None) -> str:
    """
    Returns the Tor proxy URL via the host's internal gateway (192.168.250.1).
    Uses unique agent usernames for circuit isolation.
    """
    ts = int(time.time() * 1000)
    if not circuit_id:
        circuit_id = ''.join(random.choices(string.ascii_letters + string.digits, k=8))
    
    unique_user = f"agent_{circuit_id}_{ts}"
    host = config.TOR_SOCKS_HOST # 192.168.250.1
    
    # Use standard socks5 format so Playwright and Crawl4AI do not ignore it
    return f"socks5://{unique_user}:isolated@{host}:9050"
