"""
Admin API Routes — FastAPI endpoints for the admin panel.
Handles targets CRUD, scan management, user management, and dashboard stats.
"""
import os
import sys
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select, func, delete
from sqlalchemy.ext.asyncio import AsyncSession

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from app.db.database import get_db
from app.db.schemas import User, Target, ScanResult, ScanLog, ScanStatus, UserRole, PlatformType
from app.admin.auth import (
    get_current_user, require_role,
    UserCreate, UserLogin, TokenResponse, UserResponse,
    register_user, authenticate_user, hash_password,
)

router = APIRouter(prefix="/api", tags=["Admin"])


# ─── Pydantic Schemas ────────────────────────────────────────────────────────

class TargetCreate(BaseModel):
    url: str
    platform: str = "web"
    label: Optional[str] = None
    schedule_cron: Optional[str] = None


class TargetResponse(BaseModel):
    id: str
    url: str
    platform: str
    label: Optional[str]
    is_active: bool
    schedule_cron: Optional[str]
    created_at: str
    created_by: Optional[str]


class ScanTrigger(BaseModel):
    target_id: Optional[str] = None
    url: Optional[str] = None  # Adhoc URL scan


class ScanResultResponse(BaseModel):
    id: str
    source_url: Optional[str]
    platform: Optional[str]
    content_type: Optional[str]
    title: Optional[str]
    threat_score: float
    status: str
    created_at: str
    completed_at: Optional[str]
    duration_seconds: Optional[float]


class DashboardStats(BaseModel):
    total_users: int
    total_targets: int
    total_scans: int
    completed_scans: int
    failed_scans: int
    avg_threat_score: float
    high_threat_count: int
    recent_scans: list[dict]


# ─── Auth Routes ──────────────────────────────────────────────────────────────

@router.post("/auth/register", response_model=TokenResponse)
async def api_register(data: UserCreate, db: AsyncSession = Depends(get_db)):
    user = await register_user(db, data)
    from app.admin.auth import create_access_token
    token = create_access_token({"sub": str(user.id), "role": user.role.value})
    return TokenResponse(
        access_token=token,
        role=user.role.value,
        username=user.username,
        expires_in=1440,
    )


@router.post("/auth/login", response_model=TokenResponse)
async def api_login(data: UserLogin, db: AsyncSession = Depends(get_db)):
    user, token = await authenticate_user(db, data)
    return TokenResponse(
        access_token=token,
        role=user.role.value,
        username=user.username,
        expires_in=1440,
    )


@router.get("/auth/me", response_model=UserResponse)
async def api_me(current_user: User = Depends(get_current_user)):
    return UserResponse(
        id=str(current_user.id),
        username=current_user.username,
        email=current_user.email,
        role=current_user.role.value,
        is_active=current_user.is_active,
        created_at=current_user.created_at.isoformat(),
    )


# ─── User Management (Superuser only) ────────────────────────────────────────

@router.get("/users")
async def list_users(
    current_user: User = Depends(require_role(UserRole.SUPERUSER)),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).order_by(User.created_at.desc()))
    users = result.scalars().all()
    return [
        UserResponse(
            id=str(u.id), username=u.username, email=u.email,
            role=u.role.value, is_active=u.is_active,
            created_at=u.created_at.isoformat(),
        ) for u in users
    ]


