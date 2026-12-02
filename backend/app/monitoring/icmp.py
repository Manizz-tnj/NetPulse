"""Real ICMP echo monitoring using icmplib with safe subprocess fallback."""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from typing import Optional

from icmplib import async_ping


@dataclass
class PingStats:
    target_ip: str
    is_alive: bool
    packets_sent: int
    packets_received: int
    packet_loss_pct: float
    avg_rtt_ms: Optional[float]
    min_rtt_ms: Optional[float]
    max_rtt_ms: Optional[float]
    error: Optional[str] = None


_PING_RTT_RE = re.compile(r"=\s*([\d.]+)/([\d.]+)/([\d.]+)")
_PING_LOSS_RE = re.compile(r"(\d+(?:\.\d+)?)%\s*packet loss")


async def _subprocess_ping(target_ip: str, count: int, timeout: float) -> PingStats:
    """Safe arg-list ping fallback if raw ICMP socket permission is unavailable."""
    try:
        proc = await asyncio.create_subprocess_exec(
            "ping",
            "-c",
            str(count),
            "-W",
            str(max(1, int(timeout))),
            target_ip,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout * count + 3)
        out_text = stdout.decode("utf-8", errors="replace")
        loss_match = _PING_LOSS_RE.search(out_text)
        rtt_match = _PING_RTT_RE.search(out_text)
        loss_pct = float(loss_match.group(1)) if loss_match else (0.0 if proc.returncode == 0 else 100.0)
        received = int(round(count * (100.0 - loss_pct) / 100.0))
        if rtt_match:
            min_r, avg_r, max_r = float(rtt_match.group(1)), float(rtt_match.group(2)), float(rtt_match.group(3))
        else:
            min_r = avg_r = max_r = None
        return PingStats(
            target_ip=target_ip,
            is_alive=received > 0,
            packets_sent=count,
            packets_received=received,
            packet_loss_pct=round(loss_pct, 2),
            avg_rtt_ms=round(avg_r, 3) if avg_r is not None else None,
            min_rtt_ms=round(min_r, 3) if min_r is not None else None,
            max_rtt_ms=round(max_r, 3) if max_r is not None else None,
            error=stderr.decode("utf-8", errors="replace").strip() or None if received == 0 else None,
        )
    except Exception as exc:
        return PingStats(
            target_ip=target_ip,
            is_alive=False,
            packets_sent=count,
            packets_received=0,
            packet_loss_pct=100.0,
            avg_rtt_ms=None,
            min_rtt_ms=None,
            max_rtt_ms=None,
            error=str(exc),
        )


async def probe_icmp(target_ip: str, count: int = 3, timeout: float = 1.5) -> PingStats:
    """Measure real ICMP round-trip latency and packet loss."""
    try:
        host = await async_ping(
            target_ip,
            count=count,
            interval=0.15,
            timeout=timeout,
            privileged=True,
        )
        return PingStats(
            target_ip=target_ip,
            is_alive=host.is_alive,
            packets_sent=host.packets_sent,
            packets_received=host.packets_received,
            packet_loss_pct=round(host.packet_loss * 100.0, 2),
            avg_rtt_ms=round(host.avg_rtt, 3) if host.is_alive else None,
            min_rtt_ms=round(host.min_rtt, 3) if host.is_alive else None,
            max_rtt_ms=round(host.max_rtt, 3) if host.is_alive else None,
            error=None if host.is_alive else "Host unreachable via ICMP",
        )
    except Exception:
        return await _subprocess_ping(target_ip, count=count, timeout=timeout)
