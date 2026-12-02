"""Reports, settings, SNMP credential vault, lab simulations, and WebSocket endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    decode_access_token,
    encrypt_secret,
    get_client_ip,
    get_current_user,
    require_roles,
)
from app.core.ws_manager import ws_manager
from app.database.session import get_db
from app.models.models import (
    AuditLog,
    MonitoringConfiguration,
    SimulationRun,
    SnmpCredential,
    User,
)
from app.monitoring.engine import monitoring_engine
from app.schemas.schemas import (
    SimulationRequest,
    SnmpCredentialCreate,
    SnmpCredentialOut,
    ThresholdConfig,
)
from app.services.reporter import generate_comprehensive_report
from app.services.simulator import inject_simulation, reset_all_simulations

reports_router = APIRouter(prefix="/reports", tags=["reports"])
settings_router = APIRouter(prefix="/settings", tags=["settings"])
simulations_router = APIRouter(prefix="/simulations", tags=["simulations"])
ws_router = APIRouter(tags=["websocket"])


@reports_router.get("")
async def get_reports(
    hours: int = Query(default=24, ge=1, le=720),
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await generate_comprehensive_report(db, hours=hours)


@settings_router.get("/thresholds", response_model=ThresholdConfig)
async def get_thresholds(
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await monitoring_engine.get_thresholds(db)


@settings_router.put("/thresholds", response_model=ThresholdConfig)
async def update_thresholds(
    payload: ThresholdConfig,
    request: Request,
    user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(MonitoringConfiguration).where(MonitoringConfiguration.key == "thresholds")
    )
    row = res.scalar_one_or_none()
    if row is None:
        row = MonitoringConfiguration(
            key="thresholds",
            value_json=payload.model_dump(),
            description="Global polling and fault thresholds",
            updated_by=user.username,
        )
        db.add(row)
    else:
        row.value_json = payload.model_dump()
        row.updated_by = user.username

    db.add(
        AuditLog(
            user_id=user.id,
            username=user.username,
            action="settings.thresholds_update",
            target="thresholds",
            details_json=payload.model_dump(),
            ip_address=get_client_ip(request),
        )
    )
    await db.commit()
    return payload


@settings_router.get("/snmp-credentials", response_model=list[SnmpCredentialOut])
async def list_snmp_credentials(
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(SnmpCredential).order_by(SnmpCredential.id))
    out = []
    for c in res.scalars().all():
        out.append(
            SnmpCredentialOut(
                id=c.id,
                name=c.name,
                version=c.version,
                v3_username=c.v3_username,
                v3_auth_protocol=c.v3_auth_protocol,
                v3_priv_protocol=c.v3_priv_protocol,
                has_community=bool(c.community_encrypted),
                has_v3_keys=bool(c.v3_auth_key_encrypted or c.v3_priv_key_encrypted),
                created_at=c.created_at,
            )
        )
    return out


@settings_router.post("/snmp-credentials", response_model=SnmpCredentialOut, status_code=201)
async def create_snmp_credential(
    payload: SnmpCredentialCreate,
    request: Request,
    user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    dup = (
        await db.execute(select(SnmpCredential).where(SnmpCredential.name == payload.name))
    ).scalar_one_or_none()
    if dup:
        raise HTTPException(status_code=409, detail="SNMP credential profile name already exists")

    cred = SnmpCredential(
        name=payload.name,
        version=payload.version,
        community_encrypted=encrypt_secret(payload.community) if payload.version == "v2c" else None,
        v3_username=payload.v3_username if payload.version == "v3" else None,
        v3_auth_protocol=payload.v3_auth_protocol if payload.version == "v3" else None,
        v3_auth_key_encrypted=encrypt_secret(payload.v3_auth_key) if payload.version == "v3" else None,
        v3_priv_protocol=payload.v3_priv_protocol if payload.version == "v3" else None,
        v3_priv_key_encrypted=encrypt_secret(payload.v3_priv_key) if payload.version == "v3" else None,
    )
    db.add(cred)
    db.add(
        AuditLog(
            user_id=user.id,
            username=user.username,
            action="settings.snmp_credential_create",
            target=payload.name,
            details_json={"version": payload.version},
            ip_address=get_client_ip(request),
        )
    )
    await db.commit()
    await db.refresh(cred)
    return SnmpCredentialOut(
        id=cred.id,
        name=cred.name,
        version=cred.version,
        v3_username=cred.v3_username,
        v3_auth_protocol=cred.v3_auth_protocol,
        v3_priv_protocol=cred.v3_priv_protocol,
        has_community=bool(cred.community_encrypted),
        has_v3_keys=bool(cred.v3_auth_key_encrypted or cred.v3_priv_key_encrypted),
        created_at=cred.created_at,
    )


@settings_router.delete("/snmp-credentials/{cred_id}")
async def delete_snmp_credential(
    cred_id: int,
    request: Request,
    user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    cred = (await db.execute(select(SnmpCredential).where(SnmpCredential.id == cred_id))).scalar_one_or_none()
    if cred is None:
        raise HTTPException(status_code=404, detail="SNMP credential not found")
    name = cred.name
    await db.delete(cred)
    db.add(
        AuditLog(
            user_id=user.id,
            username=user.username,
            action="settings.snmp_credential_delete",
            target=name,
            ip_address=get_client_ip(request),
        )
    )
    await db.commit()
    return {"deleted": True}


@settings_router.get("/audit-logs")
async def get_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    _: User = Depends(require_roles("admin", "operator")),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(AuditLog).order_by(desc(AuditLog.created_at)).limit(limit))
    return [
        {
            "id": a.id,
            "username": a.username,
            "action": a.action,
            "target": a.target,
            "details_json": a.details_json,
            "ip_address": a.ip_address,
            "created_at": a.created_at,
        }
        for a in res.scalars().all()
    ]


@simulations_router.get("")
async def list_simulations(
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(SimulationRun).order_by(desc(SimulationRun.injected_at)).limit(50))
    return [
        {
            "id": s.id,
            "scenario_type": s.scenario_type,
            "target_device_id": s.target_device_id,
            "target_container": s.target_container,
            "parameters_json": s.parameters_json,
            "status": s.status,
            "injected_at": s.injected_at,
            "detected_at": s.detected_at,
            "alert_generated_at": s.alert_generated_at,
            "recovered_at": s.recovered_at,
            "accuracy_notes": s.accuracy_notes,
            "created_by": s.created_by,
        }
        for s in res.scalars().all()
    ]


@simulations_router.post("/inject")
async def trigger_simulation(
    payload: SimulationRequest,
    request: Request,
    user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    try:
        sim = await inject_simulation(db, payload, user.username)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    db.add(
        AuditLog(
            user_id=user.id,
            username=user.username,
            action="simulations.inject",
            target=f"{payload.scenario_type}:{payload.target_container}",
            ip_address=get_client_ip(request),
        )
    )
    await db.commit()
    return {
        "id": sim.id,
        "scenario_type": sim.scenario_type,
        "target_container": sim.target_container,
        "status": sim.status,
        "injected_at": sim.injected_at,
        "notes": sim.accuracy_notes,
    }


@simulations_router.post("/reset")
async def reset_simulations(
    request: Request,
    user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    result = await reset_all_simulations(db, user.username)
    db.add(
        AuditLog(
            user_id=user.id,
            username=user.username,
            action="simulations.reset",
            target="all_lab_nodes",
            ip_address=get_client_ip(request),
        )
    )
    await db.commit()
    return result


@ws_router.websocket("/ws/live")
async def websocket_live(websocket: WebSocket, token: str = Query(default="")):
    if not token:
        await websocket.close(code=4401)
        return
    try:
        decode_access_token(token)
    except HTTPException:
        await websocket.close(code=4401)
        return

    await ws_manager.connect(websocket)
    try:
        await websocket.send_json(
            {"type": "connected", "engine": monitoring_engine.status_summary}
        )
        while True:
            # Keep socket alive and allow client pings
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong", "engine": monitoring_engine.status_summary})
    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)
    except Exception:
        await ws_manager.disconnect(websocket)
