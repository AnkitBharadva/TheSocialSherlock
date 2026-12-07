"""
Storage Node — Persists normalized OSINT data to PostgreSQL.
Handles upsert (dedup by content hash), audit logging, and RBAC-aware insertion.
"""
import os
import sys
import time
import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from app.graph.state import PipelineState
from app.db.database import AsyncSessionLocal
from app.db.schemas import ScanResult, ScanLog, ScanStatus, PlatformType


# ─── Database Operations ─────────────────────────────────────────────────────

async def upsert_scan_result(session: AsyncSession, state: PipelineState) -> str:
    """
    Insert or update a scan result in PostgreSQL.
    Deduplicates by ID first, then content hash — if exists, updates metadata.
    """
    normalized = state.get("normalized_output", {})
    content_hash = state.get("content_hash", "")
    scan_id_str = state.get("scan_id", "")

    existing = None

    if scan_id_str:
        try:
            result = await session.execute(
                select(ScanResult).where(ScanResult.id == uuid.UUID(scan_id_str))
            )
            existing = result.scalar_one_or_none()
        except Exception:
            pass

    if not existing and content_hash:
        result = await session.execute(
            select(ScanResult).where(ScanResult.content_hash == content_hash)
        )
        existing = result.scalar_one_or_none()

    duration = state.get("processing_times", {})
    total_ms = sum(duration.values()) if duration else 0
    duration_sec = total_ms / 1000.0

    if existing:
        # Update existing record with fresh metadata
        existing.content_json = normalized
        existing.network_intel = normalized.get("network_intel")
        existing.threat_score = normalized.get("threat_score", 0.0)
        existing.status = ScanStatus.COMPLETED
        existing.completed_at = datetime.now(timezone.utc)
        existing.duration_seconds = duration_sec
        existing.max_depth_reached = state.get("max_depth_reached", 0)
        existing.spider_tree = state.get("spider_tree", {})

        # Update empty fields that were not populated during PENDING state
        if not existing.title and normalized.get("title"):
            existing.title = normalized.get("title", "")[:500]
        if not existing.body_text and normalized.get("body_text"):
            existing.body_text = normalized.get("body_text", "")[:50000]
        if not existing.content_type and normalized.get("content_type"):
            existing.content_type = normalized.get("content_type")
        
        # Don't overwrite platform attribute directly since it's an enum, but do set if None
        if not existing.platform and normalized.get("platform"):
            existing.platform = normalized.get("platform")

        if not existing.content_hash and content_hash:
            existing.content_hash = content_hash

        await session.flush()
        return str(existing.id)

    else:
        # Create new scan result
        new_result = ScanResult(
            id=uuid.UUID(scan_id_str) if scan_id_str else uuid.uuid4(),
            target_id=None,  # Will be linked if triggered from admin
            triggered_by=uuid.UUID(state.get("triggered_by")) if state.get("triggered_by") else None,
            status=ScanStatus.COMPLETED,
            content_json=normalized,
            source_url=normalized.get("source_url", ""),
            platform=(lambda p: (
                PlatformType(str(p).lower()) if p and hasattr(PlatformType, str(p).upper())
                else PlatformType.OTHER
            ))(normalized.get("platform")),
            content_type=normalized.get("content_type"),
            title=normalized.get("title", "")[:500],
            body_text=normalized.get("body_text", "")[:50000],
            threat_score=normalized.get("threat_score", 0.0),
            content_hash=content_hash,
            network_intel=normalized.get("network_intel"),
            media_refs=normalized.get("media_refs"),
            max_depth_reached=state.get("max_depth_reached", 0),
            spider_tree=state.get("spider_tree", {}),
            completed_at=datetime.now(timezone.utc),
            duration_seconds=duration_sec
        )

        session.add(new_result)
        await session.flush()
        return str(new_result.id)


async def save_scan_logs(session: AsyncSession, scan_id: str, logs: list[dict]):
    """Save all pipeline node logs as audit entries."""
    for log_entry in logs:
        scan_log = ScanLog(
            scan_id=uuid.UUID(scan_id),
            node_name=log_entry.get("node", "unknown"),
            status=log_entry.get("status", "unknown"),
            message=str(log_entry),
            duration_ms=log_entry.get("duration_ms"),
            error=log_entry.get("error"),
            log_metadata=log_entry,
        )
        session.add(scan_log)


# ─── LangGraph Node Function ─────────────────────────────────────────────────

async def storage_node(state: PipelineState) -> dict:
    """
    LangGraph node: Persist normalized data to PostgreSQL.
    Handles deduplication, audit logging, and error recovery.
    """
    start = time.time()

    try:
        async with AsyncSessionLocal() as session:
            async with session.begin():
                # Upsert the scan result
                result_id = await upsert_scan_result(session, state)

                # Save all pipeline logs
                logs = state.get("logs", [])
                if logs:
                    await save_scan_logs(session, result_id, logs)
                # Session commits automatically upon exiting session.begin()

        duration_ms = int((time.time() - start) * 1000)

        return {
            "scan_id": result_id,
            "processing_times": {"storage": duration_ms},
            "logs": [{
                "node": "storage",
                "status": "completed",
                "scan_id": result_id,
                "duration_ms": duration_ms,
            }],
        }

    except Exception as e:
        duration_ms = int((time.time() - start) * 1000)
        return {
            "errors": [f"Storage error: {str(e)}"],
            "processing_times": {"storage": duration_ms},
            "logs": [{"node": "storage", "status": "failed", "error": str(e)}],
        }
