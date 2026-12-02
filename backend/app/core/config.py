"""NetPulse application configuration loaded from environment variables."""

from __future__ import annotations

import ipaddress
from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "NetPulse"
    APP_TAGLINE: str = "Real-Time Network Visibility. Intelligent Fault Detection. Automated Troubleshooting."
    API_PREFIX: str = "/api"

    # Database: PostgreSQL in Docker, SQLite supported for lightweight local/test runs
    DATABASE_URL: str = "sqlite+aiosqlite:///./netpulse_dev.db"

    # Security
    NETPULSE_SECRET_KEY: str = "dev-insecure-fallback-override-in-env-32chars"
    NETPULSE_FERNET_KEY: str = ""
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    JWT_ALGORITHM: str = "HS256"

    # Bootstrap admin user (created only if users table is empty)
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = "ChangeMeAdmin!2026"
    ADMIN_EMAIL: str = "noc-admin@netpulse.local"

    # Monitoring defaults
    DEFAULT_POLL_INTERVAL_SECONDS: int = 5
    DISCOVERY_CIDR: str = "192.168.10.0/24"
    AUTHORIZED_NETWORKS: str = "192.168.10.0/24,127.0.0.1/32"
    LAB_DNS_SERVER: str = "192.168.10.1"
    LAB_DNS_TEST_DOMAIN: str = "web.lab.internal"

    # Packet capture (optional)
    PACKET_CAPTURE_ENABLED: bool = False
    PACKET_CAPTURE_INTERFACE: str = "eth0"

    # Lab credentials injected via env (never hardcoded)
    SNMP_V2_COMMUNITY: str = ""
    SNMP_V3_USER: str = ""
    SNMP_V3_AUTH_PASS: str = ""
    SNMP_V3_PRIV_PASS: str = ""
    AGENT_SHARED_TOKEN: str = ""

    # CORS origins
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173"

    @property
    def authorized_cidrs(self) -> List[ipaddress.IPv4Network | ipaddress.IPv6Network]:
        cidrs = []
        for raw in self.AUTHORIZED_NETWORKS.split(","):
            raw = raw.strip()
            if raw:
                cidrs.append(ipaddress.ip_network(raw, strict=False))
        return cidrs

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
