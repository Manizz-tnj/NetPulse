"""Network interfaces and topology API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.database.session import get_db
from app.models.models import Device, Interface, TopologyLink, User
from app.schemas.schemas import InterfaceOut

router = APIRouter(tags=["interfaces-topology"])


@router.get("/interfaces", response_model=list[InterfaceOut])
async def list_interfaces(
    device_id: int | None = None,
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(Interface, Device.name, Device.ip_address)
        .join(Device, Interface.device_id == Device.id)
        .order_by(Device.ip_address, Interface.if_index)
    )
    if device_id is not None:
        stmt = stmt.where(Interface.device_id == device_id)
    res = await db.execute(stmt)
    out = []
    for iface, dev_name, dev_ip in res.all():
        item = InterfaceOut.model_validate(iface)
        item.device_name = dev_name
        item.device_ip = dev_ip
        out.append(item)
    return out


@router.get("/topology")
async def get_topology(
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    devices = list((await db.execute(select(Device).order_by(Device.ip_address))).scalars().all())
    links = list((await db.execute(select(TopologyLink))).scalars().all())
    dev_map = {d.id: d for d in devices}

    nodes = [
        {
            "id": d.id,
            "name": d.name,
            "hostname": d.hostname,
            "ip_address": d.ip_address,
            "device_type": d.device_type,
            "status": d.status,
            "avg_latency_ms": d.avg_latency_ms,
            "packet_loss_pct": d.packet_loss_pct,
            "cpu_usage": d.cpu_usage,
            "memory_usage": d.memory_usage,
            "is_lab_device": d.is_lab_device,
        }
        for d in devices
    ]

    edges = []
    for lk in links:
        src = dev_map.get(lk.source_device_id)
        dst = dev_map.get(lk.target_device_id)
        if not src or not dst:
            continue
        if src.status == "offline" or dst.status == "offline":
            edge_status = "down"
        elif src.status in ("critical", "warning") or dst.status in ("critical", "warning"):
            edge_status = "degraded"
        elif src.status == "online" and dst.status == "online":
            edge_status = "up"
        else:
            edge_status = "unknown"

        edges.append(
            {
                "id": lk.id,
                "source": lk.source_device_id,
                "target": lk.target_device_id,
                "source_interface": lk.source_interface,
                "target_interface": lk.target_interface,
                "link_type": lk.link_type,
                "bandwidth_mbps": lk.bandwidth_mbps,
                "status": edge_status,
                "latency_ms": dst.avg_latency_ms,
            }
        )

    return {"nodes": nodes, "links": edges}
