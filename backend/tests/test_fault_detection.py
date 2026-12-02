"""Rule-based fault detection tests (consecutive failures, duplicate prevention, auto-resolution)."""

from __future__ import annotations

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.alerts.detector import evaluate_device_faults
from app.database.session import Base
from app.models.models import Alert, Device, Incident
from app.schemas.schemas import ThresholdConfig


@pytest_asyncio.fixture
async def db_session() -> AsyncSession:
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_maker = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with session_maker() as session:
        yield session
    await engine.dispose()


@pytest.mark.asyncio
async def test_consecutive_failure_gating_no_duplicates_and_auto_resolve(db_session: AsyncSession):
    device = Device(
        name="Enterprise-Web-01",
        hostname="web.lab.internal",
        ip_address="192.168.10.10",
        device_type="Linux Server",
        status="online",
    )
    db_session.add(device)
    await db_session.commit()
    await db_session.refresh(device)

    thresholds = ThresholdConfig(consecutive_failures_threshold=2)
    counters: dict[tuple[int, str], int] = {}

    # 1st failure: should NOT raise alert yet (consecutive_failures_threshold=2)
    status1 = await evaluate_device_faults(
        db_session,
        device,
        thresholds,
        counters,
        is_reachable=False,
        latency_ms=None,
        packet_loss_pct=100.0,
        failed_ports=[],
        dns_failed=False,
        agent_failed=False,
        interface_issues=[],
    )
    await db_session.commit()
    assert status1 == "offline"
    alerts = list((await db_session.execute(select(Alert))).scalars().all())
    assert len(alerts) == 0

    # 2nd consecutive failure: MUST raise exactly 1 alert & 1 incident
    await evaluate_device_faults(
        db_session,
        device,
        thresholds,
        counters,
        is_reachable=False,
        latency_ms=None,
        packet_loss_pct=100.0,
        failed_ports=[],
        dns_failed=False,
        agent_failed=False,
        interface_issues=[],
    )
    await db_session.commit()
    alerts = list((await db_session.execute(select(Alert))).scalars().all())
    incidents = list((await db_session.execute(select(Incident))).scalars().all())
    assert len(alerts) == 1
    assert alerts[0].severity == "critical"
    assert alerts[0].status == "active"
    assert len(incidents) == 1

    # 3rd consecutive failure: MUST NOT create duplicate alert
    await evaluate_device_faults(
        db_session,
        device,
        thresholds,
        counters,
        is_reachable=False,
        latency_ms=None,
        packet_loss_pct=100.0,
        failed_ports=[],
        dns_failed=False,
        agent_failed=False,
        interface_issues=[],
    )
    await db_session.commit()
    alerts = list((await db_session.execute(select(Alert))).scalars().all())
    assert len(alerts) == 1

    # Recovery: MUST auto-resolve both alert and incident
    status_rec = await evaluate_device_faults(
        db_session,
        device,
        thresholds,
        counters,
        is_reachable=True,
        latency_ms=1.2,
        packet_loss_pct=0.0,
        failed_ports=[],
        dns_failed=False,
        agent_failed=False,
        interface_issues=[],
    )
    await db_session.commit()
    assert status_rec == "online"
    alerts = list((await db_session.execute(select(Alert))).scalars().all())
    incidents = list((await db_session.execute(select(Incident))).scalars().all())
    assert alerts[0].status == "resolved"
    assert alerts[0].resolved_at is not None
    assert incidents[0].status == "resolved"
