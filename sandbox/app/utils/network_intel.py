"""
Passive network intelligence gathering.
Refactored from the original guest_scanner.py network recon functions.
"""
import socket
import dns.resolver
import requests
from urllib.parse import urlparse
from typing import Optional

try:
    import whois
except ImportError:
    whois = None


def get_ip_location(ip: str) -> dict:
    """Get geolocation data for an IP address using ip-api.com."""
    try:
        response = requests.get(
            f"http://ip-api.com/json/{ip}?fields=status,country,regionName,city,lat,lon,isp,org,as,query",
            timeout=5
        )
        if response.status_code == 200:
            data = response.json()
            if data.get("status") == "success":
                return data
    except Exception:
        pass
    return {}


def resolve_dns(domain: str, timeout: int = 5) -> dict:
    """Resolve DNS records for a domain."""
    records = {"A": [], "AAAA": [], "MX": [], "NS": [], "TXT": [], "CNAME": [], "SOA": []}
    resolver = dns.resolver.Resolver()
    resolver.timeout = timeout
    resolver.lifetime = timeout

    for r_type in records.keys():
        try:
            answers = resolver.resolve(domain, r_type)
            records[r_type] = [r.to_text() for r in answers]
        except Exception:
            continue

    return records


def get_whois_data(domain: str) -> dict:
    """Get WHOIS registration data."""
    if not whois:
        return {"error": "python-whois not installed"}

    try:
        w = whois.whois(domain)
        return {
            "registrar": w.registrar,
            "creation_date": str(w.creation_date) if w.creation_date else None,
            "expiration_date": str(w.expiration_date) if w.expiration_date else None,
            "updated_date": str(w.updated_date) if w.updated_date else None,
            "name_servers": w.name_servers if isinstance(w.name_servers, list) else [w.name_servers] if w.name_servers else [],
            "emails": w.emails if isinstance(w.emails, list) else [w.emails] if w.emails else [],
            "registrant": w.org or w.name or None,
            "country": w.country or None,
        }
    except Exception as e:
        return {"error": str(e)}


def get_ssl_info(domain: str) -> dict:
    """Get basic SSL certificate information."""
    import ssl
    import datetime

    try:
        context = ssl.create_default_context()
        with socket.create_connection((domain, 443), timeout=5) as sock:
            with context.wrap_socket(sock, server_hostname=domain) as ssock:
                cert = ssock.getpeercert()
                return {
                    "issuer": dict(x[0] for x in cert.get("issuer", [])),
                    "subject": dict(x[0] for x in cert.get("subject", [])),
                    "not_before": cert.get("notBefore"),
                    "not_after": cert.get("notAfter"),
                    "serial_number": cert.get("serialNumber"),
                    "version": cert.get("version"),
                }
    except Exception as e:
        return {"error": str(e)}


def get_http_headers(url: str) -> dict:
    """Fetch and return interesting HTTP response headers."""
    interesting_headers = [
        "server", "x-powered-by", "x-frame-options", "content-security-policy",
        "strict-transport-security", "x-content-type-options", "x-xss-protection",
        "set-cookie", "access-control-allow-origin", "x-request-id",
    ]
    try:
        resp = requests.head(url, timeout=5, allow_redirects=True)
        return {
            "status_code": resp.status_code,
            "final_url": resp.url,
            "headers": {
                k: v for k, v in resp.headers.items()
                if k.lower() in interesting_headers
            },
        }
    except Exception as e:
        return {"error": str(e)}


def gather_network_intel(url: str) -> dict:
    """
    Complete passive network reconnaissance for a target URL.
    Returns comprehensive intelligence dict.
    """
    domain = urlparse(url).netloc
    if not domain:
        domain = urlparse(f"http://{url}").netloc

    # Strip port if present
    if ":" in domain:
        domain = domain.split(":")[0]

    intel = {
        "domain": domain,
        "ip": None,
        "reverse_dns": None,
        "geolocation": {},
        "whois": {},
        "dns_records": {},
        "ssl_info": {},
        "http_headers": {},
        "technologies": [],
    }

    # IP Resolution
    try:
        ip = socket.gethostbyname(domain)
        intel["ip"] = ip
        intel["geolocation"] = get_ip_location(ip)

        # Reverse DNS
        try:
            reverse = socket.gethostbyaddr(ip)
            intel["reverse_dns"] = reverse[0]
        except Exception:
            intel["reverse_dns"] = "N/A"
    except Exception:
        pass

    # DNS Records
    intel["dns_records"] = resolve_dns(domain)

    # WHOIS
    intel["whois"] = get_whois_data(domain)

    # SSL
    intel["ssl_info"] = get_ssl_info(domain)

    # HTTP Headers
    intel["http_headers"] = get_http_headers(url)

    # Basic tech detection from headers
    headers = intel["http_headers"].get("headers", {})
    if "server" in headers:
        intel["technologies"].append(f"Server: {headers['server']}")
    if "x-powered-by" in headers:
        intel["technologies"].append(f"Powered-by: {headers['x-powered-by']}")

    return intel
