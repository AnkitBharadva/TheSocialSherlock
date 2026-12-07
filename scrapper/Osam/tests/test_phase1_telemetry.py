"""
Unit and Concurrency Tests for Phase 1: SQLite Telemetry Instrumentation.
Verifies:
1. ScrapeAttempt dataclass timer and completeness computation (flat and nested models).
2. TelemetryDB schema, WAL mode, indices, and thread-local connection pool.
3. Aggregate statistics querying, success rates, latency averages.
4. Field missing rates for early schema drift tracking.
5. Sentry invocation rate metrics.
6. Multi-threaded concurrent write safety without database lock contention.
"""

import sys
import os
import shutil
import tempfile
import threading
import unittest

# Ensure repo root is on sys.path
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from utils.telemetry import (
    ScrapeAttempt,
    TelemetryDB,
    EXPECTED_FIELDS,
    is_field_value_present,
    _extract_field_value,
)


class TestPhase1Telemetry(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="telemetry_test_")
        self.db = TelemetryDB(db_dir=self.test_dir)

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_schema_and_indices_created(self):
        """Database schema and indexes must be properly created on init."""
        conn = self.db._get_conn()
        cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='scrape_telemetry'")
        self.assertIsNotNone(cursor.fetchone())

        cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='index'")
        indices = [row["name"] for row in cursor.fetchall()]
        self.assertIn("idx_telemetry_platform", indices)
        self.assertIn("idx_telemetry_ts", indices)
        self.assertIn("idx_telemetry_verdict", indices)
        self.assertIn("idx_telemetry_platform_verdict", indices)

    def test_scrape_attempt_timing(self):
        """ScrapeAttempt timer accurately measures latency in milliseconds."""
        attempt = ScrapeAttempt(platform="instagram", target="testuser")
        attempt.start_timer()
        import time
        time.sleep(0.02)  # ~20ms
        attempt.stop_timer()
        self.assertGreaterEqual(attempt.latency_ms, 15.0)

    def test_completeness_computation_flat(self):
        """Completeness score reflects ratio of present expected fields."""
        attempt = ScrapeAttempt(platform="instagram", target="testuser", content_type="post")
        # Full post dict
        full_data = {
            "post_id": "12345",
            "caption": "Hello world",
            "posted_at": "2026-09-12T10:00:00Z",
            "like_count": 100,
            "comment_count": 5,
            "media_url": "https://example.com/photo.jpg",
            "post_type": "photo",
        }
        attempt.compute_completeness(full_data)
        self.assertEqual(attempt.completeness, 1.0)
        self.assertEqual(attempt.missing_fields, "")
        self.assertEqual(attempt.present_fields, attempt.expected_fields)

        # Partial post dict (missing media_url and comment_count)
        partial_data = {
            "post_id": "12345",
            "caption": "Hello world",
            "posted_at": "2026-09-12T10:00:00Z",
            "like_count": 0,  # 0 is valid present count!
            "post_type": "photo",
        }
        attempt2 = ScrapeAttempt(platform="instagram", target="testuser", content_type="post")
        attempt2.compute_completeness(partial_data)
        self.assertLess(attempt2.completeness, 1.0)
        self.assertIn("comment_count", attempt2.missing_fields)
        self.assertIn("media_url", attempt2.missing_fields)

    def test_completeness_computation_nested_models(self):
        """Completeness correctly extracts nested fields in engagement and identity sub-models."""
        # Post model dump where likes/comments are inside engagement
        nested_post = {
            "post_id": "999",
            "caption": "Nested test",
            "posted_at": "2026-09-12T12:00:00Z",
            "post_type": "video",
            "engagement": {
                "like_count": 42,
                "comment_count": 7,
            },
            "media": [{"media_url": "https://cdn.example.com/v.mp4"}],
        }
        attempt = ScrapeAttempt(platform="instagram", target="tester", content_type="post")
        attempt.compute_completeness(nested_post)
        self.assertEqual(attempt.completeness, 1.0)

        # Profile model dump where bio/counts are in bio_stats and identity
        nested_profile = {
            "identity": {
                "username": "osint_hunter",
                "full_name": "Agent Sherlock",
                "profile_pic_url": "https://cdn.example.com/avatar.jpg",
                "is_verified": False,
            },
            "bio_stats": {
                "biography": "Investigating targets",
                "follower_count": 1500,
                "following_count": 200,
                "post_count": 50,
            }
        }
        prof_attempt = ScrapeAttempt(platform="instagram", target="osint_hunter", content_type="profile")
        prof_attempt.compute_completeness(nested_profile)
        self.assertEqual(prof_attempt.completeness, 1.0)
        self.assertEqual(prof_attempt.missing_fields, "")

    def test_logging_and_query_stats(self):
        """Logged records populate stats accurately."""
        # Log 3 ok attempts
        for i in range(3):
            att = ScrapeAttempt(
                platform="instagram",
                target=f"target_{i}",
                content_type="post",
                http_status=200,
                response_bytes=5000,
                latency_ms=120.0,
                completeness=1.0,
                verdict="ok",
            )
            self.db.log(att)

        # Log 1 blocked attempt
        blocked_att = ScrapeAttempt(
            platform="instagram",
            target="target_blocked",
            content_type="post",
            http_status=429,
            response_bytes=300,
            latency_ms=50.0,
            completeness=0.0,
            verdict="blocked",
            error_class="DetectionError",
            error_message="Rate limit exceeded",
        )
        self.db.log(blocked_att)

        # Log 1 schema drift attempt
        drift_att = ScrapeAttempt(
            platform="x",
            target="twitter_target",
            content_type="post",
            http_status=200,
            response_bytes=1200,
            latency_ms=80.0,
            completeness=0.3,
            missing_fields="text,posted_at",
            verdict="schema_drift",
        )
        self.db.log(drift_att)

        # Query all platforms
        stats = self.db.query_stats(hours=1)
        self.assertEqual(stats["total"], 5)
        self.assertEqual(stats["ok_count"], 3)
        self.assertEqual(stats["blocked_count"], 1)
        self.assertEqual(stats["drift_count"], 1)
        self.assertEqual(stats["success_rate"], 60.0)

        # Query Instagram only
        ig_stats = self.db.query_stats(platform="instagram", hours=1)
        self.assertEqual(ig_stats["total"], 4)
        self.assertEqual(ig_stats["ok_count"], 3)
        self.assertEqual(ig_stats["blocked_count"], 1)
        self.assertEqual(ig_stats["success_rate"], 75.0)

        # Sentry rate check (1 out of 5 was schema_drift)
        sentry_rate = self.db.get_sentry_invocation_rate(hours=1)
        self.assertEqual(sentry_rate, 20.0)

        # Recent attempts
        recent = self.db.get_recent_attempts(limit=10)
        self.assertEqual(len(recent), 5)
        self.assertEqual(recent[0]["target"], "twitter_target")

    def test_missing_field_frequencies(self):
        """get_field_missing_rates correctly aggregates top failing fields."""
        for missing in ["media_url,caption", "media_url", "media_url,like_count"]:
            att = ScrapeAttempt(
                platform="facebook",
                target="fb_page",
                content_type="post",
                missing_fields=missing,
            )
            self.db.log(att)

        rates = self.db.get_field_missing_rates("facebook", "post", hours=1)
        self.assertEqual(rates["media_url"], 100.0)
        self.assertAlmostEqual(rates["caption"], 33.33, places=1)
        self.assertAlmostEqual(rates["like_count"], 33.33, places=1)

    def test_concurrent_multithreaded_logging(self):
        """Ensure WAL mode handles simultaneous multithreaded writes without locking errors."""
        errors = []

        def worker_log(thread_idx):
            try:
                for i in range(25):
                    att = ScrapeAttempt(
                        platform="reddit",
                        target=f"thread_{thread_idx}_post_{i}",
                        content_type="post",
                        worker_id=thread_idx,
                        http_status=200,
                        response_bytes=1000 + i,
                        latency_ms=50.0 + i,
                        completeness=1.0,
                        verdict="ok",
                    )
                    self.db.log(att)
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=worker_log, args=(i,)) for i in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(len(errors), 0, f"Concurrent logging produced errors: {errors}")
        stats = self.db.query_stats(platform="reddit", hours=1)
        self.assertEqual(stats["total"], 8 * 25)
        self.assertEqual(stats["ok_count"], 200)


if __name__ == "__main__":
    unittest.main()
