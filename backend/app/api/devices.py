"""Device inventory and network discovery API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_client_ip, get_current_user, require_roles, validate_safe_ip
from app.database.session import get_db
from app.models.models import AuditLog, Device, TopologyLink, User
from app.monitoring.discovery import discover_subnet
from app.schemas.schemas import DeviceCreate, DeviceOut, DeviceUpdate, DiscoveryRequest

router = APIRouter(prefix="/devices", tags=["devices"])


@router.get("", response_model=list[DeviceOut])
async def list_devices(
    status_filter: str | None = None,
    device_type: str | None = None,
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Device).order_by(Device.ip_address)
    if status_filter:
        stmt = stmt.where(Device.status == status_filter)
    if device_type:
        stmt = stmt.where(Device.device_type == device_type)
    res = await db.execute(stmt)
    return list(res.scalars().all())


@router.post("", response_model=DeviceOut, status_code=201)
async def create_device(
    payload: DeviceCreate,
    request: Request,
    user: User = Depends(require_roles("admin", "operator")),
    db: AsyncSession = Depends(get_db),
):
    safe_ip = validate_safe_ip(payload.ip_address)
    dup = (await db.execute(select(Device).where(Device.ip_address == safe_ip))).scalar_one_or_none()
    if dup:
        raise HTTPException(status_code=409, detail=f"Device with IP {safe_ip} already exists")

    dev = Device(
        name=payload.name,
        hostname=payload.hostname,
        ip_address=safe_ip,
        device_type=payload.device_type,
        os_info=payload.os_info,
        vendor=payload.vendor,
        location=payload.location,
        discovery_source="manual",
        is_lab_device=safe_ip.startswith("192.168.10."),
        is_monitored=payload.is_monitored,
        snmp_enabled=payload.snmp_enabled,
        snmp_version=payload.snmp_version,
        snmp_port=payload.snmp_port,
        snmp_credential_id=payload.snmp_credential_id,
        ssh_enabled=payload.ssh_enabled,
        ssh_port=payload.ssh_port,
        monitored_ports=payload.monitored_ports,
        agent_url=payload.agent_url,
        manual_metadata=payload.manual_metadata,
        status="unknown",
    )
    db.add(dev)
    await db.flush()

    # Connect to Core Switch in topology if present
    sw = (await db.execute(select(Device).where(Device.device_type == "Switch").limit(1))).scalar_one_or_none()
    if sw and sw.id != dev.id:
        db.add(
            TopologyLink(
                source_device_id=sw.id,
                target_device_id=dev.id,
                link_type="access",
                bandwidth_mbps=1000.0,
                status="up",
            )
        )

    db.add(
        AuditLog(
            user_id=user.id,
            username=user.username,
            action="devices.create",
            target=safe_ip,
            ip_address=get_client_ip(request),
        )
    )
    await db.commit()
    await db.refresh(dev)
    return dev


@router.get("/{device_id}", response_model=DeviceOut)
async def get_device(
    device_id: int,
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    dev = (await db.execute(select(Device).where(Device.id == device_id))).scalar_one_or_none()
    if dev is None:
        raise HTTPException(status_code=404, detail="Device not found")
    return dev


@router.patch("/{device_id}", response_model=DeviceOut)
async def update_device(
    device_id: int,
    payload: DeviceUpdate,
    request: Request,
    user: User = Depends(require_roles("admin", "operator")),
    db: AsyncSession = Depends(get_db),
):
    dev = (await db.execute(select(Device).where(Device.id == device_id))).scalar_one_or_none()
    if dev is None:
        raise HTTPException(status_code=404, detail="Device not found")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(dev, field, val)
    db.add(
        AuditLog(
            user_id=user.id,
            username=user.username,
            action="devices.update",
            target=dev.ip_address,
            ip_address=get_client_ip(request),
        )
    )
    await db.commit()
    await db.refresh(dev)
    return dev


@router.delete("/{device_id}")
async def delete_device(
    device_id: int,
    request: Request,
    user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    dev = (await db.execute(select(Device).where(Device.id == device_id))).scalar_one_or_none()
    if dev is None:
        raise HTTPException(status_code=404, detail="Device not found")
    ip = dev.ip_address
    await db.delete(dev)
    db.add(
        AuditLog(
            user_id=user.id,
            username=user.username,
            action="devices.delete",
            target=ip,
            ip_address=get_client_ip(request),
        )
    )
    await db.commit()
    return {"deleted": True, "device_id": device_id}


@router.post("/discover")
async def run_discovery(
    payload: DiscoveryRequest,
    request: Request,
    user: User = Depends(require_roles("admin", "operator")),
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await discover_subnet(db, payload.cidr)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    db.add(
        AuditLog(
            user_id=user.id,
            username=user.username,
            action="devices.discover",
            target=payload.cidr,
            details_json={"reachable": result["reachable_count"]},
            ip_address=get_client_ip(request),
        )
    )
    await db.commit()
    return result
