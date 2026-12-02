"""Traffic analysis (optional Scapy packet capture) API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_client_ip, get_current_user, require_roles
from app.database.session import get_db
from app.models.models import AuditLog, User
from app.monitoring.traffic import traffic_analyzer

router = APIRouter(prefix="/traffic", tags=["traffic"])


class CaptureToggleRequest(BaseModel):
    enabled: bool
    interface: str = "eth0"


@router.get("/stats")
async def get_traffic_stats(_: User = Depends(get_current_user)):
    return traffic_analyzer.snapshot()


@router.post("/capture")
async def toggle_capture(
    payload: CaptureToggleRequest,
    request: Request,
    user: User = Depends(require_roles("admin", "operator")),
    db: AsyncSession = Depends(get_db),
):
    if payload.enabled:
        snap = traffic_analyzer.start(interface=payload.interface)
    else:
        snap = traffic_analyzer.stop()
    db.add(
        AuditLog(
            user_id=user.id,
            username=user.username,
            action="traffic.capture_toggle",
            target=payload.interface,
            details_json={"enabled": payload.enabled},
            ip_address=get_client_ip(request),
        )
    )
    await db.commit()
    return snap


@router.post("/reset")
async def reset_traffic_stats(
    _: User = Depends(require_roles("admin", "operator")),
):
    return traffic_analyzer.reset()
