"""Time-series metrics and recent network events API endpoints."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.database.session import get_db
from app.models.models import Device, MonitoringMetric, NetworkEvent, User
from app.schemas.schemas import MetricOut

router = APIRouter(tags=["metrics"])


@router.get("/metrics", response_model=list[MetricOut])
async def get_metrics(
    device_id: int | None = None,
    minutes: int = Query(default=30, ge=1, le=1440),
    limit: int = Query(default=300, ge=1, le=2000),
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    since = datetime.now(timezone.utc) - timedelta(minutes=minutes)
    stmt = select(MonitoringMetric).where(MonitoringMetric.recorded_at >= since)
    if device_id is not None:
        stmt = stmt.where(MonitoringMetric.device_id == device_id)
    stmt = stmt.order_by(desc(MonitoringMetric.recorded_at)).limit(limit)
    res = await db.execute(stmt)
    rows = list(res.scalars().all())
    rows.reverse()
    return rows


@router.get("/events")
async def get_network_events(
    limit: int = Query(default=50, ge=1, le=300),
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(NetworkEvent).order_by(desc(NetworkEvent.created_at)).limit(limit)
    )
    events = list(res.scalars().all())
    return [
        {
            "id": e.id,
            "device_id": e.device_id,
            "event_type": e.event_type,
            "severity": e.severity,
            "source": e.source,
            "message": e.message,
            "details_json": e.details_json,
            "is_lab_simulation": e.is_lab_simulation,
            "created_at": e.created_at,
        }
        for e in events
    ]


@router.get("/overview/summary")
async def get_overview_summary(
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from app.models.models import Alert
    from app.monitoring.engine import monitoring_engine

    devices = list((await db.execute(select(Device))).scalars().all())
    active_alerts = list(
        (await db.execute(select(Alert).where(Alert.status.in_(["active", "acknowledged"])))).scalars().all()
    )

    online = sum(1 for d in devices if d.status == "online")
    warning = sum(1 for d in devices if d.status == "warning")
    critical = sum(1 for d in devices if d.status == "critical")
    offline = sum(1 for d in devices if d.status == "offline")
    unknown = sum(1 for d in devices if d.status == "unknown")

    latencies = [d.avg_latency_ms for d in devices if d.avg_latency_ms is not None]
    losses = [d.packet_loss_pct for d in devices if d.packet_loss_pct is not None]

    return {
        "total_devices": len(devices),
        "online_devices": online,
        "warning_devices": warning,
        "critical_devices": critical,
        "offline_devices": offline,
        "unknown_devices": unknown,
        "active_alerts": len(active_alerts),
        "avg_latency_ms": round(sum(latencies) / len(latencies), 2) if latencies else None,
        "avg_packet_loss_pct": round(sum(losses) / len(losses), 2) if losses else None,
        "engine": monitoring_engine.status_summary,
    }
