"""
Master Orchestrator Engine for Trinetra.
Implements the decoupled Human Command Gate and coordinates between news_aggregator_agent and Osam.
"""

from __future__ import annotations
import os
import json
import asyncio
import logging
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any, AsyncGenerator

from master.config import master_config_mgr
from master.models import (
    MissionStatus,
    TargetScrapeStatus,
    ScrapeParameters,
    AccountTarget,
    ScrapingManifest,
)
from master.client_news import NewsAgentClient
from master.client_osam import OsamFleetClient

logger = logging.getLogger("trinetra.master.orchestrator")


class MasterOrchestrator:
    """
    Decoupled Coordinator managing the lifecycle:
    Keyword -> Discovery -> Staged Manifest -> Operator Command Gate -> Osam Fleet Dispatch
    """

    def __init__(
        self,
        news_client: Optional[NewsAgentClient] = None,
        osam_client: Optional[OsamFleetClient] = None,
        manifest_dir: Optional[Path] = None
    ):
        self.news_client = news_client or NewsAgentClient()
        self.osam_client = osam_client or OsamFleetClient()
        self.manifest_dir = manifest_dir or Path(master_config_mgr.current.manifest_dir)
        self.manifest_dir.mkdir(parents=True, exist_ok=True)

    def _manifest_path(self, mission_id: str) -> Path:
        return self.manifest_dir / f"{mission_id}.json"

    def save_manifest(self, manifest: ScrapingManifest) -> Path:
        """Persist scraping manifest to disk as an auditable JSON document."""
        manifest.refresh_counts()
        path = self._manifest_path(manifest.mission_id)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(manifest.model_dump(mode="json"), f, indent=2)
        return path

    def get_manifest(self, mission_id: str) -> Optional[ScrapingManifest]:
        """Load manifest from disk."""
        path = self._manifest_path(mission_id)
        if not path.exists():
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return ScrapingManifest(**data)
        except Exception as e:
            logger.error(f"Error loading manifest {mission_id}: {e}")
            return None

    def list_missions(self) -> List[Dict[str, Any]]:
        """List all stored missions sorted by creation date descending."""
        missions = []
        if not self.manifest_dir.exists():
            return missions

        for file in self.manifest_dir.glob("*.json"):
            try:
                with open(file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    missions.append({
                        "mission_id": data.get("mission_id"),
                        "keyword": data.get("keyword"),
                        "status": data.get("status"),
                        "created_at": data.get("created_at"),
                        "total_accounts": len(data.get("accounts", [])),
                        "authorized_count": sum(1 for a in data.get("accounts", []) if a.get("authorized_to_scrape")),
                        "completed_count": sum(1 for a in data.get("accounts", []) if a.get("scrape_status") == "completed"),
                    })
            except Exception:
                continue

        return sorted(missions, key=lambda m: m.get("created_at") or "", reverse=True)

    def init_mission(self, keyword: str) -> ScrapingManifest:
        """Create initial mission in DISCOVERING state and save immediately."""
        manifest = ScrapingManifest(
            keyword=keyword,
            status=MissionStatus.DISCOVERING
        )
        self.save_manifest(manifest)
        return manifest

    async def run_discovery_background(
        self,
        mission_id: str,
        keyword: str,
        limit: Optional[int] = None
    ) -> ScrapingManifest:
        """Background asynchronous runner for topic discovery and handle staging."""
        manifest = self.get_manifest(mission_id)
        if not manifest:
            manifest = self.init_mission(keyword)

        cfg = master_config_mgr.current
        art_limit = limit or cfg.default_article_limit
        logger.info(f"Executing discovery for mission '{mission_id}' ('{keyword}', limit: {art_limit})")

        try:
            discovery_result = await self.news_client.discover_topic(
                topic=keyword,
                limit=art_limit,
                concurrency=cfg.ingestion_concurrency
            )
        except Exception as exc:
            logger.warning(f"Discovery query encountered warning: {exc}. Extracting all available handles from DB.")
            discovery_result = {"status": "partial", "error": str(exc)}

        # Fetch all resolved social handles and entities from news agent DB
        try:
            handles = await self.news_client.fetch_handles()
        except Exception:
            handles = []
        try:
            entities = await self.news_client.fetch_entities()
        except Exception:
            entities = []
        entity_map = {e.get("entity_id"): e for e in entities if isinstance(e, dict)}

        # Default parameters from master configuration
        default_params = ScrapeParameters(
            max_posts=cfg.default_max_posts,
            max_comments=cfg.default_max_comments,
            download_media=cfg.download_media,
            workers=cfg.default_concurrency,
            pacing=cfg.pacing_preset,
            proxy_url=cfg.default_proxy_url
        )

        # Stage candidate accounts into the Manifest
        staged_accounts: List[AccountTarget] = []
        seen_keys = set()

        for h in handles:
            if not isinstance(h, dict):
                continue

            platform = str(h.get("platform", "x")).lower()
            handle_name = str(h.get("handle_name", "")).strip().lstrip("@").rstrip("/")
            if not handle_name:
                continue

            key = (platform, handle_name.lower())
            if key in seen_keys:
                continue
            seen_keys.add(key)

            ent_id = h.get("entity_id")
            entity_data = entity_map.get(ent_id, {})
            ent_name = entity_data.get("canonical_name") or h.get("entity_name") or handle_name
            ent_type = entity_data.get("entity_type") or "PERSON"

            conf_score = float(h.get("confidence_score") or 0.75)
            conf_tier = str(h.get("confidence_tier") or ("A" if conf_score >= 0.85 else "B"))
            evidence = h.get("evidence_snippet") or f"Discovered for entity {ent_name}"

            target = AccountTarget.create(
                entity_name=ent_name,
                platform=platform,
                handle=handle_name,
                profile_url=h.get("profile_url") or f"https://{platform}.com/{handle_name}",
                confidence_score=conf_score,
                confidence_tier=conf_tier,
                discovery_evidence=evidence,
                entity_type=ent_type,
                entity_id=ent_id,
                default_params=default_params
            )
            target.authorized_to_scrape = False
            staged_accounts.append(target)

        manifest.accounts = staged_accounts
        manifest.status = MissionStatus.STAGED_AWAITING_AUTHORIZATION
        manifest.metadata = {
            "discovery_metrics": discovery_result.get("metrics", {}),
            "clusters_count": len(discovery_result.get("clusters", [])),
            "total_entities_found": len(discovery_result.get("entities", []))
        }
        self.save_manifest(manifest)
        logger.info(f"Discovery complete for mission '{mission_id}'. Staged {len(staged_accounts)} accounts.")
        return manifest

    async def create_mission_from_topic(
        self,
        keyword: str,
        article_limit: Optional[int] = None
    ) -> ScrapingManifest:
        """
        Stage 1: Trigger news discovery in news_aggregator_agent and stage candidate accounts.
        The Human Command Gate is strictly enforced (authorized_to_scrape = False).
        """
        manifest = self.init_mission(keyword)
        return await self.run_discovery_background(manifest.mission_id, keyword, article_limit)

        self.save_manifest(manifest)
        logger.info(f"Staged {len(staged_accounts)} candidate accounts for mission '{manifest.mission_id}'")
        return manifest

    def add_custom_target(
        self,
        mission_id: str,
        entity_name: str,
        platform: str,
        handle: str,
        profile_url: Optional[str] = None
    ) -> ScrapingManifest:
        """Manually inject an operator-specified account target into the manifest."""
        manifest = self.get_manifest(mission_id)
        if not manifest:
            raise ValueError(f"Mission '{mission_id}' not found")

        cfg = master_config_mgr.current
        default_params = ScrapeParameters(
            max_posts=cfg.default_max_posts,
            max_comments=cfg.default_max_comments,
            download_media=cfg.download_media,
            workers=cfg.default_concurrency,
            pacing=cfg.pacing_preset
        )

        target = AccountTarget.create(
            entity_name=entity_name,
            platform=platform,
            handle=handle,
            profile_url=profile_url or f"https://{platform.lower()}.com/{handle}",
            confidence_score=1.0,
            confidence_tier="A",
            discovery_evidence="Manually injected by Operator",
            default_params=default_params
        )
        target.authorized_to_scrape = True
        target.scrape_status = TargetScrapeStatus.AUTHORIZED
        manifest.accounts.append(target)
        self.save_manifest(manifest)
        return manifest

    def authorize_accounts(
        self,
        mission_id: str,
        authorized_account_ids: List[str],
        parameter_overrides: Optional[Dict[str, Dict[str, Any]]] = None
    ) -> ScrapingManifest:
        """
        Stage 2: The Human Command Gate.
        Operator confirms exactly which accounts may be scraped, setting parameter overrides.
        """
        manifest = self.get_manifest(mission_id)
        if not manifest:
            raise ValueError(f"Mission '{mission_id}' not found")

        auth_set = set(authorized_account_ids)
        overrides = parameter_overrides or {}

        for acc in manifest.accounts:
            if acc.id in auth_set:
                acc.authorized_to_scrape = True
                acc.scrape_status = TargetScrapeStatus.AUTHORIZED
                if acc.id in overrides:
                    current_params = acc.scrape_parameters.model_dump()
                    current_params.update(overrides[acc.id])
                    acc.scrape_parameters = ScrapeParameters(**current_params)
            else:
                acc.authorized_to_scrape = False
                acc.scrape_status = TargetScrapeStatus.SKIPPED

        manifest.status = MissionStatus.STAGED_AWAITING_AUTHORIZATION
        self.save_manifest(manifest)
        logger.info(f"Operator authorized {manifest.total_accounts_authorized} accounts in mission '{mission_id}'")
        return manifest

    async def execute_fleet_mission(
        self,
        mission_id: str
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Stage 3: Swarm Execution.
        Dispatches authorized accounts to Osam ScrapeFleet and tracks progress.
        """
        manifest = self.get_manifest(mission_id)
        if not manifest:
            yield {"error": f"Mission '{mission_id}' not found"}
            return

        authorized_targets = [a for a in manifest.accounts if a.authorized_to_scrape]
        if not authorized_targets:
            yield {"error": "No accounts have been authorized for scraping by the operator."}
            return

        manifest.status = MissionStatus.SCRAPING
        self.save_manifest(manifest)

        yield {
            "event": "SCRAPING_STARTED",
            "mission_id": mission_id,
            "total_authorized": len(authorized_targets),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

        # Dispatch jobs to Osam
        active_jobs: Dict[str, AccountTarget] = {}

        for target in authorized_targets:
            try:
                target.scrape_status = TargetScrapeStatus.RUNNING
                res = await self.osam_client.dispatch_scrape(
                    platform=target.platform,
                    target=target.handle,
                    max_posts=target.scrape_parameters.max_posts,
                    max_comments=target.scrape_parameters.max_comments,
                    download_media=target.scrape_parameters.download_media,
                    concurrency=target.scrape_parameters.workers,
                    pacing=target.scrape_parameters.pacing,
                    proxy=target.scrape_parameters.proxy_url,
                    scrape_stories=target.scrape_parameters.scrape_stories,
                    scrape_highlights=target.scrape_parameters.scrape_highlights
                )
                job_id = res.get("job_id")
                target.job_id = job_id
                if job_id:
                    active_jobs[job_id] = target

                yield {
                    "event": "TARGET_DISPATCHED",
                    "target_id": target.id,
                    "platform": target.platform,
                    "handle": target.handle,
                    "job_id": job_id
                }
            except Exception as e:
                logger.error(f"Failed to dispatch {target.platform}/@{target.handle}: {e}")
                target.scrape_status = TargetScrapeStatus.FAILED
                target.error_message = str(e)
                yield {
                    "event": "TARGET_DISPATCH_FAILED",
                    "target_id": target.id,
                    "platform": target.platform,
                    "handle": target.handle,
                    "error": str(e)
                }

        self.save_manifest(manifest)

        # Monitor active jobs in Osam
        poll_interval = 2.0
        while active_jobs:
            await asyncio.sleep(poll_interval)
            finished_job_ids = []

            for job_id, target in list(active_jobs.items()):
                job_info = await self.osam_client.get_job(job_id)
                if not job_info:
                    continue

                status = job_info.get("status")
                stats = job_info.get("stats", {})

                target.posts_scraped = stats.get("posts_scraped", target.posts_scraped)
                target.comments_scraped = stats.get("comments_scraped", target.comments_scraped)
                target.media_downloaded = stats.get("media_downloaded", target.media_downloaded)

                if status in ("finished", "completed"):
                    target.scrape_status = TargetScrapeStatus.COMPLETED
                    target.scraped_at = datetime.now(timezone.utc)
                    finished_job_ids.append(job_id)
                    yield {
                        "event": "TARGET_COMPLETED",
                        "target_id": target.id,
                        "platform": target.platform,
                        "handle": target.handle,
                        "stats": stats
                    }
                elif status in ("failed", "error", "stopped"):
                    target.scrape_status = TargetScrapeStatus.FAILED
                    target.error_message = job_info.get("error") or "Job stopped or failed"
                    finished_job_ids.append(job_id)
                    yield {
                        "event": "TARGET_FAILED",
                        "target_id": target.id,
                        "platform": target.platform,
                        "handle": target.handle,
                        "error": target.error_message
                    }

            for jid in finished_job_ids:
                active_jobs.pop(jid, None)

            self.save_manifest(manifest)

        manifest.status = MissionStatus.COMPLETED
        self.save_manifest(manifest)

        yield {
            "event": "MISSION_COMPLETED",
            "mission_id": mission_id,
            "total_scraped": manifest.total_accounts_scraped,
            "total_posts": manifest.total_posts_captured,
            "total_comments": manifest.total_comments_captured,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
