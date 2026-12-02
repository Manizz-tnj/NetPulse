"""Database schema initialization and baseline seeding."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import encrypt_secret, hash_password
from app.database.session import Base, engine
from app.models.models import (
    Device,
    MonitoringConfiguration,
    SnmpCredential,
    TopologyLink,
    User,
)
from app.schemas.schemas import ThresholdConfig


async def init_database_schema() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def seed_initial_data(db: AsyncSession) -> None:
    settings = get_settings()

    # 1. Bootstrap admin user if users table is empty
    user_exists = (await db.execute(select(User.id).limit(1))).scalar_one_or_none()
    if user_exists is None:
        db.add(
            User(
                username=settings.ADMIN_USERNAME,
                email=settings.ADMIN_EMAIL,
                password_hash=hash_password(settings.ADMIN_PASSWORD),
                full_name="NOC Lead Administrator",
                role="admin",
                is_active=True,
            )
        )

    # 2. Default monitoring configuration
    cfg_exists = (
        await db.execute(
            select(MonitoringConfiguration).where(MonitoringConfiguration.key == "thresholds")
        )
    ).scalar_one_or_none()
    if cfg_exists is None:
        defaults = ThresholdConfig(
            poll_interval_seconds=settings.DEFAULT_POLL_INTERVAL_SECONDS,
            dns_server=settings.LAB_DNS_SERVER,
            dns_test_domain=settings.LAB_DNS_TEST_DOMAIN,
            packet_capture_enabled=settings.PACKET_CAPTURE_ENABLED,
            packet_capture_interface=settings.PACKET_CAPTURE_INTERFACE,
        )
        db.add(
            MonitoringConfiguration(
                key="thresholds",
                value_json=defaults.model_dump(),
                description="Global polling interval, fault thresholds, DNS probe, and capture settings",
                updated_by="system",
            )
        )

    # 3. Default encrypted SNMP credentials from environment variables
    cred_v2 = (
        await db.execute(select(SnmpCredential).where(SnmpCredential.name == "Lab-SNMPv2c"))
    ).scalar_one_or_none()
    if cred_v2 is None and settings.SNMP_V2_COMMUNITY:
        cred_v2 = SnmpCredential(
            name="Lab-SNMPv2c",
            version="v2c",
            community_encrypted=encrypt_secret(settings.SNMP_V2_COMMUNITY),
        )
        db.add(cred_v2)
        await db.flush()

    cred_v3 = (
        await db.execute(select(SnmpCredential).where(SnmpCredential.name == "Lab-SNMPv3-AuthPriv"))
    ).scalar_one_or_none()
    if cred_v3 is None and settings.SNMP_V3_USER and settings.SNMP_V3_AUTH_PASS:
        cred_v3 = SnmpCredential(
            name="Lab-SNMPv3-AuthPriv",
            version="v3",
            v3_username=settings.SNMP_V3_USER,
            v3_auth_protocol="SHA",
            v3_auth_key_encrypted=encrypt_secret(settings.SNMP_V3_AUTH_PASS),
            v3_priv_protocol="AES",
            v3_priv_key_encrypted=encrypt_secret(settings.SNMP_V3_PRIV_PASS),
        )
        db.add(cred_v3)
        await db.flush()

    # 4. Seed initial virtual enterprise lab inventory if empty (status starts 'unknown' until real poll)
    dev_exists = (await db.execute(select(Device.id).limit(1))).scalar_one_or_none()
    if dev_exists is None:
        v2_id = cred_v2.id if cred_v2 else None
        v3_id = cred_v3.id if cred_v3 else None
        lab_devices = [
            Device(
                name="Core-Router-01",
                hostname="router.lab.internal",
                ip_address="192.168.10.1",
                device_type="Router",
                location="Core-Rack-A1",
                discovery_source="manual",
                is_lab_device=True,
                container_name="lab-router",
                snmp_enabled=bool(v3_id or v2_id),
                snmp_version="v3" if v3_id else ("v2c" if v2_id else "none"),
                snmp_credential_id=v3_id or v2_id,
                ssh_enabled=True,
                monitored_ports=[53, 22],
                status="unknown",
                manual_metadata={"role": "Default Gateway & DNS Server"},
            ),
            Device(
                name="Core-Switch-01",
                hostname="switch.lab.internal",
                ip_address="192.168.10.2",
                device_type="Switch",
                location="Core-Rack-A2",
                discovery_source="manual",
                is_lab_device=True,
                container_name="lab-switch",
                snmp_enabled=bool(v2_id),
                snmp_version="v2c" if v2_id else "none",
                snmp_credential_id=v2_id,
                monitored_ports=[],
                status="unknown",
                manual_metadata={"role": "Virtual L2 Access Switch"},
            ),
            Device(
                name="Enterprise-Web-01",
                hostname="web.lab.internal",
                ip_address="192.168.10.10",
                device_type="Linux Server",
                location="App-Tier-B1",
                discovery_source="manual",
                is_lab_device=True,
                container_name="lab-web",
                snmp_enabled=bool(v2_id),
                snmp_version="v2c" if v2_id else "none",
                snmp_credential_id=v2_id,
                ssh_enabled=True,
                monitored_ports=[80, 22],
                status="unknown",
                manual_metadata={"role": "Production Nginx Web Server"},
            ),
            Device(
                name="Enterprise-DB-01",
                hostname="db.lab.internal",
                ip_address="192.168.10.20",
                device_type="Linux Server",
                location="Data-Tier-C1",
                discovery_source="manual",
                is_lab_device=True,
                container_name="lab-db",
                snmp_enabled=bool(v2_id),
                snmp_version="v2c" if v2_id else "none",
                snmp_credential_id=v2_id,
                monitored_ports=[5432],
                status="unknown",
                manual_metadata={"role": "Enterprise PostgreSQL 16 Server"},
            ),
            Device(
                name="Workstation-01",
                hostname="client1.lab.internal",
                ip_address="192.168.10.30",
                device_type="Workstation",
                location="Floor-2-Desk-10",
                discovery_source="manual",
                is_lab_device=True,
                container_name="lab-client1",
                snmp_enabled=bool(v2_id),
                snmp_version="v2c" if v2_id else "none",
                snmp_credential_id=v2_id,
                monitored_ports=[],
                status="unknown",
                manual_metadata={"role": "Active Traffic Client"},
            ),
            Device(
                name="Workstation-02",
                hostname="client2.lab.internal",
                ip_address="192.168.10.40",
                device_type="Workstation",
                location="Floor-2-Desk-14",
                discovery_source="manual",
                is_lab_device=True,
                container_name="lab-client2",
                snmp_enabled=False,
                snmp_version="none",
                monitored_ports=[],
                status="unknown",
                manual_metadata={"role": "ICMP-Only Workstation (No SNMP)"},
            ),
            Device(
                name="Monitoring-Agent-01",
                hostname="agent.lab.internal",
                ip_address="192.168.10.50",
                device_type="Linux Server",
                location="Management-Zone",
                discovery_source="manual",
                is_lab_device=True,
                container_name="lab-agent",
                snmp_enabled=False,
                snmp_version="none",
                monitored_ports=[8081],
                agent_url="http://192.168.10.50:8081",
                status="unknown",
                manual_metadata={"role": "Telemetry Agent (psutil + /proc/net/dev)"},
            ),
            Device(
                name="NetPulse-Server",
                hostname="netpulse.lab.internal",
                ip_address="192.168.10.100",
                device_type="Linux Server",
                location="NOC-Core",
                discovery_source="manual",
                is_lab_device=True,
                container_name="netpulse-backend",
                snmp_enabled=False,
                snmp_version="none",
                monitored_ports=[8000],
                status="unknown",
                manual_metadata={"role": "NetPulse Central Monitoring Server"},
            ),
        ]
        db.add_all(lab_devices)
        await db.flush()

        by_ip = {d.ip_address: d.id for d in lab_devices}
        links = [
            ("192.168.10.1", "192.168.10.2", "uplink"),
            ("192.168.10.2", "192.168.10.10", "access"),
            ("192.168.10.2", "192.168.10.20", "access"),
            ("192.168.10.2", "192.168.10.30", "access"),
            ("192.168.10.2", "192.168.10.40", "access"),
            ("192.168.10.2", "192.168.10.50", "management"),
            ("192.168.10.2", "192.168.10.100", "management"),
        ]
        for src_ip, dst_ip, ltype in links:
            db.add(
                TopologyLink(
                    source_device_id=by_ip[src_ip],
                    target_device_id=by_ip[dst_ip],
                    source_interface="eth0",
                    target_interface="eth0",
                    link_type=ltype,
                    bandwidth_mbps=1000.0,
                    status="up",
                )
            )

    await db.commit()
