"""
Network Security & SSRF Protection Utilities.
Validates outbound URLs to prevent Server-Side Request Forgery (SSRF) to internal,
loopback, link-local (cloud metadata), and private network address spaces.
"""

from __future__ import annotations
import ipaddress
import logging
import socket
from urllib.parse import urlparse
from typing import Tuple

logger = logging.getLogger(__name__)

# Disallowed private and special-use networks
BLOCKED_NETWORKS = [
    ipaddress.ip_network("127.0.0.0/8"),      # Loopback IPv4
    ipaddress.ip_network("10.0.0.0/8"),       # Private RFC1918
    ipaddress.ip_network("172.16.0.0/12"),    # Private RFC1918
    ipaddress.ip_network("192.168.0.0/16"),   # Private RFC1918
    ipaddress.ip_network("169.254.0.0/16"),   # Link-local & Cloud Metadata (AWS/GCP/Azure)
    ipaddress.ip_network("0.0.0.0/8"),        # Current network
    ipaddress.ip_network("::1/128"),          # Loopback IPv6
    ipaddress.ip_network("fc00::/7"),         # Unique local IPv6
    ipaddress.ip_network("fe80::/10"),        # Link-local IPv6
]


def is_safe_external_url(url: str) -> Tuple[bool, str]:
    """
    Validate that a URL is safe for server-side outbound requests.
    Enforces:
    1. Scheme must be http or https
    2. Hostname must be present and resolve to a public IP
    3. Blocks loopback, RFC1918, link-local (169.254.169.254), and IPv6 internal addresses
    
    Returns:
        Tuple[bool, str]: (is_safe, error_message_if_unsafe)
    """
    if not url or not isinstance(url, str):
        return False, "Empty or invalid URL"

    try:
        parsed = urlparse(url.strip())
    except Exception as exc:
        return False, f"Malformed URL: {exc}"

    if parsed.scheme.lower() not in {"http", "https"}:
        return False, f"Prohibited URL scheme: '{parsed.scheme}'. Only http and https are permitted."

    hostname = parsed.hostname
    if not hostname:
        return False, "Missing hostname in URL"

    # Reject obvious localhost / cloud metadata strings directly
    lower_host = hostname.lower()
    if lower_host in {"localhost", "metadata.google.internal", "instance-data"}:
        return False, f"Access to internal host '{hostname}' is blocked."

    # Resolve IP address and verify it is not in blocked networks
    try:
        addr_info = socket.getaddrinfo(hostname, None, proto=socket.IPPROTO_TCP)
        if not addr_info:
            return False, f"Could not resolve hostname: {hostname}"

        for entry in addr_info:
            sockaddr = entry[4]
            ip_str = sockaddr[0]
            ip_obj = ipaddress.ip_address(ip_str)

            for net in BLOCKED_NETWORKS:
                if ip_obj in net:
                    logger.warning(f"Blocked SSRF attempt to {url} (resolved to internal IP {ip_str})")
                    return False, f"URL resolves to restricted IP range: {ip_str}"

    except socket.gaierror as exc:
        return False, f"DNS resolution failed for hostname '{hostname}': {exc}"
    except Exception as exc:
        return False, f"Security validation error for '{hostname}': {exc}"

    return True, ""
