"""
Unit and integration tests for Trinetra Master Orchestrator and Human Command Gate.
"""

import pytest
import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, patch

from master.models import (
    MissionStatus,
    TargetScrapeStatus,
    ScrapeParameters,
    AccountTarget,
    ScrapingManifest,
    MasterConfigModel,
)
from master.config import MasterConfigManager
from master.orchestrator import MasterOrchestrator
from master.client_news import NewsAgentClient
from master.client_osam import OsamFleetClient


def test_account_target_human_command_gate_default():
    """Verify that every discovered account target defaults to unauthorized."""
    target = AccountTarget.create(
        entity_name="Ashwini Vaishnaw",
        platform="x",
        handle="AshwiniVaishnaw",
        profile_url="https://x.com/AshwiniVaishnaw",
        confidence_score=0.99,
        confidence_tier="A",
        discovery_evidence="ECI Affidavit"
    )
    # Even with 0.99 confidence and Tier A, it must not be pre-authorized to scrape
    assert target.authorized_to_scrape is False
    assert target.scrape_status == TargetScrapeStatus.PENDING
    assert target.handle == "AshwiniVaishnaw"


def test_scraping_manifest_lifecycle():
    """Verify manifest count refreshes and JSON round-trip."""
    manifest = ScrapingManifest(keyword="Semiconductor Mission")
    t1 = AccountTarget.create("Entity 1", "x", "user1", "")
    t2 = AccountTarget.create("Entity 2", "telegram", "channel2", "")
    manifest.accounts = [t1, t2]

    manifest.refresh_counts()
    assert manifest.total_accounts_discovered == 2
    assert manifest.total_accounts_authorized == 0
    assert manifest.total_accounts_scraped == 0

    # Authorize one account
    t1.authorized_to_scrape = True
    t1.scrape_status = TargetScrapeStatus.AUTHORIZED
    manifest.refresh_counts()
    assert manifest.total_accounts_authorized == 1

    # Verify serialization
    dump = manifest.model_dump(mode="json")
    reloaded = ScrapingManifest(**dump)
    assert reloaded.mission_id == manifest.mission_id
    assert len(reloaded.accounts) == 2
    assert reloaded.accounts[0].authorized_to_scrape is True
    assert reloaded.accounts[1].authorized_to_scrape is False


def test_master_config_persistence(tmp_path: Path):
    """Verify dynamic master configuration updating and disk persistence."""
    cfg_file = tmp_path / "master_config.json"
    mgr = MasterConfigManager(config_path=cfg_file)

    assert mgr.current.default_max_posts == 15
    assert mgr.current.pacing_preset == "balanced"

    # Update settings
    updated = mgr.save({
        "default_max_posts": 30,
        "pacing_preset": "stealth",
        "default_concurrency": 4
    })
    assert updated.default_max_posts == 30
    assert updated.pacing_preset == "stealth"
    assert updated.default_concurrency == 4

    # Verify persisted on disk
    mgr2 = MasterConfigManager(config_path=cfg_file)
    assert mgr2.current.default_max_posts == 30
    assert mgr2.current.pacing_preset == "stealth"


def test_orchestrator_authorization_and_custom_target(tmp_path: Path):
    """Verify manual target addition and human authorization gate in orchestrator."""
    manifest_dir = tmp_path / "manifests"
    orchestrator = MasterOrchestrator(manifest_dir=manifest_dir)

    manifest = ScrapingManifest(keyword="Test Keyword")
    t1 = AccountTarget.create("Entity 1", "x", "user1", "")
    t2 = AccountTarget.create("Entity 2", "telegram", "user2", "")
    manifest.accounts = [t1, t2]
    orchestrator.save_manifest(manifest)

    # 1. Authorize only user1
    updated = orchestrator.authorize_accounts(
        mission_id=manifest.mission_id,
        authorized_account_ids=[t1.id],
        parameter_overrides={t1.id: {"max_posts": 25, "max_comments": 15}}
    )
    assert updated.accounts[0].authorized_to_scrape is True
    assert updated.accounts[0].scrape_parameters.max_posts == 25
    assert updated.accounts[1].authorized_to_scrape is False
    assert updated.accounts[1].scrape_status == TargetScrapeStatus.SKIPPED

    # 2. Inject manual target
    with_manual = orchestrator.add_custom_target(
        mission_id=manifest.mission_id,
        entity_name="Manual Entity",
        platform="instagram",
        handle="manual_user"
    )
    assert len(with_manual.accounts) == 3
    assert with_manual.accounts[2].handle == "manual_user"
    assert with_manual.accounts[2].authorized_to_scrape is True


def test_fleet_execution_only_runs_authorized_accounts(tmp_path: Path):
    """Critical test: Verify that unauthorized accounts are strictly excluded from dispatch."""
    manifest_dir = tmp_path / "manifests"
    mock_news = AsyncMock(spec=NewsAgentClient)
    mock_osam = AsyncMock(spec=OsamFleetClient)
    mock_osam.dispatch_scrape.return_value = {"status": "started", "job_id": "job_mock_123"}
    mock_osam.get_job.return_value = {
        "status": "finished",
        "stats": {"posts_scraped": 10, "comments_scraped": 5, "media_downloaded": 2}
    }

    orchestrator = MasterOrchestrator(
        news_client=mock_news,
        osam_client=mock_osam,
        manifest_dir=manifest_dir
    )

    manifest = ScrapingManifest(keyword="Restricted Mission")
    t1 = AccountTarget.create("Authorized Entity", "x", "auth_user", "")
    t1.authorized_to_scrape = True
    t1.scrape_status = TargetScrapeStatus.AUTHORIZED

    t2 = AccountTarget.create("Unauthorized Entity", "x", "unauth_user", "")
    t2.authorized_to_scrape = False
    t2.scrape_status = TargetScrapeStatus.PENDING

    manifest.accounts = [t1, t2]
    orchestrator.save_manifest(manifest)

    async def _run():
        events = []
        async for evt in orchestrator.execute_fleet_mission(manifest.mission_id):
            events.append(evt)
        return events

    events = asyncio.run(_run())

    # Verify Osam dispatch was called EXACTLY ONCE for auth_user, NEVER for unauth_user
    assert mock_osam.dispatch_scrape.call_count == 1
    call_args = mock_osam.dispatch_scrape.call_args[1]
    assert call_args["target"] == "auth_user"

    # Reload manifest
    final_manifest = orchestrator.get_manifest(manifest.mission_id)
    assert final_manifest.status == MissionStatus.COMPLETED
    assert final_manifest.accounts[0].scrape_status == TargetScrapeStatus.COMPLETED
    assert final_manifest.accounts[1].scrape_status == TargetScrapeStatus.PENDING

