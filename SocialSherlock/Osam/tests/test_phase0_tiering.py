"""
Unit tests for Phase 0: Platform Tiering and Reliability Configuration.
Verifies:
1. Canonical platform tiering ('hard' vs 'easy').
2. Alias normalization (ig, insta, fb, twitter, tg, yt).
3. Helper functions: is_hard_platform, is_easy_platform, get_platform_tier.
4. BaseScraper tier property initialization.
5. Reliability configuration constants for subsequent phases.
"""

import sys
import os
import unittest

# Ensure repo root is on sys.path
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from config import (
    PLATFORM_TIERS,
    PLATFORM_ALIASES,
    normalize_platform_name,
    get_platform_tier,
    is_hard_platform,
    is_easy_platform,
    TELEMETRY_ENABLED,
    TELEMETRY_DB_DIR,
    GROQ_API_KEY,
    LLM_SENTRY_MODEL,
    LLM_SENTRY_ENABLED,
    LLM_SENTRY_ALERT_THRESHOLD,
    BUNDLE_MAX_REQUESTS_HARD,
    BUNDLE_MAX_REQUESTS_EASY,
    BUNDLE_MAX_AGE_HARD,
    BUNDLE_MAX_AGE_EASY,
)
from scrapers.base import BaseScraper


class TestPhase0PlatformTiering(unittest.TestCase):
    def test_canonical_hard_platforms(self):
        """Hard platforms must include Instagram, Facebook, X, and Twitter."""
        hard_platforms = PLATFORM_TIERS.get("hard", [])
        for p in ["instagram", "facebook", "x", "twitter"]:
            self.assertIn(p, hard_platforms, f"Platform {p} must be in hard tier")
            self.assertEqual(get_platform_tier(p), "hard", f"{p} should resolve to 'hard' tier")
            self.assertTrue(is_hard_platform(p), f"{p} should return True for is_hard_platform")
            self.assertFalse(is_easy_platform(p), f"{p} should return False for is_easy_platform")

    def test_canonical_easy_platforms(self):
        """Easy platforms must include Reddit, Telegram, YouTube, News."""
        easy_platforms = PLATFORM_TIERS.get("easy", [])
        for p in ["reddit", "telegram", "youtube", "news"]:
            self.assertIn(p, easy_platforms, f"Platform {p} must be in easy tier")
            self.assertEqual(get_platform_tier(p), "easy", f"{p} should resolve to 'easy' tier")
            self.assertTrue(is_easy_platform(p), f"{p} should return True for is_easy_platform")
            self.assertFalse(is_hard_platform(p), f"{p} should return False for is_hard_platform")

    def test_aliases_and_case_insensitivity(self):
        """Aliases and mixed case must be correctly resolved."""
        test_cases = [
            ("IG", "hard", "instagram"),
            ("insta", "hard", "instagram"),
            ("Instagram", "hard", "instagram"),
            ("FB", "hard", "facebook"),
            ("Facebook", "hard", "facebook"),
            ("Twitter", "hard", "x"),
            ("twitter", "hard", "x"),
            ("X", "hard", "x"),
            ("TG", "easy", "telegram"),
            ("telegram", "easy", "telegram"),
            ("Reddit", "easy", "reddit"),
            ("yt", "easy", "youtube"),
            ("youtube", "easy", "youtube"),
            ("UnknownPlatform", "easy", "unknownplatform"),
            ("", "easy", ""),
            (None, "easy", ""),
        ]
        for raw, expected_tier, expected_canonical in test_cases:
            with self.subTest(raw=raw):
                norm = normalize_platform_name(raw)
                self.assertEqual(norm, expected_canonical)
                tier = get_platform_tier(raw)
                self.assertEqual(tier, expected_tier)

    def test_base_scraper_tier_initialization(self):
        """BaseScraper instances must carry their tier and canonical platform."""
        ig_scraper = BaseScraper("instagram", output_dir="./output")
        self.assertEqual(ig_scraper.platform, "instagram")
        self.assertEqual(ig_scraper.canonical_platform, "instagram")
        self.assertEqual(ig_scraper.tier, "hard")
        self.assertTrue(ig_scraper.is_hard_tier)

        reddit_scraper = BaseScraper("reddit", output_dir="./output")
        self.assertEqual(reddit_scraper.platform, "reddit")
        self.assertEqual(reddit_scraper.canonical_platform, "reddit")
        self.assertEqual(reddit_scraper.tier, "easy")
        self.assertFalse(reddit_scraper.is_hard_tier)

        fb_scraper = BaseScraper("FB", output_dir="./output")
        self.assertEqual(fb_scraper.platform, "FB")
        self.assertEqual(fb_scraper.canonical_platform, "facebook")
        self.assertEqual(fb_scraper.tier, "hard")
        self.assertTrue(fb_scraper.is_hard_tier)

    def test_reliability_config_constants(self):
        """Verify presence and sane types of reliability configuration constants."""
        self.assertIsInstance(TELEMETRY_ENABLED, bool)
        self.assertIsInstance(TELEMETRY_DB_DIR, str)
        self.assertIsInstance(GROQ_API_KEY, str)
        self.assertIsInstance(LLM_SENTRY_MODEL, str)
        self.assertIsInstance(LLM_SENTRY_ENABLED, bool)
        self.assertIsInstance(LLM_SENTRY_ALERT_THRESHOLD, float)
        self.assertIsInstance(BUNDLE_MAX_REQUESTS_HARD, int)
        self.assertIsInstance(BUNDLE_MAX_REQUESTS_EASY, int)
        self.assertIsInstance(BUNDLE_MAX_AGE_HARD, float)
        self.assertIsInstance(BUNDLE_MAX_AGE_EASY, float)
        self.assertGreater(BUNDLE_MAX_REQUESTS_EASY, BUNDLE_MAX_REQUESTS_HARD)
        self.assertGreater(BUNDLE_MAX_AGE_EASY, BUNDLE_MAX_AGE_HARD)


if __name__ == "__main__":
    unittest.main()
