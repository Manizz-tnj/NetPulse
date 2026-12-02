"""Automated Network Troubleshooting and Diagnostic Engine.

Executes real network checks (ping, traceroute, DNS, TCP port test, gateway test,
route table inspection, interface status check) using safe arg-list subprocesses
(never shell=True) and produces cautious, evidence-based diagnostic reports.
"""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import validate_safe_hostname, validate_safe_ip
from app.models.models import Device, DiagnosticResult, Interface
from app.monitoring.icmp import probe_icmp
from app.monitoring.probes import probe_dns, probe_tcp_port


async def run_safe_traceroute(target_ip: str, max_hops: int = 15) -> Dict[str, Any]:
    target_ip = validate_safe_ip(target_ip)
    start = time.perf_counter()
    try:
        proc = await asyncio.create_subprocess_exec(
            "traceroute",
            "-n",
            "-w",
            "1",
            "-q",
            "1",
            "-m",
            str(min(max_hops, 30)),
            target_ip,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=15)
        raw = stdout.decode("utf-8", errors="replace").strip()
        err = stderr.decode("utf-8", errors="replace").strip()
        hops = [line.strip() for line in raw.splitlines()[1:] if line.strip()]
        return {
            "target_ip": target_ip,
            "success": proc.returncode == 0,
            "hops": hops,
            "raw_output": raw or err,
            "duration_ms": round((time.perf_counter() - start) * 1000.0, 2),
        }
    except FileNotFoundError:
        return {
            "target_ip": target_ip,
            "success": False,
            "hops": [],
            "raw_output": "traceroute utility not available on host",
            "duration_ms": round((time.perf_counter() - start) * 1000.0, 2),
        }
    except Exception as exc:
        return {
            "target_ip": target_ip,
            "success": False,
            "hops": [],
            "raw_output": str(exc),
            "duration_ms": round((time.perf_counter() - start) * 1000.0, 2),
        }


async def inspect_local_routes() -> List[Dict[str, Any]]:
    try:
        proc = await asyncio.create_subprocess_exec(
            "ip",
            "-j",
            "route",
            "show",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=3)
        if proc.returncode == 0 and stdout:
            return json.loads(stdout.decode("utf-8", errors="replace"))
    except Exception:
        pass
    return []


