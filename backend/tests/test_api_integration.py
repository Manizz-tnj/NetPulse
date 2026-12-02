"""FastAPI integration tests covering auth, devices, SNMP secret masking, alerts, and reports."""

from __future__ import annotations

import os
import tempfile

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

# Configure isolated SQLite test DB before importing app
_TMP_DB = os.path.join(tempfile.gettempdir(), "netpulse_test_api.db")
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_TMP_DB}"
os.environ["NETPULSE_SECRET_KEY"] = "test-secret-key-at-least-32-chars-long"
os.environ["ADMIN_USERNAME"] = "admin"
os.environ["ADMIN_PASSWORD"] = "TestAdminPass!2026"
os.environ["SNMP_V2_COMMUNITY"] = "lab_secret_comm"

from app.database.init_db import init_database_schema, seed_initial_data
from app.database.session import AsyncSessionLocal
from app.main import app


@pytest_asyncio.fixture
async def client():
    if os.path.exists(_TMP_DB):
        os.remove(_TMP_DB)
    await init_database_schema()
    async with AsyncSessionLocal() as db:
        await seed_initial_data(db)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    if os.path.exists(_TMP_DB):
        try:
            os.remove(_TMP_DB)
        except OSError:
            pass


@pytest.mark.asyncio
async def test_api_end_to_end_flow(client: AsyncClient):
    # 1. Health endpoint
    r = await client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["service"] == "netpulse-backend"

    # 2. Protected route rejects unauthenticated requests
    r_unauth = await client.get("/api/devices")
    assert r_unauth.status_code == 401

    # 3. Login
    r_login = await client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "TestAdminPass!2026"},
    )
    assert r_login.status_code == 200
    token = r_login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 4. List seeded devices
    r_devs = await client.get("/api/devices", headers=headers)
    assert r_devs.status_code == 200
    devs = r_devs.json()
    assert len(devs) >= 8
    first_id = devs[0]["id"]

    # 5. Get single device
    r_dev = await client.get(f"/api/devices/{first_id}", headers=headers)
    assert r_dev.status_code == 200
    assert r_dev.json()["ip_address"]

    # 6. Create manual device (authorized IP) & reject unauthorized IP
    r_bad = await client.post(
        "/api/devices",
        headers=headers,
        json={"name": "ExternalHost", "ip_address": "8.8.8.8", "device_type": "Other"},
    )
    assert r_bad.status_code == 403

    r_create = await client.post(
        "/api/devices",
        headers=headers,
        json={
            "name": "Lab-Printer-01",
            "ip_address": "192.168.10.60",
            "device_type": "Other",
            "location": "Floor-1",
        },
    )
    assert r_create.status_code == 201
    created_id = r_create.json()["id"]

    # 7. Topology & Interfaces & Metrics & Alerts & Reports
    assert (await client.get("/api/topology", headers=headers)).status_code == 200
    assert (await client.get("/api/interfaces", headers=headers)).status_code == 200
    assert (await client.get("/api/metrics", headers=headers)).status_code == 200
    assert (await client.get("/api/alerts", headers=headers)).status_code == 200
    assert (await client.get("/api/reports", headers=headers)).status_code == 200

    # 8. SNMP credentials MUST NEVER expose community strings
    r_creds = await client.get("/api/settings/snmp-credentials", headers=headers)
    assert r_creds.status_code == 200
    assert "lab_secret_comm" not in r_creds.text

    # 9. Clean up created device
    assert (await client.delete(f"/api/devices/{created_id}", headers=headers)).status_code == 200