@router.patch("/users/{user_id}/role")
async def update_user_role(
    user_id: str, role: str,
    current_user: User = Depends(require_role(UserRole.SUPERUSER)),
    db: AsyncSession = Depends(get_db),
):
    from app.admin.auth import get_user_by_id
    user = await get_user_by_id(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    try:
        user.role = UserRole(role)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid role: {role}")
    await db.commit()
    await db.refresh(user)
    return {"status": "updated", "user_id": user_id, "new_role": role}


@router.patch("/users/{user_id}/toggle")
async def toggle_user(
    user_id: str,
    current_user: User = Depends(require_role(UserRole.SUPERUSER)),
    db: AsyncSession = Depends(get_db),
):
    from app.admin.auth import get_user_by_id
    user = await get_user_by_id(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_active = not user.is_active
    await db.commit()
    await db.refresh(user)
    return {"status": "toggled", "is_active": user.is_active}


# ─── Target Management ───────────────────────────────────────────────────────

@router.get("/targets")
async def list_targets(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    platform: Optional[str] = None,
    active_only: bool = True,
):
    query = select(Target)
    if active_only:
        query = query.where(Target.is_active == True)
    if platform:
        query = query.where(Target.platform == platform)
    query = query.order_by(Target.created_at.desc())

    result = await db.execute(query)
    targets = result.scalars().all()
    return [
        TargetResponse(
            id=str(t.id), url=t.url, platform=t.platform.value if t.platform else "web",
            label=t.label, is_active=t.is_active, schedule_cron=t.schedule_cron,
            created_at=t.created_at.isoformat(), created_by=str(t.created_by) if t.created_by else None,
        ) for t in targets
    ]


@router.post("/targets", response_model=TargetResponse)
async def create_target(
    data: TargetCreate,
    current_user: User = Depends(require_role(UserRole.SUPERUSER, UserRole.ANALYST)),
    db: AsyncSession = Depends(get_db),
):
    try:
        platform = PlatformType(data.platform)
    except ValueError:
        platform = PlatformType.WEB

    target = Target(
        url=data.url,
        platform=platform,
        label=data.label,
        schedule_cron=data.schedule_cron,
        created_by=current_user.id,
    )
    db.add(target)
    await db.flush()

    return TargetResponse(
        id=str(target.id), url=target.url, platform=platform.value,
        label=target.label, is_active=True, schedule_cron=target.schedule_cron,
        created_at=target.created_at.isoformat(), created_by=str(current_user.id),
    )


@router.delete("/targets/{target_id}")
async def delete_target(
    target_id: str,
    current_user: User = Depends(require_role(UserRole.SUPERUSER)),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Target).where(Target.id == uuid.UUID(target_id)))
    target = result.scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=404, detail="Target not found")
    target.is_active = False  # Soft delete
    await db.commit()
    return {"status": "deleted", "target_id": target_id}


# ─── Scan Management ─────────────────────────────────────────────────────────

@router.post("/scans/trigger")
async def trigger_scan(
    data: ScanTrigger,
    current_user: User = Depends(require_role(UserRole.SUPERUSER, UserRole.ANALYST)),
    db: AsyncSession = Depends(get_db),
):
    """Trigger an OSINT scan via the LangGraph pipeline."""
    from app.graph.workflow import run_pipeline
    import asyncio

    target_uuid = None
    if data.target_id:
        try:
            target_uuid = uuid.UUID(str(data.target_id).strip())
        except (ValueError, TypeError):
            raise HTTPException(status_code=400, detail="Invalid target ID format")

    url = data.url
    if target_uuid and not url:
        result = await db.execute(select(Target).where(Target.id == target_uuid))
        target = result.scalar_one_or_none()
        if not target:
            raise HTTPException(status_code=404, detail="Target not found")
        url = target.url

    if not url or not url.strip():
        raise HTTPException(status_code=400, detail="No URL provided")

    from app.services.config_routes import is_safe_connection_target
    safe, reason = is_safe_connection_target(url)
    if not safe:
        raise HTTPException(status_code=400, detail=f"Target URL rejected by security policy: {reason}")

    scan_id = str(uuid.uuid4())

    # Create pending scan record
    scan = ScanResult(
        id=uuid.UUID(scan_id),
        target_id=target_uuid,
        triggered_by=current_user.id,
        status=ScanStatus.PENDING,
        source_url=url,
    )
    db.add(scan)
    await db.flush()
    await db.commit()

    # Run pipeline in background
    asyncio.create_task(run_pipeline(url, triggered_by=str(current_user.id), scan_id=scan_id))

    return {"status": "triggered", "scan_id": scan_id, "url": url}


