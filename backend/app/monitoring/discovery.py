"""Network device discovery within authorized IP ranges."""

from __future__ import annotations

import asyncio
import ipaddress
import socket
from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import is_authorized_ip
from app.models.models import Device, NetworkEvent, SnmpCredential
from app.monitoring.icmp import probe_icmp
from app.monitoring.probes import probe_tcp_port
from app.monitoring.snmp import poll_snmp_device
from app.core.security import decrypt_secret


async def _reverse_dns(ip_str: str) -> str | None:
    loop = asyncio.get_running_loop()
    try:
        host, _, _ = await asyncio.wait_for(loop.run_in_executor(None, socket.gethostbyaddr, ip_str), timeout=1.0)
        return host
    except Exception:
        return None


def _infer_device_type(sys_descr: str | None, open_ports: List[int], hostname: str | None) -> str:
    text = f"{sys_descr or ''} {hostname or ''}".lower()
    if "router" in text:
        return "Router"
    if "switch" in text or "bridge" in text:
        return "Switch"
    if "firewall" in text:
        return "Firewall"
    if "windows" in text:
        return "Windows Host"
    if 80 in open_ports or 5432 in open_ports or 8081 in open_ports or "server" in text or "nginx" in text or "postgres" in text:
        return "Linux Server"
    if "workstation" in text or "client" in text:
        return "Workstation"
    return "Linux Server" if sys_descr else "Other"


async def discover_subnet(db: AsyncSession, cidr: str) -> Dict[str, Any]:
    """Scan an authorized IPv4 subnet (up to /24) for live devices and enrich metadata."""
    try:
        network = ipaddress.ip_network(cidr.strip(), strict=False)
    except ValueError as exc:
        raise ValueError(f"Invalid CIDR range: {cidr}") from exc

    if network.num_addresses > 256:
        raise ValueError("Discovery range is limited to /24 (256 addresses) to protect host resources")

    hosts = [str(ip) for ip in network.hosts() if is_authorized_ip(str(ip))]
    if not hosts:
        raise PermissionError("No addresses in the requested range fall within authorized monitoring networks")

    # Concurrency-bounded ICMP sweep
    sem = asyncio.Semaphore(32)

    async def _scan_host(ip_str: str):
        async with sem:
            ping_res = await probe_icmp(ip_str, count=1, timeout=0.6)
            return ip_str, ping_res

    results = await asyncio.gather(*[_scan_host(ip) for ip in hosts])
    live_hosts = [(ip, res) for ip, res in results if res.is_alive]

    # Fetch default SNMP credential if available
    cred_res = await db.execute(select(SnmpCredential).limit(1))
    default_cred = cred_res.scalar_one_or_none()
    settings = get_settings()
    v2_comm = decrypt_secret(default_cred.community_encrypted) if default_cred else settings.SNMP_V2_COMMUNITY

    discovered: List[Dict[str, Any]] = []
    now = datetime.now(timezone.utc)

    for ip_str, ping_res in live_hosts:
        hostname = await _reverse_dns(ip_str)
        # Probe common service ports safely
        port_checks = await asyncio.gather(
            probe_tcp_port(ip_str, 22, timeout=0.4),
            probe_tcp_port(ip_str, 53, timeout=0.4),
            probe_tcp_port(ip_str, 80, timeout=0.4),
            probe_tcp_port(ip_str, 5432, timeout=0.4),
            probe_tcp_port(ip_str, 8081, timeout=0.4),
        )
        open_ports = [p.port for p in port_checks if p.is_open]

        snmp_res = None
        if v2_comm:
            snmp_res = await poll_snmp_device(ip_address=ip_str, version="v2c", community=v2_comm, timeout=0.8)

        detected_name = (snmp_res.sys_name if snmp_res and snmp_res.reachable and snmp_res.sys_name else None) or hostname or f"host-{ip_str}"
        detected_os = snmp_res.sys_descr if snmp_res and snmp_res.reachable else None
        inferred_type = _infer_device_type(detected_os, open_ports, detected_name)

        auto_meta = {
            "discovered_at": now.isoformat(),
            "open_ports": open_ports,
            "snmp_reachable": bool(snmp_res and snmp_res.reachable),
            "sys_descr": detected_os,
            "reverse_dns": hostname,
            "initial_rtt_ms": ping_res.avg_rtt_ms,
        }

        existing_res = await db.execute(select(Device).where(Device.ip_address == ip_str))
        existing = existing_res.scalar_one_or_none()
        if existing:
            existing.hostname = existing.hostname or hostname or detected_name
            existing.os_info = existing.os_info or detected_os
            existing.status = "online"
            existing.last_seen_at = now
            existing.avg_latency_ms = ping_res.avg_rtt_ms
            existing.packet_loss_pct = ping_res.packet_loss_pct
            existing.auto_detected_metadata = auto_meta
            action = "updated"
            device_id = existing.id
        else:
            dev = Device(
                name=detected_name.split(".")[0],
                hostname=hostname or detected_name,
                ip_address=ip_str,
                device_type=inferred_type,
                os_info=detected_os,
                discovery_source="auto",
                is_lab_device=ip_str.startswith("192.168.10."),
                is_monitored=True,
                snmp_enabled=bool(snmp_res and snmp_res.reachable),
                snmp_version="v2c" if (snmp_res and snmp_res.reachable) else "none",
                snmp_credential_id=default_cred.id if (default_cred and snmp_res and snmp_res.reachable) else None,
                monitored_ports=open_ports,
                status="online",
                last_seen_at=now,
                avg_latency_ms=ping_res.avg_rtt_ms,
                packet_loss_pct=ping_res.packet_loss_pct,
                auto_detected_metadata=auto_meta,
                manual_metadata={},
            )
            db.add(dev)
            await db.flush()
            device_id = dev.id
            action = "created"

        discovered.append(
            {
                "device_id": device_id,
                "ip_address": ip_str,
                "hostname": hostname or detected_name,
                "device_type": inferred_type,
                "open_ports": open_ports,
                "snmp_reachable": bool(snmp_res and snmp_res.reachable),
                "rtt_ms": ping_res.avg_rtt_ms,
                "action": action,
            }
        )

    db.add(
        NetworkEvent(
            event_type="discovery",
            severity="info",
            source="discovery",
            message=f"Subnet scan of {cidr} completed: {len(discovered)} reachable host(s)",
            details_json={"cidr": cidr, "count": len(discovered)},
        )
    )
    await db.commit()
    return {"cidr": cidr, "scanned_hosts": len(hosts), "reachable_count": len(discovered), "devices": discovered}
