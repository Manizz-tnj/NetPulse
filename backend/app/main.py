"""NetPulse FastAPI Application Entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.alerts import router as alerts_router
from app.api.auth import router as auth_router
from app.api.devices import router as devices_router
from app.api.diagnostics import router as diagnostics_router
from app.api.metrics import router as metrics_router
from app.api.system import (
    reports_router,
    settings_router,
    simulations_router,
    ws_router,
)
from app.api.topology import router as topology_router
from app.api.traffic import router as traffic_router
from app.core.config import get_settings
from app.database.init_db import init_database_schema, seed_initial_data
from app.database.session import AsyncSessionLocal
from app.monitoring.engine import monitoring_engine

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_database_schema()
    async with AsyncSessionLocal() as db:
        await seed_initial_data(db)
    monitoring_engine.start()
    try:
        yield
    finally:
        await monitoring_engine.stop()


app = FastAPI(
    title="NetPulse API",
    description="Real-Time Enterprise Network Monitoring and Automated Troubleshooting Platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health():
    return {"status": "healthy", "service": "netpulse-backend", "engine": monitoring_engine.status_summary}


app.include_router(auth_router, prefix=settings.API_PREFIX)
app.include_router(devices_router, prefix=settings.API_PREFIX)
app.include_router(metrics_router, prefix=settings.API_PREFIX)
app.include_router(topology_router, prefix=settings.API_PREFIX)
app.include_router(alerts_router, prefix=settings.API_PREFIX)
app.include_router(diagnostics_router, prefix=settings.API_PREFIX)
app.include_router(traffic_router, prefix=settings.API_PREFIX)
app.include_router(reports_router, prefix=settings.API_PREFIX)
app.include_router(settings_router, prefix=settings.API_PREFIX)
app.include_router(simulations_router, prefix=settings.API_PREFIX)
app.include_router(ws_router)
