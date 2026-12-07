import os
import pytest
from utils.checkpoint import CheckpointLedger

def test_checkpoint_ledger_basic_flow(tmp_path):
    ledger = CheckpointLedger(db_dir=str(tmp_path))

    # Check empty
    cp = ledger.get_checkpoint("instagram", "nasa", "profile")
    assert cp is None
    assert ledger.is_post_in_ledger("instagram", "nasa", "post_101") is False

    # Record post completion
    ledger.record_post_completion(
        platform="instagram",
        target="nasa",
        post_id="post_101",
        completeness=0.95,
        media_count=2,
        comments_count=15
    )

    assert ledger.is_post_in_ledger("instagram", "nasa", "post_101") is True
    assert ledger.is_post_in_ledger("instagram", "nasa", "post_102") is False

    scraped_ids = ledger.get_target_scraped_ids("instagram", "nasa")
    assert "post_101" in scraped_ids

    # Update checkpoint
    ledger.update_checkpoint(
        platform="instagram",
        target="nasa",
        target_type="profile",
        last_scraped_id="post_101",
        watermark_ts="2026-09-20T12:00:00Z",
        increment_count=1
    )

    cp = ledger.get_checkpoint("instagram", "nasa", "profile")
    assert cp is not None
    assert cp.last_scraped_id == "post_101"
    assert cp.watermark_ts == "2026-09-20T12:00:00Z"
    assert cp.total_scraped == 1

    # Update checkpoint with another post
    ledger.update_checkpoint(
        platform="instagram",
        target="nasa",
        target_type="profile",
        last_scraped_id="post_102",
        increment_count=2
    )
    cp2 = ledger.get_checkpoint("instagram", "nasa", "profile")
    assert cp2.last_scraped_id == "post_102"
    assert cp2.watermark_ts == "2026-09-20T12:00:00Z"
    assert cp2.total_scraped == 3
