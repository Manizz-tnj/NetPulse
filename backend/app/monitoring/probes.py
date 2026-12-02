"""TCP port connectivity, DNS resolution timing, and Monitoring Agent HTTP client."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import dns.asyncresolver
import httpx


@dataclass
class TcpProbeResult:
    target_ip: str
    port: int
    is_open: bool
    rtt_ms: Optional[float]
    error: Optional[str] = None


@dataclass
class DnsProbeResult:
    domain: str
    dns_server: str
    resolved: bool
    addresses: List[str] = field(default_factory=list)
    rtt_ms: Optional[float] = None
    error: Optional[str] = None


@dataclass
class AgentTelemetryResult:
    reachable: bool
    cpu_percent: Optional[float] = None
    memory_percent: Optional[float] = None
    disk_percent: Optional[float] = None
    os_info: Optional[str] = None
    interfaces: List[Dict[str, Any]] = field(default_factory=list)
    error: Optional[str] = None


async def probe_tcp_port(target_ip: str, port: int, timeout: float = 2.0) -> TcpProbeResult:
    start = time.perf_counter()
    try:
        conn = asyncio.open_connection(target_ip, port)
        reader, writer = await asyncio.wait_for(conn, timeout=timeout)
        rtt_ms = (time.perf_counter() - start) * 1000.0
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass
        return TcpProbeResult(
            target_ip=target_ip,
            port=port,
            is_open=True,
            rtt_ms=round(rtt_ms, 3),
        )
    except Exception as exc:
        return TcpProbeResult(
            target_ip=target_ip,
            port=port,
            is_open=False,
            rtt_ms=None,
            error=str(exc) or "Connection refused or timed out",
        )


async def probe_dns(domain: str, dns_server: str, timeout: float = 2.5) -> DnsProbeResult:
    resolver = dns.asyncresolver.Resolver(configure=False)
    resolver.nameservers = [dns_server]
    resolver.timeout = timeout
    resolver.lifetime = timeout
    start = time.perf_counter()
    try:
        answer = await resolver.resolve(domain, "A")
        rtt_ms = (time.perf_counter() - start) * 1000.0
        ips = [rdata.to_text() for rdata in answer]
        return DnsProbeResult(
            domain=domain,
            dns_server=dns_server,
            resolved=True,
            addresses=ips,
            rtt_ms=round(rtt_ms, 3),
        )
    except Exception as exc:
        return DnsProbeResult(
            domain=domain,
            dns_server=dns_server,
            resolved=False,
            error=str(exc),
        )


async def fetch_agent_telemetry(agent_url: str, token: str, timeout: float = 2.0) -> AgentTelemetryResult:
    headers = {"X-Agent-Token": token} if token else {}
    url = agent_url.rstrip("/") + "/metrics"
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code != 200:
                return AgentTelemetryResult(reachable=False, error=f"Agent HTTP {resp.status_code}")
            data = resp.json()
            return AgentTelemetryResult(
                reachable=True,
                cpu_percent=data.get("cpu_percent"),
                memory_percent=data.get("memory_percent"),
                disk_percent=data.get("disk_percent"),
                os_info=data.get("os"),
                interfaces=data.get("interfaces", []),
            )
    except Exception as exc:
        return AgentTelemetryResult(reachable=False, error=str(exc))
