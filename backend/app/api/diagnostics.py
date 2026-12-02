"""Automated diagnostics & safe network troubleshooting API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import (
    get_client_ip,
    get_current_user,
    require_roles,
    validate_safe_hostname,
    validate_safe_ip,
)
from app.database.session import get_db
from app.diagnostics.troubleshooter import (
    inspect_local_routes,
    run_full_device_diagnostics,
    run_safe_traceroute,
)
from app.models.models import AuditLog, Device, DiagnosticResult, User
from app.monitoring.icmp import probe_icmp
from app.monitoring.probes import probe_dns, probe_tcp_port
from app.schemas.schemas import (
    DiagnosticResultOut,
    DnsCheckRequest,
    FullDiagnosticRequest,
    PingRequest,
    TcpCheckRequest,
    TracerouteRequest,
)

router = APIRouter(prefix="/diagnostics", tags=["diagnostics"])


@router.post("/ping")
async def diag_ping(
    payload: PingRequest,
    request: Request,
    user: User = Depends(require_roles("admin", "operator", "viewer")),
    db: AsyncSession = Depends(get_db),
):
    safe_ip = validate_safe_ip(payload.target_ip)
    res = await probe_icmp(safe_ip, count=payload.count, timeout=1.5)
    db.add(
        AuditLog(
            user_id=user.id,
            username=user.username,
            action="diagnostics.ping",
            target=safe_ip,
            ip_address=get_client_ip(request),
        )
    )
    await db.commit()
    return {
        "target_ip": res.target_ip,
        "is_alive": res.is_alive,
        "packets_sent": res.packets_sent,
        "packets_received": res.packets_received,
        "packet_loss_pct": res.packet_loss_pct,
        "avg_rtt_ms": res.avg_rtt_ms,
        "min_rtt_ms": res.min_rtt_ms,
        "max_rtt_ms": res.max_rtt_ms,
        "error": res.error,
    }


@router.post("/traceroute")
async def diag_traceroute(
    payload: TracerouteRequest,
    request: Request,
    user: User = Depends(require_roles("admin", "operator")),
    db: AsyncSession = Depends(get_db),
):
    safe_ip = validate_safe_ip(payload.target_ip)
    result = await run_safe_traceroute(safe_ip, max_hops=payload.max_hops)
    db.add(
        AuditLog(
            user_id=user.id,
            username=user.username,
            action="diagnostics.traceroute",
            target=safe_ip,
            ip_address=get_client_ip(request),
        )
    )
    await db.commit()
    return result


@router.post("/dns")
async def diag_dns(
    payload: DnsCheckRequest,
    request: Request,
    user: User = Depends(require_roles("admin", "operator", "viewer")),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    domain = validate_safe_hostname(payload.domain)
    dns_server = validate_safe_ip(payload.dns_server) if payload.dns_server else settings.LAB_DNS_SERVER
    res = await probe_dns(domain, dns_server, timeout=2.5)
    db.add(
        AuditLog(
            user_id=user.id,
            username=user.username,
            action="diagnostics.dns",
            target=f"{domain}@{dns_server}",
            ip_address=get_client_ip(request),
        )
    )
    await db.commit()
    return {
        "domain": res.domain,
        "dns_server": res.dns_server,
        "resolved": res.resolved,
        "addresses": res.addresses,
        "rtt_ms": res.rtt_ms,
        "error": res.error,
    }


@router.post("/tcp")
async def diag_tcp(
    payload: TcpCheckRequest,
    request: Request,
    user: User = Depends(require_roles("admin", "operator", "viewer")),
    db: AsyncSession = Depends(get_db),
):
    safe_ip = validate_safe_ip(payload.target_ip)
    res = await probe_tcp_port(safe_ip, payload.port, timeout=2.0)
    db.add(
        AuditLog(
            user_id=user.id,
            username=user.username,
            action="diagnostics.tcp",
            target=f"{safe_ip}:{payload.port}",
            ip_address=get_client_ip(request),
        )
    )
    await db.commit()
    return {
        "target_ip": res.target_ip,
        "port": res.port,
        "is_open": res.is_open,
        "rtt_ms": res.rtt_ms,
        "error": res.error,
    }


@router.get("/routes")
async def diag_routes(_: User = Depends(get_current_user)):
    return {"routes": await inspect_local_routes()}


@router.post("/run", response_model=DiagnosticResultOut)
async def run_full_diagnostics(
    payload: FullDiagnosticRequest,
    request: Request,
    user: User = Depends(require_roles("admin", "operator")),
    db: AsyncSession = Depends(get_db),
):
    dev = (await db.execute(select(Device).where(Device.id == payload.device_id))).scalar_one_or_none()
    if dev is None:
        raise HTTPException(status_code=404, detail="Device not found")
    diag = await run_full_device_diagnostics(db, dev, triggered_by=user.username)
    db.add(
        AuditLog(
            user_id=user.id,
            username=user.username,
            action="diagnostics.full",
            target=dev.ip_address,
            ip_address=get_client_ip(request),
        )
    )
    await db.commit()
    return diag


@router.get("/history", response_model=list[DiagnosticResultOut])
async def diagnostic_history(
    device_id: int | None = None,
    limit: int = 50,
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(DiagnosticResult).order_by(desc(DiagnosticResult.executed_at)).limit(min(limit, 200))
    if device_id is not None:
        stmt = stmt.where(DiagnosticResult.device_id == device_id)
    res = await db.execute(stmt)
    return list(res.scalars().all())
