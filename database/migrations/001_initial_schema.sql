-- NetPulse PostgreSQL Baseline Schema Reference
-- Note: SQLAlchemy metadata.create_all() automatically creates missing tables at startup,
-- and this SQL migration provides explicit DDL documentation and manual migration support.

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(64) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(128) NOT NULL DEFAULT 'NOC Engineer',
    role VARCHAR(32) NOT NULL DEFAULT 'viewer',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS snmp_credentials (
    id SERIAL PRIMARY KEY,
    name VARCHAR(128) UNIQUE NOT NULL,
    version VARCHAR(16) NOT NULL DEFAULT 'v2c',
    community_encrypted TEXT,
    v3_username VARCHAR(128),
    v3_auth_protocol VARCHAR(16),
    v3_auth_key_encrypted TEXT,
    v3_priv_protocol VARCHAR(16),
    v3_priv_key_encrypted TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS devices (
    id SERIAL PRIMARY KEY,
    name VARCHAR(128) NOT NULL,
    hostname VARCHAR(255),
    ip_address VARCHAR(64) UNIQUE NOT NULL,
    mac_address VARCHAR(64),
    device_type VARCHAR(64) NOT NULL DEFAULT 'Other',
    os_info VARCHAR(255),
    vendor VARCHAR(128),
    location VARCHAR(128),
    discovery_source VARCHAR(16) NOT NULL DEFAULT 'manual',
    is_lab_device BOOLEAN NOT NULL DEFAULT FALSE,
    container_name VARCHAR(64),
    is_monitored BOOLEAN NOT NULL DEFAULT TRUE,
    snmp_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    snmp_version VARCHAR(16) NOT NULL DEFAULT 'none',
    snmp_port INTEGER NOT NULL DEFAULT 161,
    snmp_credential_id INTEGER REFERENCES snmp_credentials(id) ON DELETE SET NULL,
    ssh_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    ssh_port INTEGER NOT NULL DEFAULT 22,
    monitored_ports JSONB DEFAULT '[]'::jsonb,
    agent_url VARCHAR(255),
    status VARCHAR(24) NOT NULL DEFAULT 'unknown',
    consecutive_failures INTEGER NOT NULL DEFAULT 0,
    last_seen_at TIMESTAMPTZ,
    last_failure_at TIMESTAMPTZ,
    avg_latency_ms DOUBLE PRECISION,
    packet_loss_pct DOUBLE PRECISION,
    cpu_usage DOUBLE PRECISION,
    memory_usage DOUBLE PRECISION,
    auto_detected_metadata JSONB DEFAULT '{}'::jsonb,
    manual_metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
