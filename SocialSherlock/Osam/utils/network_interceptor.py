"""
Network Interceptor for Headless Browser Scraping.
Blocks non-essential resources (fonts, analytics, tracking beacons)
to accelerate page loads, decrease bandwidth, and prevent memory leaks.
"""
import logging
from typing import Any

logger = logging.getLogger("osam.network_interceptor")

BLOCKED_RESOURCE_TYPES = {
    "font",
}

BLOCKED_DOMAINS = [
    "google-analytics.com",
    "googletagmanager.com",
    "analytics.twitter.com",
    "connect.facebook.net",
    "facebook.net/en_US/fbevents.js",
    "doubleclick.net",
    "adsystem.com",
    "scorecardresearch.com",
    "adnxs.com",
    "amazon-adsystem.com",
]


def setup_route_interception(page: Any, block_media: bool = False):
    """
    Registers a route interception handler on the given Playwright page.
    Aborts tracking scripts, advertising endpoints, and fonts.
    """
    if not page or not hasattr(page, "route"):
        return

    def _route_handler(route):
        try:
            req = route.request
            rtype = getattr(req, "resource_type", "")
            url = getattr(req, "url", "").lower()

            if rtype in BLOCKED_RESOURCE_TYPES:
                route.abort()
                return

            if block_media and rtype in ("image", "media", "video"):
                route.abort()
                return

            if any(domain in url for domain in BLOCKED_DOMAINS):
                route.abort()
                return

            route.continue_()
        except Exception:
            try:
                route.continue_()
            except Exception:
                pass

    try:
        page.route("**/*", _route_handler)
    except Exception as e:
        logger.debug(f"Failed to setup route interception: {e}")