async def run_full_device_diagnostics(
    db: AsyncSession,
    device: Device,
    triggered_by: str = "manual",
    incident_id: Optional[int] = None,
) -> DiagnosticResult:
    """Run comprehensive non-destructive diagnostics on a target device and save report."""
    settings = get_settings()
    start = time.perf_counter()
    checks: List[Dict[str, Any]] = []
    raw_lines: List[str] = []

    # 1. ICMP availability & packet-loss analysis (5 probes)
    ping_res = await probe_icmp(device.ip_address, count=5, timeout=1.2)
    checks.append(
        {
            "name": "Device availability (ICMP)",
            "status": "passed" if ping_res.is_alive else "failed",
            "detail": (
                f"RTT avg={ping_res.avg_rtt_ms}ms, min={ping_res.min_rtt_ms}ms, "
                f"max={ping_res.max_rtt_ms}ms, loss={ping_res.packet_loss_pct}%"
                if ping_res.is_alive
                else f"0/{ping_res.packets_sent} replies (100% packet loss)"
            ),
        }
    )
    raw_lines.append(f"ICMP {device.ip_address}: alive={ping_res.is_alive} loss={ping_res.packet_loss_pct}% avg={ping_res.avg_rtt_ms}ms")

    # 2. Gateway connectivity check (192.168.10.1 or configured LAB_DNS_SERVER)
    gw_ip = settings.LAB_DNS_SERVER
    gw_ping = await probe_icmp(gw_ip, count=2, timeout=1.0)
    checks.append(
        {
            "name": f"Gateway connectivity ({gw_ip})",
            "status": "passed" if gw_ping.is_alive else "failed",
            "detail": f"Gateway RTT {gw_ping.avg_rtt_ms}ms" if gw_ping.is_alive else "Gateway unreachable",
        }
    )

    # 3. DNS resolution check
    dns_target = device.hostname or settings.LAB_DNS_TEST_DOMAIN
    dns_res = await probe_dns(validate_safe_hostname(dns_target), gw_ip, timeout=2.0)
    checks.append(
        {
            "name": f"DNS resolution ({dns_target})",
            "status": "passed" if dns_res.resolved else "failed",
            "detail": (
                f"Resolved to {', '.join(dns_res.addresses)} in {dns_res.rtt_ms}ms"
                if dns_res.resolved
                else f"DNS query failed: {dns_res.error}"
            ),
        }
    )

    # 4. Monitored TCP service ports
    failed_ports: List[int] = []
    for port in device.monitored_ports or []:
        tcp_res = await probe_tcp_port(device.ip_address, int(port), timeout=1.5)
        if not tcp_res.is_open:
            failed_ports.append(int(port))
        checks.append(
            {
                "name": f"TCP port {port}",
                "status": "passed" if tcp_res.is_open else "failed",
                "detail": f"Open (RTT {tcp_res.rtt_ms}ms)" if tcp_res.is_open else f"Failed ({tcp_res.error})",
            }
        )

    # 5. Interface status check from latest telemetry
    iface_res = await db.execute(select(Interface).where(Interface.device_id == device.id))
    ifaces = list(iface_res.scalars().all())
    down_ifaces = [i.name for i in ifaces if i.oper_status == "down"]
    if ifaces:
        checks.append(
            {
                "name": "Interface operational status",
                "status": "failed" if down_ifaces else "passed",
                "detail": f"Down: {', '.join(down_ifaces)}" if down_ifaces else f"All {len(ifaces)} polled interface(s) UP",
            }
        )

    # 6. Traceroute & route table inspection
    trace_res = await run_safe_traceroute(device.ip_address, max_hops=8)
    raw_lines.append(f"Traceroute:\n{trace_res['raw_output']}")
    routes = await inspect_local_routes()
    checks.append(
        {
            "name": "Route table inspection",
            "status": "passed" if routes else "warning",
            "detail": f"{len(routes)} kernel route(s) present on monitoring host",
        }
    )

    # Synthesize cautious, evidence-based explanation and recommendations
    problem_summary = f"{device.name} Health & Connectivity Check"
    recommendations: List[str] = []

    if not ping_res.is_alive and not gw_ping.is_alive and device.ip_address != gw_ip:
        problem_summary = f"{device.name} & Gateway Unreachable"
        explanation = (
            "Both the target device and the local gateway failed ICMP reachability checks. "
            "This suggests an upstream bridge, router, or monitoring host network disruption rather than an isolated target failure."
        )
        recommendations = [
            "Verify virtual router / bridge container state (lab-router).",
            "Inspect Docker network bridge connectivity and local routing table.",
            "Confirm monitoring server network interface status.",
        ]
    elif not ping_res.is_alive:
        problem_summary = f"{device.name} Unreachable"
        explanation = (
            f"Gateway ({gw_ip}) is reachable, while {device.ip_address} failed all ICMP echo probes. "
            "The target host may be powered down, disconnected from the virtual switch, or dropping ICMP packets."
        )
        recommendations = [
            f"Check container/host runtime state for {device.name}.",
            "Verify virtual network interface link state (ip link show).",
            "Inspect host firewall rules (iptables/nftables) for ICMP or ingress drops.",
        ]
    elif failed_ports:
        problem_summary = f"{device.name} Service Port Unreachable ({failed_ports})"
        explanation = (
            f"Host {device.ip_address} responds to ICMP, indicating layer-3 connectivity is intact, "
            f"but TCP port(s) {failed_ports} failed to complete a handshake."
        )
        recommendations = [
            f"Verify that the application daemon listening on port(s) {failed_ports} is running.",
            "Inspect iptables/nftables INPUT rules on the target node.",
            "Review service logs for crashes or binding errors.",
        ]
    elif not dns_res.resolved:
        problem_summary = f"DNS Resolution Failure ({dns_target})"
        explanation = (
            f"Layer-3 connectivity to {device.ip_address} succeeded, but DNS query for {dns_target} via {gw_ip} failed. "
            "Name resolution service may be down or blocked on UDP/TCP port 53."
        )
        recommendations = [
            f"Check dnsmasq / DNS daemon status on {gw_ip}.",
            "Inspect firewall rules filtering UDP/53 or TCP/53.",
            "Verify DNS zone records for .lab.internal.",
        ]
    elif ping_res.packet_loss_pct > 2.0 or (ping_res.avg_rtt_ms is not None and ping_res.avg_rtt_ms > 100.0):
        problem_summary = f"{device.name} Performance Degradation"
        explanation = (
            f"Target {device.ip_address} is reachable but exhibits elevated latency ({ping_res.avg_rtt_ms} ms) "
            f"or packet loss ({ping_res.packet_loss_pct}%). Possible congestion, queuing delay, or link impairment."
        )
        recommendations = [
            "Inspect tc qdisc / netem settings on target and router interfaces.",
            "Check interface utilization and error/discard counters for congestion.",
            "Review active iperf3 or high-bandwidth flows in Traffic Analysis.",
        ]
    else:
        explanation = (
            f"All automated checks to {device.name} ({device.ip_address}) passed. "
            "ICMP reachability, gateway path, DNS resolution, and monitored ports are operating normally."
        )
        recommendations = [
            "No immediate remediation required; continue passive monitoring.",
        ]

    duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
    diag = DiagnosticResult(
        device_id=device.id,
        incident_id=incident_id,
        target_ip=device.ip_address,
        triggered_by=triggered_by,
        problem_summary=problem_summary,
        checks_json=checks,
        possible_explanation=explanation,
        recommended_checks_json=recommendations,
        raw_output="\n".join(raw_lines),
        status="completed",
        duration_ms=duration_ms,
    )
    db.add(diag)
    await db.commit()
    await db.refresh(diag)
    return diag
