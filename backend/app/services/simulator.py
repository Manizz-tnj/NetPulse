"""Controlled Virtual Network Lab Failure Simulation Engine.

All simulations operate ONLY on strictly allowlisted lab-* containers via the
Docker Engine API (no arbitrary shell execution) and record real detection,
alerting, and recovery timings.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any, Dict, List

import docker
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ws_manager import ws_manager
from app.models.models import Device, NetworkEvent, SimulationRun
from app.schemas.schemas import SimulationRequest

ALLOWED_LAB_CONTAINERS = {
    "lab-router",
    "lab-switch",
    "lab-web",
    "lab-db",
    "lab-client1",
    "lab-client2",
    "lab-agent",
}

CONTAINER_TO_IP = {
    "lab-router": "192.168.10.1",
    "lab-switch": "192.168.10.2",
    "lab-web": "192.168.10.10",
    "lab-db": "192.168.10.20",
    "lab-client1": "192.168.10.30",
    "lab-client2": "192.168.10.40",
    "lab-agent": "192.168.10.50",
}


def _get_docker_client() -> docker.DockerClient:
    return docker.from_env()


def _exec_in_container(client: docker.DockerClient, container_name: str, cmd: List[str]) -> tuple[int, str]:
    if container_name not in ALLOWED_LAB_CONTAINERS:
        raise ValueError(f"Container {container_name} is not an authorized lab target")
    container = client.containers.get(container_name)
    exit_code, output = container.exec_run(cmd, privileged=False)
    return exit_code, output.decode("utf-8", errors="replace")


async def inject_simulation(db: AsyncSession, req: SimulationRequest, username: str) -> SimulationRun:
    if req.target_container not in ALLOWED_LAB_CONTAINERS:
        raise ValueError("Unauthorized simulation target")

    dev_res = await db.execute(
        select(Device).where(Device.container_name == req.target_container)
    )
    device = dev_res.scalar_one_or_none()
    if device is None:
        dev_res = await db.execute(
            select(Device).where(Device.ip_address == CONTAINER_TO_IP[req.target_container])
        )
        device = dev_res.scalar_one_or_none()

    now = datetime.now(timezone.utc)
    params = {
        "latency_ms": req.latency_ms,
        "loss_pct": req.loss_pct,
        "port": req.port,
        "duration_seconds": req.duration_seconds,
    }

    def _run_docker_action() -> str:
        client = _get_docker_client()
        target = req.target_container
        if req.scenario_type == "server_shutdown":
            c = client.containers.get(target)
            c.stop(timeout=3)
            return f"Stopped container {target}"
        elif req.scenario_type == "container_disconnect":
            net = client.networks.get("netpulse_enterprise_lan")
            c = client.containers.get(target)
            net.disconnect(c)
            return f"Disconnected {target} from netpulse_enterprise_lan"
        elif req.scenario_type == "network_latency":
            code, out = _exec_in_container(
                client,
                target,
                ["tc", "qdisc", "replace", "dev", "eth0", "root", "netem", "delay", f"{req.latency_ms}ms", "15ms"],
            )
            if code != 0:
                raise RuntimeError(f"tc netem failed: {out}")
            return f"Injected {req.latency_ms}ms netem delay on {target} eth0"
        elif req.scenario_type == "packet_loss":
            code, out = _exec_in_container(
                client,
                target,
                ["tc", "qdisc", "replace", "dev", "eth0", "root", "netem", "loss", f"{req.loss_pct}%"],
            )
            if code != 0:
                raise RuntimeError(f"tc netem loss failed: {out}")
            return f"Injected {req.loss_pct}% packet loss on {target} eth0"
        elif req.scenario_type == "port_failure":
            code, out = _exec_in_container(
                client,
                target,
                ["iptables", "-A", "INPUT", "-p", "tcp", "--dport", str(req.port), "-j", "DROP"],
            )
            if code != 0:
                raise RuntimeError(f"iptables failed: {out}")
            return f"Blocked TCP port {req.port} via iptables on {target}"
        elif req.scenario_type == "dns_failure":
            code, out = _exec_in_container(
                client,
                "lab-router",
                ["iptables", "-A", "INPUT", "-p", "udp", "--dport", "53", "-j", "DROP"],
            )
            if code != 0:
                raise RuntimeError(f"iptables DNS block failed: {out}")
            return "Blocked UDP/53 DNS traffic on lab-router"
        elif req.scenario_type == "high_traffic":
            target_ip = CONTAINER_TO_IP.get(target, "192.168.10.10")
            if target_ip == "192.168.10.30":
                target_ip = "192.168.10.10"
            c = client.containers.get("lab-client1")
            c.exec_run(
                ["iperf3", "-c", target_ip, "-t", str(min(req.duration_seconds, 30)), "-b", "35M"],
                detach=True,
            )
            return f"Started iperf3 35Mbps traffic burst from lab-client1 to {target_ip}"
        return "Completed"

    action_summary = await asyncio.to_thread(_run_docker_action)

    sim = SimulationRun(
        scenario_type=req.scenario_type,
        target_device_id=device.id if device else None,
        target_container=req.target_container,
        parameters_json=params,
        status="active",
        injected_at=now,
        accuracy_notes=action_summary,
        created_by=username,
    )
    db.add(sim)
    db.add(
        NetworkEvent(
            device_id=device.id if device else None,
            event_type="simulation",
            severity="warning",
            source="lab_simulator",
            message=f"[LAB SIMULATION] {action_summary}",
            details_json={"scenario": req.scenario_type, "container": req.target_container, "params": params},
            is_lab_simulation=True,
            created_at=now,
        )
    )
    await db.commit()
    await db.refresh(sim)
    await ws_manager.broadcast(
        "simulation_update",
        {"action": "injected", "id": sim.id, "scenario": req.scenario_type, "target": req.target_container},
    )
    return sim


async def reset_all_simulations(db: AsyncSession, username: str) -> Dict[str, Any]:
    """Restore all lab containers, network attachments, tc qdiscs, and iptables rules."""

    def _reset_docker() -> List[str]:
        client = _get_docker_client()
        notes: List[str] = []
        net = client.networks.get("netpulse_enterprise_lan")
        for name in sorted(ALLOWED_LAB_CONTAINERS):
            try:
                c = client.containers.get(name)
                if c.status != "running":
                    c.start()
                    notes.append(f"Started {name}")
                c.reload()
                attached = net.name in (c.attrs.get("NetworkSettings", {}).get("Networks") or {})
                if not attached:
                    net.connect(c, ipv4_address=CONTAINER_TO_IP[name])
                    notes.append(f"Reconnected {name} to {net.name}")
                if name != "lab-agent":
                    _exec_in_container(client, name, ["tc", "qdisc", "del", "dev", "eth0", "root"])
                    _exec_in_container(client, name, ["iptables", "-F", "INPUT"])
            except Exception as exc:
                notes.append(f"{name}: {exc}")
        return notes

    notes = await asyncio.to_thread(_reset_docker)
    now = datetime.now(timezone.utc)
    active_res = await db.execute(select(SimulationRun).where(SimulationRun.status == "active"))
    for sim in active_res.scalars().all():
        sim.status = "recovered"
        sim.recovered_at = now

    db.add(
        NetworkEvent(
            event_type="simulation",
            severity="info",
            source="lab_simulator",
            message="[LAB SIMULATION] All virtual lab nodes & impairment rules reset to baseline",
            details_json={"notes": notes, "reset_by": username},
            is_lab_simulation=True,
            created_at=now,
        )
    )
    await db.commit()
    await ws_manager.broadcast("simulation_update", {"action": "reset"})
    return {"status": "reset_complete", "details": notes}
