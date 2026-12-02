"""Rule-based Network Fault Detection Engine with consecutive failure gating and auto-resolution."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ws_manager import ws_manager
from app.models.models import (
    Alert,
    Device,
    Incident,
    NetworkEvent,
    SimulationRun,
)
from app.schemas.schemas import ThresholdConfig


async def _get_open_alert(db: AsyncSession, device_id: int, category: str) -> Optional[Alert]:
    res = await db.execute(
        select(Alert).where(
            Alert.device_id == device_id,
            Alert.category == category,
            Alert.status.in_(["active", "acknowledged"]),
        )
    )
    return res.scalar_one_or_none()


async def _get_open_incident(db: AsyncSession, device_id: int, category: str) -> Optional[Incident]:
    res = await db.execute(
        select(Incident).where(
            Incident.device_id == device_id,
            Incident.category == category,
            Incident.status.in_(["open", "acknowledged"]),
        )
    )
    return res.scalar_one_or_none()


async def _is_active_lab_sim(db: AsyncSession, device_id: int) -> Optional[SimulationRun]:
    res = await db.execute(
        select(SimulationRun)
        .where(
            SimulationRun.target_device_id == device_id,
            SimulationRun.status == "active",
        )
        .order_by(SimulationRun.injected_at.desc())
        .limit(1)
    )
    return res.scalar_one_or_none()


async def raise_or_update_fault(
    db: AsyncSession,
    device: Device,
    category: str,
    severity: str,
    title: str,
    description: str,
    metric_value: Optional[float],
    threshold_value: Optional[float],
    consecutive_required: int,
    failure_counters: Dict[tuple[int, str], int],
) -> Optional[Alert]:
    """Increment consecutive breach counter; create single incident & alert once threshold is met."""
    key = (device.id, category)
    failure_counters[key] = failure_counters.get(key, 0) + 1
    now = datetime.now(timezone.utc)
    active_sim = await _is_active_lab_sim(db, device.id)
    if active_sim and active_sim.detected_at is None:
        active_sim.detected_at = now
    if failure_counters[key] < consecutive_required:
        return None

    is_sim = active_sim is not None

    existing_alert = await _get_open_alert(db, device.id, category)
    if existing_alert:
        # Escalate warning -> critical if severity increased, without creating a duplicate alert
        if existing_alert.severity == "warning" and severity == "critical":
            existing_alert.severity = "critical"
            existing_alert.metric_value = metric_value
            existing_alert.threshold_value = threshold_value
            existing_alert.description = description
            inc = await _get_open_incident(db, device.id, category)
            if inc:
                inc.severity = "critical"
                inc.consecutive_triggers += 1
            await ws_manager.broadcast(
                "alert_event",
                {"action": "escalated", "alert_id": existing_alert.id, "device_id": device.id, "severity": "critical"},
            )
        return existing_alert

    incident = Incident(
        device_id=device.id,
        category=category,
        title=title,
        severity=severity,
        status="open",
        consecutive_triggers=failure_counters[key],
        is_lab_simulation=is_sim,
        started_at=now,
    )
    db.add(incident)
    await db.flush()

    alert = Alert(
        incident_id=incident.id,
        device_id=device.id,
        device_name=device.name,
        ip_address=device.ip_address,
        category=category,
        severity=severity,
        status="active",
        title=title,
        description=description,
        metric_value=metric_value,
        threshold_value=threshold_value,
        is_lab_simulation=is_sim,
        detected_at=now,
    )
    db.add(alert)
    await db.flush()

    db.add(
        NetworkEvent(
            device_id=device.id,
            event_type="alert_new",
            severity=severity,
            source="fault_engine",
            message=f"[{severity.upper()}] {device.name} ({device.ip_address}): {title}",
            details_json={"category": category, "metric_value": metric_value, "threshold_value": threshold_value},
            is_lab_simulation=is_sim,
            created_at=now,
        )
    )

    if active_sim:
        if active_sim.detected_at is None:
            active_sim.detected_at = now
        if active_sim.alert_generated_at is None:
            active_sim.alert_generated_at = now

    await ws_manager.broadcast(
        "alert_event",
        {
            "action": "created",
            "alert_id": alert.id,
            "device_id": device.id,
            "device_name": device.name,
            "severity": severity,
            "category": category,
            "title": title,
            "is_lab_simulation": is_sim,
        },
    )
    return alert


async def clear_fault(
    db: AsyncSession,
    device: Device,
    category: str,
    failure_counters: Dict[tuple[int, str], int],
) -> None:
    """Reset consecutive failure counter and auto-resolve open alert/incident when metric recovers."""
    failure_counters[(device.id, category)] = 0
    existing_alert = await _get_open_alert(db, device.id, category)
    if not existing_alert:
        return

    now = datetime.now(timezone.utc)
    existing_alert.status = "resolved"
    existing_alert.resolved_at = now

    inc = await _get_open_incident(db, device.id, category)
    if inc:
        inc.status = "resolved"
        inc.resolved_at = now

    db.add(
        NetworkEvent(
            device_id=device.id,
            event_type="alert_resolved",
            severity="info",
            source="fault_engine",
            message=f"[RESOLVED] {device.name} ({device.ip_address}): {existing_alert.title}",
            details_json={"category": category, "alert_id": existing_alert.id},
            is_lab_simulation=existing_alert.is_lab_simulation,
            created_at=now,
        )
    )

    await ws_manager.broadcast(
        "alert_event",
        {
            "action": "resolved",
            "alert_id": existing_alert.id,
            "device_id": device.id,
            "device_name": device.name,
            "category": category,
        },
    )


async def evaluate_device_faults(
    db: AsyncSession,
    device: Device,
    thresholds: ThresholdConfig,
    failure_counters: Dict[tuple[int, str], int],
    *,
    is_reachable: bool,
    latency_ms: Optional[float],
    packet_loss_pct: Optional[float],
    failed_ports: List[int],
    dns_failed: bool,
    agent_failed: bool,
    interface_issues: List[Dict[str, Any]],
) -> str:
    """Evaluate all 9 fault detection rules for a device and return derived device status."""
    consec = thresholds.consecutive_failures_threshold
    derived_status = "online"

    # 1. Device unreachable
    if not is_reachable:
        await raise_or_update_fault(
            db,
            device,
            category="device_unreachable",
            severity="critical",
            title=f"Device {device.name} unreachable",
            description=f"ICMP echo probes to {device.ip_address} received 0 responses (100% packet loss).",
            metric_value=100.0,
            threshold_value=0.0,
            consecutive_required=consec,
            failure_counters=failure_counters,
        )
        return "offline"
    else:
        await clear_fault(db, device, "device_unreachable", failure_counters)

    # 2. High latency
    if latency_ms is not None and latency_ms > thresholds.latency_critical_ms:
        derived_status = "critical"
        await raise_or_update_fault(
            db,
            device,
            category="high_latency",
            severity="critical",
            title=f"Critical latency on {device.name}",
            description=f"ICMP RTT {latency_ms:.1f} ms exceeds critical threshold {thresholds.latency_critical_ms} ms.",
            metric_value=latency_ms,
            threshold_value=thresholds.latency_critical_ms,
            consecutive_required=consec,
            failure_counters=failure_counters,
        )
    elif latency_ms is not None and latency_ms > thresholds.latency_warning_ms:
        if derived_status == "online":
            derived_status = "warning"
        await raise_or_update_fault(
            db,
            device,
            category="high_latency",
            severity="warning",
            title=f"Elevated latency on {device.name}",
            description=f"ICMP RTT {latency_ms:.1f} ms exceeds warning threshold {thresholds.latency_warning_ms} ms.",
            metric_value=latency_ms,
            threshold_value=thresholds.latency_warning_ms,
            consecutive_required=consec,
            failure_counters=failure_counters,
        )
    else:
        await clear_fault(db, device, "high_latency", failure_counters)

    # 3. Packet loss
    if packet_loss_pct is not None and packet_loss_pct > thresholds.packet_loss_critical_pct:
        derived_status = "critical"
        await raise_or_update_fault(
            db,
            device,
            category="packet_loss",
            severity="critical",
            title=f"Critical packet loss on {device.name}",
            description=f"Packet loss {packet_loss_pct:.1f}% exceeds critical threshold {thresholds.packet_loss_critical_pct}%.",
            metric_value=packet_loss_pct,
            threshold_value=thresholds.packet_loss_critical_pct,
            consecutive_required=consec,
            failure_counters=failure_counters,
        )
    elif packet_loss_pct is not None and packet_loss_pct > thresholds.packet_loss_warning_pct:
        if derived_status == "online":
            derived_status = "warning"
        await raise_or_update_fault(
            db,
            device,
            category="packet_loss",
            severity="warning",
            title=f"Packet loss detected on {device.name}",
            description=f"Packet loss {packet_loss_pct:.1f}% exceeds warning threshold {thresholds.packet_loss_warning_pct}%.",
            metric_value=packet_loss_pct,
            threshold_value=thresholds.packet_loss_warning_pct,
            consecutive_required=consec,
            failure_counters=failure_counters,
        )
    else:
        await clear_fault(db, device, "packet_loss", failure_counters)

    # 4. TCP service unavailable
    if failed_ports:
        derived_status = "critical"
        await raise_or_update_fault(
            db,
            device,
            category="tcp_service_unavailable",
            severity="critical",
            title=f"TCP service port(s) {failed_ports} unreachable on {device.name}",
            description=f"Monitored TCP port(s) {failed_ports} failed connection handshake on {device.ip_address}.",
            metric_value=float(failed_ports[0]),
            threshold_value=None,
            consecutive_required=consec,
            failure_counters=failure_counters,
        )
    else:
        await clear_fault(db, device, "tcp_service_unavailable", failure_counters)

    # 5. DNS resolution failure (when device hosts DNS port 53)
    if dns_failed:
        derived_status = "critical"
        await raise_or_update_fault(
            db,
            device,
            category="dns_failure",
            severity="critical",
            title=f"DNS resolution failure via {device.name}",
            description=f"DNS query to {device.ip_address}:53 failed or timed out.",
            metric_value=1.0,
            threshold_value=0.0,
            consecutive_required=consec,
            failure_counters=failure_counters,
        )
    else:
        await clear_fault(db, device, "dns_failure", failure_counters)

    # 6. Monitoring agent unavailable
    if agent_failed:
        if derived_status == "online":
            derived_status = "warning"
        await raise_or_update_fault(
            db,
            device,
            category="agent_unavailable",
            severity="critical",
            title=f"Monitoring agent unavailable on {device.name}",
            description=f"Telemetry agent endpoint {device.agent_url} failed health/metrics collection.",
            metric_value=0.0,
            threshold_value=1.0,
            consecutive_required=consec,
            failure_counters=failure_counters,
        )
    else:
        await clear_fault(db, device, "agent_unavailable", failure_counters)

    # 7, 8, 9. Interface down, high utilization, abnormal interface errors
    down_ifaces = [i for i in interface_issues if i["type"] == "down"]
    high_util_ifaces = [i for i in interface_issues if i["type"] == "utilization"]
    err_ifaces = [i for i in interface_issues if i["type"] == "errors"]

    if down_ifaces:
        derived_status = "critical"
        names = ", ".join(i["name"] for i in down_ifaces)
        await raise_or_update_fault(
            db,
            device,
            category="interface_down",
            severity="critical",
            title=f"Interface down on {device.name}: {names}",
            description=f"Operational status reported DOWN for interface(s): {names}.",
            metric_value=0.0,
            threshold_value=1.0,
            consecutive_required=consec,
            failure_counters=failure_counters,
        )
    else:
        await clear_fault(db, device, "interface_down", failure_counters)

    if high_util_ifaces:
        max_u = max(i["value"] for i in high_util_ifaces)
        sev = "critical" if max_u > thresholds.utilization_critical_pct else "warning"
        if sev == "critical" or derived_status == "online":
            derived_status = sev
        await raise_or_update_fault(
            db,
            device,
            category="high_utilization",
            severity=sev,
            title=f"High interface utilization ({max_u:.1f}%) on {device.name}",
            description=f"Interface utilization reached {max_u:.1f}% on {high_util_ifaces[0]['name']}.",
            metric_value=max_u,
            threshold_value=thresholds.utilization_critical_pct if sev == "critical" else thresholds.utilization_warning_pct,
            consecutive_required=consec,
            failure_counters=failure_counters,
        )
    else:
        await clear_fault(db, device, "high_utilization", failure_counters)

    if err_ifaces:
        if derived_status == "online":
            derived_status = "warning"
        max_e = max(i["value"] for i in err_ifaces)
        await raise_or_update_fault(
            db,
            device,
            category="interface_errors",
            severity="warning",
            title=f"Abnormal interface errors on {device.name}",
            description=f"Interface {err_ifaces[0]['name']} recorded +{max_e} packet errors/discards.",
            metric_value=float(max_e),
            threshold_value=float(thresholds.interface_errors_warning),
            consecutive_required=consec,
            failure_counters=failure_counters,
        )
    else:
        await clear_fault(db, device, "interface_errors", failure_counters)

    return derived_status
