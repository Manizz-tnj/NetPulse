"""Alert and incident management API endpoints."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_client_ip, get_current_user, require_roles
from app.core.ws_manager import ws_manager
from app.database.session import get_db
from app.models.models import Alert, AuditLog, Incident, NetworkEvent, User
from app.schemas.schemas import AlertOut, AlertPatchRequest

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("", response_model=list[AlertOut])
async def list_alerts(
    severity: str | None = None,
    status_filter: str | None = None,
    device_id: int | None = None,
    search: str | None = None,
    limit: int = 200,
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Alert).order_by(desc(Alert.detected_at)).limit(min(limit, 500))
    if severity:
        stmt = stmt.where(Alert.severity == severity)
    if status_filter:
        stmt = stmt.where(Alert.status == status_filter)
    if device_id is not None:
        stmt = stmt.where(Alert.device_id == device_id)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            (Alert.title.ilike(pattern))
            | (Alert.description.ilike(pattern))
            | (Alert.device_name.ilike(pattern))
            | (Alert.ip_address.ilike(pattern))
        )
    res = await db.execute(stmt)
    return list(res.scalars().all())


@router.patch("/{alert_id}", response_model=AlertOut)
async def patch_alert(
    alert_id: int,
    payload: AlertPatchRequest,
    request: Request,
    user: User = Depends(require_roles("admin", "operator")),
    db: AsyncSession = Depends(get_db),
):
    alert = (await db.execute(select(Alert).where(Alert.id == alert_id))).scalar_one_or_none()
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")

    now = datetime.now(timezone.utc)
    if payload.action == "acknowledge":
        alert.status = "acknowledged"
        alert.acknowledged_at = now
        alert.acknowledged_by = user.username
        if alert.incident_id:
            inc = (await db.execute(select(Incident).where(Incident.id == alert.incident_id))).scalar_one_or_none()
            if inc and inc.status == "open":
                inc.status = "acknowledged"
                inc.acknowledged_at = now
                inc.acknowledged_by = user.username
    elif payload.action == "resolve":
        alert.status = "resolved"
        alert.resolved_at = now
        if alert.incident_id:
            inc = (await db.execute(select(Incident).where(Incident.id == alert.incident_id))).scalar_one_or_none()
            if inc:
                inc.status = "resolved"
                inc.resolved_at = now
        db.add(
            NetworkEvent(
                device_id=alert.device_id,
                event_type="alert_resolved",
                severity="info",
                source="operator",
                message=f"Alert #{alert.id} manually resolved by {user.username}: {alert.title}",
                is_lab_simulation=alert.is_lab_simulation,
                created_at=now,
            )
        )

    db.add(
        AuditLog(
            user_id=user.id,
            username=user.username,
            action=f"alerts.{payload.action}",
            target=str(alert.id),
            ip_address=get_client_ip(request),
        )
    )
    await db.commit()
    await db.refresh(alert)
    await ws_manager.broadcast(
        "alert_event",
        {"action": payload.action, "alert_id": alert.id, "status": alert.status},
    )
    return alert
