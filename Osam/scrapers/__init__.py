from .base import BaseScraper, ProfileNotFoundError, PrivateProfileError, DetectionError
from .instagram import InstagramScraper
from .facebook import FacebookScraper
from .x import XScraper

TwitterScraper = XScraper

__all__ = [
    "BaseScraper",
    "ProfileNotFoundError",
    "PrivateProfileError",
    "DetectionError",
    "InstagramScraper",
    "FacebookScraper",
    "XScraper",
    "TwitterScraper"
]
