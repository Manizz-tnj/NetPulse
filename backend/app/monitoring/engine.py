"""Continuous asynchronous network monitoring engine."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.alerts.detector import evaluate_device_faults
from app.core.config import get_settings
from app.core.security import decrypt_secret
from app.core.ws_manager import ws_manager
from app.database.session import AsyncSessionLocal
from app.models.models import (
    Device,
    Interface,
    MonitoringConfiguration,
    MonitoringMetric,
    NetworkEvent,
    SimulationRun,
    SnmpCredential,
)
from app.monitoring.icmp import PingStats, probe_icmp
from app.monitoring.probes import AgentTelemetryResult, fetch_agent_telemetry, probe_dns, probe_tcp_port
from app.monitoring.snmp import SnmpPollResult, poll_snmp_device
from app.monitoring.traffic import traffic_analyzer
from app.schemas.schemas import ThresholdConfig


@dataclass
class DeviceProbeBundle:
    device_id: int
    ping: PingStats
    failed_ports: List[int] = field(default_factory=list)
    tcp_rtts: List[float] = field(default_factory=list)
    dns_rtt: Optional[float] = None
    dns_failed: bool = False
    snmp: Optional[SnmpPollResult] = None
    agent: Optional[AgentTelemetryResult] = None
    agent_failed: bool = False


class MonitoringEngine:
    def __init__(self) -> None:
        self._task: Optional[asyncio.Task] = None
        self._running = False
        self._last_cycle_at: Optional[datetime] = None
        self._last_error: Optional[str] = None
        self._cycle_count = 0
        self._failure_counters: Dict[tuple[int, str], int] = {}
        self._prev_iface_counters: Dict[tuple[int, int], tuple[float, int, int]] = {}

    @property
    def status_summary(self) -> Dict[str, Any]:
        return {
            "running": self._running,
            "last_update": self._last_cycle_at.isoformat() if self._last_cycle_at else None,
            "cycle_count": self._cycle_count,
            "last_error": self._last_error,
        }

    async def get_thresholds(self, db: AsyncSession) -> ThresholdConfig:
        res = await db.execute(
            select(MonitoringConfiguration).where(MonitoringConfiguration.key == "thresholds")
        )
        row = res.scalar_one_or_none()
        if row and isinstance(row.value_json, dict):
            try:
                return ThresholdConfig(**row.value_json)
            except Exception:
                pass
        settings = get_settings()
        return ThresholdConfig(
            poll_interval_seconds=settings.DEFAULT_POLL_INTERVAL_SECONDS,
            dns_server=settings.LAB_DNS_SERVER,
            dns_test_domain=settings.LAB_DNS_TEST_DOMAIN,
            packet_capture_enabled=settings.PACKET_CAPTURE_ENABLED,
            packet_capture_interface=settings.PACKET_CAPTURE_INTERFACE,
        )

    async def _probe_device_io(
        self,
        device: Device,
        thresholds: ThresholdConfig,
        creds_map: Dict[int, SnmpCredential],
    ) -> DeviceProbeBundle:
        """Execute all network protocol probes for a device without touching the DB session."""
        settings = get_settings()
        ping_res = await probe_icmp(device.ip_address, count=3, timeout=1.0)
        bundle = DeviceProbeBundle(device_id=device.id, ping=ping_res)

        if not ping_res.is_alive:
            if device.agent_url:
                bundle.agent_failed = True
            return bundle

        ports = device.monitored_ports or []

        async def _check_ports():
            if not ports:
                return []
            return await asyncio.gather(
                *[probe_tcp_port(device.ip_address, int(p), timeout=1.2) for p in ports]
            )

        async def _check_dns():
            if 53 not in ports:
                return None
            return await probe_dns(thresholds.dns_test_domain, device.ip_address, timeout=1.5)

        async def _check_snmp():
            if not (device.snmp_enabled and device.snmp_version in ("v2c", "v3")):
                return None
            cred = creds_map.get(device.snmp_credential_id) if device.snmp_credential_id else None
            comm = decrypt_secret(cred.community_encrypted) if cred else settings.SNMP_V2_COMMUNITY
            v3_auth = decrypt_secret(cred.v3_auth_key_encrypted) if cred else settings.SNMP_V3_AUTH_PASS
            v3_priv = decrypt_secret(cred.v3_priv_key_encrypted) if cred else settings.SNMP_V3_PRIV_PASS
            return await poll_snmp_device(
                ip_address=device.ip_address,
                port=device.snmp_port or 161,
                version=device.snmp_version,
                community=comm,
                v3_username=cred.v3_username if cred else settings.SNMP_V3_USER,
                v3_auth_protocol=cred.v3_auth_protocol if cred else "SHA",
                v3_auth_key=v3_auth,
                v3_priv_protocol=cred.v3_priv_protocol if cred else "AES",
                v3_priv_key=v3_priv,
                timeout=1.5,
            )

        async def _check_agent():
            if not device.agent_url:
                return None
            return await fetch_agent_telemetry(device.agent_url, settings.AGENT_SHARED_TOKEN, timeout=1.5)

        tcp_results, dns_res, snmp_res, agent_res = await asyncio.gather(
            _check_ports(), _check_dns(), _check_snmp(), _check_agent()
        )

        for tr in tcp_results:
            if tr.is_open and tr.rtt_ms is not None:
                bundle.tcp_rtts.append(tr.rtt_ms)
            else:
                bundle.failed_ports.append(tr.port)

        if dns_res is not None:
            if dns_res.resolved:
                bundle.dns_rtt = dns_res.rtt_ms
            else:
                bundle.dns_failed = True

        bundle.snmp = snmp_res
        if agent_res is not None:
            bundle.agent = agent_res
            if not agent_res.reachable:
                bundle.agent_failed = True

        return bundle

    async def _persist_device_bundle(
        self,
        db: AsyncSession,
        device: Device,
        bundle: DeviceProbeBundle,
        thresholds: ThresholdConfig,
    ) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        ping_res = bundle.ping

        cpu_pct: Optional[float] = None
        mem_pct: Optional[float] = None
        total_in_bps = 0.0
        total_out_bps = 0.0
        total_in_err_delta = 0
        total_out_err_delta = 0
        interface_issues: List[Dict[str, Any]] = []

        snmp_res = bundle.snmp
        if snmp_res and snmp_res.reachable:
            cpu_pct = snmp_res.cpu_usage
            mem_pct = snmp_res.memory_usage
            if snmp_res.sys_descr and not device.os_info:
                device.os_info = snmp_res.sys_descr
            if snmp_res.sys_name:
                meta = dict(device.auto_detected_metadata or {})
                meta["snmp_sys_name"] = snmp_res.sys_name
                meta["snmp_sys_descr"] = snmp_res.sys_descr
                device.auto_detected_metadata = meta

            existing_ifaces_res = await db.execute(
                select(Interface).where(Interface.device_id == device.id)
            )
            existing_ifaces = {row.if_index: row for row in existing_ifaces_res.scalars().all()}

            now_ts = now.timestamp()
            for snmp_if in snmp_res.interfaces:
                iface_row = existing_ifaces.get(snmp_if.if_index)
                if iface_row is None:
                    iface_row = Interface(
                        device_id=device.id,
                        if_index=snmp_if.if_index,
                        name=snmp_if.name,
                    )
                    db.add(iface_row)

                prev = self._prev_iface_counters.get((device.id, snmp_if.if_index))
                in_bps = 0.0
                out_bps = 0.0
                err_delta = 0
                if prev is not None:
                    prev_ts, prev_in, prev_out = prev
                    dt = now_ts - prev_ts
                    if dt > 0.2:
                        in_diff = snmp_if.in_octets - prev_in
                        out_diff = snmp_if.out_octets - prev_out
                        if in_diff < 0:
                            in_diff += 2**32
                        if out_diff < 0:
                            out_diff += 2**32
                        in_bps = round((in_diff * 8.0) / dt, 2)
                        out_bps = round((out_diff * 8.0) / dt, 2)
                if iface_row.last_polled_at is not None:
                    err_delta = max(
                        0,
                        (snmp_if.in_errors + snmp_if.out_errors)
                        - (iface_row.in_errors + iface_row.out_errors),
                    )
                    total_in_err_delta += max(0, snmp_if.in_errors - iface_row.in_errors)
                    total_out_err_delta += max(0, snmp_if.out_errors - iface_row.out_errors)

                self._prev_iface_counters[(device.id, snmp_if.if_index)] = (
                    now_ts,
                    snmp_if.in_octets,
                    snmp_if.out_octets,
                )

                speed_bps = (snmp_if.speed_mbps or 1000.0) * 1_000_000.0
                util_pct = (
                    round(min(100.0, ((in_bps + out_bps) / speed_bps) * 100.0), 3)
                    if speed_bps > 0
                    else None
                )

                iface_row.name = snmp_if.name
                iface_row.description = snmp_if.description
                iface_row.mac_address = snmp_if.mac_address
                iface_row.speed_mbps = snmp_if.speed_mbps
                iface_row.admin_status = snmp_if.admin_status
                iface_row.oper_status = snmp_if.oper_status
                iface_row.in_octets = float(snmp_if.in_octets)
                iface_row.out_octets = float(snmp_if.out_octets)
                iface_row.in_bps = in_bps
                iface_row.out_bps = out_bps
                iface_row.utilization_pct = util_pct
                iface_row.in_errors = snmp_if.in_errors
                iface_row.out_errors = snmp_if.out_errors
                iface_row.in_discards = snmp_if.in_discards
                iface_row.out_discards = snmp_if.out_discards
                iface_row.last_polled_at = now

                total_in_bps += in_bps
                total_out_bps += out_bps

                if snmp_if.oper_status == "down" and snmp_if.name.startswith("eth"):
                    interface_issues.append({"type": "down", "name": snmp_if.name, "value": 0})
                if util_pct is not None and util_pct > thresholds.utilization_warning_pct:
                    interface_issues.append({"type": "utilization", "name": snmp_if.name, "value": util_pct})
                if err_delta >= thresholds.interface_errors_warning:
                    interface_issues.append({"type": "errors", "name": snmp_if.name, "value": err_delta})

        agent_res = bundle.agent
        if agent_res and agent_res.reachable:
            cpu_pct = agent_res.cpu_percent if agent_res.cpu_percent is not None else cpu_pct
            mem_pct = agent_res.memory_percent if agent_res.memory_percent is not None else mem_pct
            if agent_res.os_info and not device.os_info:
                device.os_info = agent_res.os_info
            existing_ifaces_res = await db.execute(
                select(Interface).where(Interface.device_id == device.id)
            )
            existing_by_name = {row.name: row for row in existing_ifaces_res.scalars().all()}
            now_ts = now.timestamp()
            for idx, ag_if in enumerate(agent_res.interfaces, start=1):
                if_name = ag_if["name"]
                iface_row = existing_by_name.get(if_name)
                if iface_row is None:
                    iface_row = Interface(
                        device_id=device.id,
                        if_index=idx,
                        name=if_name,
                        speed_mbps=1000.0,
                        admin_status="up",
                        oper_status="up",
                    )
                    db.add(iface_row)
                prev = self._prev_iface_counters.get((device.id, 1000 + idx))
                in_bps = 0.0
                out_bps = 0.0
                if prev is not None:
                    prev_ts, prev_rx, prev_tx = prev
                    dt = now_ts - prev_ts
                    if dt > 0.2:
                        in_bps = round(max(0, ag_if["rx_bytes"] - prev_rx) * 8.0 / dt, 2)
                        out_bps = round(max(0, ag_if["tx_bytes"] - prev_tx) * 8.0 / dt, 2)
                self._prev_iface_counters[(device.id, 1000 + idx)] = (
                    now_ts,
                    ag_if["rx_bytes"],
                    ag_if["tx_bytes"],
                )
                iface_row.in_octets = float(ag_if["rx_bytes"])
                iface_row.out_octets = float(ag_if["tx_bytes"])
                iface_row.in_bps = in_bps
                iface_row.out_bps = out_bps
                iface_row.utilization_pct = round(
                    min(100.0, ((in_bps + out_bps) / 1_000_000_000.0) * 100.0), 3
                )
                iface_row.in_errors = ag_if.get("rx_errors", 0)
                iface_row.out_errors = ag_if.get("tx_errors", 0)
                iface_row.in_discards = ag_if.get("rx_dropped", 0)
                iface_row.out_discards = ag_if.get("tx_dropped", 0)
                iface_row.last_polled_at = now
                total_in_bps += in_bps
                total_out_bps += out_bps

        prev_status = device.status
        new_status = await evaluate_device_faults(
            db,
            device,
            thresholds,
            self._failure_counters,
            is_reachable=ping_res.is_alive,
            latency_ms=ping_res.avg_rtt_ms,
            packet_loss_pct=ping_res.packet_loss_pct,
            failed_ports=bundle.failed_ports,
            dns_failed=bundle.dns_failed,
            agent_failed=bundle.agent_failed,
            interface_issues=interface_issues,
        )

        device.status = new_status
        if ping_res.is_alive:
            device.last_seen_at = now
            device.consecutive_failures = 0
        else:
            device.last_failure_at = now
            device.consecutive_failures += 1

        device.avg_latency_ms = ping_res.avg_rtt_ms
        device.packet_loss_pct = ping_res.packet_loss_pct
        if cpu_pct is not None:
            device.cpu_usage = cpu_pct
        if mem_pct is not None:
            device.memory_usage = mem_pct

        if prev_status != new_status and prev_status != "unknown":
            db.add(
                NetworkEvent(
                    device_id=device.id,
                    event_type="status_change",
                    severity="critical"
                    if new_status in ("offline", "critical")
                    else ("warning" if new_status == "warning" else "info"),
                    source="monitor",
                    message=f"{device.name} ({device.ip_address}) transitioned {prev_status.upper()} -> {new_status.upper()}",
                    details_json={"previous": prev_status, "current": new_status},
                    created_at=now,
                )
            )
            if new_status == "online":
                sim_res = await db.execute(
                    select(SimulationRun).where(
                        SimulationRun.target_device_id == device.id,
                        SimulationRun.status == "active",
                    )
                )
                for sim in sim_res.scalars().all():
                    sim.status = "recovered"
                    sim.recovered_at = now

        metric = MonitoringMetric(
            device_id=device.id,
            metric_type="poll",
            latency_ms=ping_res.avg_rtt_ms,
            min_latency_ms=ping_res.min_rtt_ms,
            max_latency_ms=ping_res.max_rtt_ms,
            packet_loss_pct=ping_res.packet_loss_pct,
            tcp_rtt_ms=round(sum(bundle.tcp_rtts) / len(bundle.tcp_rtts), 3) if bundle.tcp_rtts else None,
            dns_rtt_ms=bundle.dns_rtt,
            cpu_pct=cpu_pct,
            memory_pct=mem_pct,
            in_bps=round(total_in_bps, 2) if (device.snmp_enabled or device.agent_url) else None,
            out_bps=round(total_out_bps, 2) if (device.snmp_enabled or device.agent_url) else None,
            in_errors=total_in_err_delta if device.snmp_enabled else None,
            out_errors=total_out_err_delta if device.snmp_enabled else None,
            availability=100.0 if ping_res.is_alive else 0.0,
            recorded_at=now,
        )
        db.add(metric)

        return {
            "device_id": device.id,
            "name": device.name,
            "ip_address": device.ip_address,
            "status": new_status,
            "latency_ms": ping_res.avg_rtt_ms,
            "packet_loss_pct": ping_res.packet_loss_pct,
            "in_bps": metric.in_bps,
            "out_bps": metric.out_bps,
            "cpu_pct": cpu_pct,
            "memory_pct": mem_pct,
        }

    async def run_once(self) -> int:
        async with AsyncSessionLocal() as db:
            thresholds = await self.get_thresholds(db)
            devices_res = await db.execute(select(Device).where(Device.is_monitored.is_(True)))
            devices = list(devices_res.scalars().all())
            creds_res = await db.execute(select(SnmpCredential))
            creds_map = {c.id: c for c in creds_res.scalars().all()}

            # Run all network probes concurrently across devices
            bundles = await asyncio.gather(
                *[self._probe_device_io(dev, thresholds, creds_map) for dev in devices]
            )

            summaries = []
            for dev, bundle in zip(devices, bundles):
                summary = await self._persist_device_bundle(db, dev, bundle, thresholds)
                summaries.append(summary)

            await db.commit()
            self._cycle_count += 1
            self._last_cycle_at = datetime.now(timezone.utc)
            self._last_error = None

            if thresholds.packet_capture_enabled and not traffic_analyzer.snapshot()["enabled"]:
                traffic_analyzer.start(thresholds.packet_capture_interface)
            elif not thresholds.packet_capture_enabled and traffic_analyzer.snapshot()["enabled"]:
                traffic_analyzer.stop()

            await ws_manager.broadcast(
                "metrics_update",
                {
                    "cycle": self._cycle_count,
                    "last_update": self._last_cycle_at.isoformat(),
                    "devices": summaries,
                },
            )
            return thresholds.poll_interval_seconds

    async def _loop(self) -> None:
        self._running = True
        while self._running:
            interval = 5
            try:
                interval = await self.run_once()
            except asyncio.CancelledError:
                break
            except Exception as exc:
                self._last_error = str(exc)
                await asyncio.sleep(3)
                continue
            await asyncio.sleep(max(2, interval))

    def start(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._loop(), name="netpulse-monitor-loop")

    async def stop(self) -> None:
        self._running = False
        traffic_analyzer.stop()
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass


monitoring_engine = MonitoringEngine()