@router.get("/scans")
async def list_scans(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    limit: int = Query(50, le=200),
    offset: int = 0,
    status_filter: Optional[str] = None,
    min_threat: Optional[float] = None,
):
    query = select(ScanResult).order_by(ScanResult.created_at.desc())

    if status_filter:
        try:
            query = query.where(ScanResult.status == ScanStatus(status_filter))
        except ValueError:
            pass

    if min_threat is not None:
        query = query.where(ScanResult.threat_score >= min_threat)

    query = query.offset(offset).limit(limit)
    result = await db.execute(query)
    scans = result.scalars().all()

    return [
        ScanResultResponse(
            id=str(s.id),
            source_url=s.source_url,
            platform=s.platform.value if s.platform else None,
            content_type=s.content_type,
            title=s.title,
            threat_score=s.threat_score or 0.0,
            status=s.status.value if s.status else "unknown",
            created_at=s.created_at.isoformat() if s.created_at else "",
            completed_at=s.completed_at.isoformat() if s.completed_at else None,
            duration_seconds=s.duration_seconds,
        ) for s in scans
    ]


@router.get("/scans/{scan_id}")
async def get_scan_detail(
    scan_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(ScanResult).where(ScanResult.id == uuid.UUID(scan_id)))
    scan = result.scalar_one_or_none()
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")

    # Get logs
    logs_result = await db.execute(
        select(ScanLog).where(ScanLog.scan_id == uuid.UUID(scan_id)).order_by(ScanLog.created_at)
    )
    logs = logs_result.scalars().all()

    return {
        "id": str(scan.id),
        "source_url": scan.source_url,
        "platform": scan.platform.value if scan.platform else None,
        "content_type": scan.content_type,
        "title": scan.title,
        "body_text": (scan.body_text or "")[:5000],  # Truncate for response
        "threat_score": scan.threat_score or 0.0,
        "status": scan.status.value if scan.status else "unknown",
        "content_json": scan.content_json,
        "network_intel": scan.network_intel,
        "media_refs": scan.media_refs,
        "created_at": scan.created_at.isoformat() if scan.created_at else "",
        "completed_at": scan.completed_at.isoformat() if scan.completed_at else None,
        "duration_seconds": scan.duration_seconds,
        "logs": [
            {
                "node": log.node_name,
                "status": log.status,
                "message": log.message,
                "duration_ms": log.duration_ms,
                "error": log.error,
                "created_at": log.created_at.isoformat(),
            }
            for log in logs
        ],
    }


# ─── Dashboard Stats ─────────────────────────────────────────────────────────

@router.get("/dashboard/stats", response_model=DashboardStats)
async def get_dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Count queries
    total_users = (await db.execute(select(func.count(User.id)))).scalar() or 0
    total_targets = (await db.execute(select(func.count(Target.id)))).scalar() or 0
    total_scans = (await db.execute(select(func.count(ScanResult.id)))).scalar() or 0

    completed_scans = (await db.execute(
        select(func.count(ScanResult.id)).where(ScanResult.status == ScanStatus.COMPLETED)
    )).scalar() or 0

    failed_scans = (await db.execute(
        select(func.count(ScanResult.id)).where(ScanResult.status == ScanStatus.FAILED)
    )).scalar() or 0

    avg_threat = (await db.execute(
        select(func.avg(ScanResult.threat_score)).where(ScanResult.threat_score.isnot(None))
    )).scalar() or 0.0

    high_threat = (await db.execute(
        select(func.count(ScanResult.id)).where(ScanResult.threat_score > 0.5)
    )).scalar() or 0

    # Recent scans
    recent_result = await db.execute(
        select(ScanResult).order_by(ScanResult.created_at.desc()).limit(10)
    )
    recent = recent_result.scalars().all()

    return DashboardStats(
        total_users=total_users,
        total_targets=total_targets,
        total_scans=total_scans,
        completed_scans=completed_scans,
        failed_scans=failed_scans,
        avg_threat_score=round(float(avg_threat), 3),
        high_threat_count=high_threat,
        recent_scans=[
            {
                "id": str(s.id),
                "url": s.source_url,
                "threat_score": s.threat_score or 0,
                "status": s.status.value if s.status else "unknown",
                "created_at": s.created_at.isoformat() if s.created_at else "",
            }
            for s in recent
        ],
    )
