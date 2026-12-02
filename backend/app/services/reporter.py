"""Reporting engine for availability, SLA performance, alerts, and simulation accuracy."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import (
    Alert,
    Device,
    MonitoringMetric,
    SimulationRun,
)


async def generate_comprehensive_report(db: AsyncSession, hours: int = 24) -> Dict[str, Any]:
    since = datetime.now(timezone.utc) - timedelta(hours=hours)

    devices_res = await db.execute(select(Device).order_by(Device.ip_address))
    devices = list(devices_res.scalars().all())

    device_summaries: List[Dict[str, Any]] = []
    for dev in devices:
        agg_res = await db.execute(
            select(
                func.count(MonitoringMetric.id),
                func.avg(MonitoringMetric.availability),
                func.avg(MonitoringMetric.latency_ms),
                func.max(MonitoringMetric.max_latency_ms),
                func.avg(MonitoringMetric.packet_loss_pct),
                func.avg(MonitoringMetric.in_bps),
                func.avg(MonitoringMetric.out_bps),
            ).where(
                MonitoringMetric.device_id == dev.id,
                MonitoringMetric.recorded_at >= since,
            )
        )
        cnt, avg_avail, avg_lat, max_lat, avg_loss, avg_in, avg_out = agg_res.one()

        alert_cnt_res = await db.execute(
            select(func.count(Alert.id)).where(
                Alert.device_id == dev.id,
                Alert.detected_at >= since,
            )
        )
        alert_count = alert_cnt_res.scalar() or 0

        device_summaries.append(
            {
                "device_id": dev.id,
                "name": dev.name,
                "ip_address": dev.ip_address,
                "device_type": dev.device_type,
                "current_status": dev.status,
                "sample_count": int(cnt or 0),
                "availability_pct": round(float(avg_avail), 2) if avg_avail is not None else None,
                "avg_latency_ms": round(float(avg_lat), 2) if avg_lat is not None else None,
                "max_latency_ms": round(float(max_lat), 2) if max_lat is not None else None,
                "avg_packet_loss_pct": round(float(avg_loss), 2) if avg_loss is not None else None,
                "avg_in_bps": round(float(avg_in), 2) if avg_in is not None else None,
                "avg_out_bps": round(float(avg_out), 2) if avg_out is not None else None,
                "alert_count": int(alert_count),
            }
        )

    sim_res = await db.execute(
        select(SimulationRun).order_by(SimulationRun.injected_at.desc()).limit(25)
    )
    sim_rows = []
    for s in sim_res.scalars().all():
        detection_delay = (
            round((s.detected_at - s.injected_at).total_seconds(), 2)
            if s.detected_at and s.injected_at
            else None
        )
        alert_delay = (
            round((s.alert_generated_at - s.injected_at).total_seconds(), 2)
            if s.alert_generated_at and s.injected_at
            else None
        )
        recovery_duration = (
            round((s.recovered_at - s.injected_at).total_seconds(), 2)
            if s.recovered_at and s.injected_at
            else None
        )
        accuracy = (
            "Detected & Alerted"
            if s.alert_generated_at
            else ("Detected (Pending Threshold)" if s.detected_at else "Active / Awaiting Poll")
        )
        sim_rows.append(
            {
                "id": s.id,
                "scenario_type": s.scenario_type,
                "target_container": s.target_container,
                "status": s.status,
                "injected_at": s.injected_at,
                "detected_at": s.detected_at,
                "alert_generated_at": s.alert_generated_at,
                "recovered_at": s.recovered_at,
                "detection_delay_seconds": detection_delay,
                "alert_delay_seconds": alert_delay,
                "recovery_duration_seconds": recovery_duration,
                "monitoring_accuracy": accuracy,
                "notes": s.accuracy_notes,
            }
        )

    alerts_res = await db.execute(
        select(Alert.severity, func.count(Alert.id))
        .where(Alert.detected_at >= since)
        .group_by(Alert.severity)
    )
    alert_breakdown = {sev: int(c) for sev, c in alerts_res.all()}

    return {
        "generated_at": datetime.now(timezone.utc),
        "window_hours": hours,
        "total_devices": len(devices),
        "alert_breakdown": alert_breakdown,
        "device_reports": device_summaries,
        "simulation_reports": sim_rows,
    }
