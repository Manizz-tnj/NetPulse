"""SQLAlchemy ORM models for NetPulse."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(128), default="NOC Engineer")
    role: Mapped[str] = mapped_column(String(32), default="viewer", nullable=False)  # admin | operator | viewer
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class SnmpCredential(Base):
    __tablename__ = "snmp_credentials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    version: Mapped[str] = mapped_column(String(16), default="v2c", nullable=False)  # v2c | v3
    community_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    v3_username: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    v3_auth_protocol: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)  # SHA | MD5
    v3_auth_key_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    v3_priv_protocol: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)  # AES | DES
    v3_priv_key_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class Device(Base):
    __tablename__ = "devices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    hostname: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    ip_address: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    mac_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    device_type: Mapped[str] = mapped_column(String(64), default="Other", nullable=False)
    os_info: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    vendor: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    location: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    discovery_source: Mapped[str] = mapped_column(String(16), default="manual", nullable=False)  # manual | auto
    is_lab_device: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    container_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    # Monitoring capabilities
    is_monitored: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    snmp_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    snmp_version: Mapped[str] = mapped_column(String(16), default="none", nullable=False)  # none | v2c | v3
    snmp_port: Mapped[int] = mapped_column(Integer, default=161, nullable=False)
    snmp_credential_id: Mapped[Optional[int]] = mapped_column(ForeignKey("snmp_credentials.id", ondelete="SET NULL"), nullable=True)
    ssh_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ssh_port: Mapped[int] = mapped_column(Integer, default=22, nullable=False)
    monitored_ports: Mapped[Optional[list]] = mapped_column(JSON, default=list, nullable=True)
    agent_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Live status summary
    status: Mapped[str] = mapped_column(String(24), default="unknown", nullable=False, index=True)  # online|offline|warning|critical|unknown
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_failure_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    avg_latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    packet_loss_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    cpu_usage: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    memory_usage: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    auto_detected_metadata: Mapped[Optional[dict]] = mapped_column(JSON, default=dict, nullable=True)
    manual_metadata: Mapped[Optional[dict]] = mapped_column(JSON, default=dict, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    interfaces = relationship("Interface", back_populates="device", cascade="all, delete-orphan")
    metrics = relationship("MonitoringMetric", back_populates="device", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="device", cascade="all, delete-orphan")


class Interface(Base):
    __tablename__ = "interfaces"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True)
    if_index: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    mac_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    speed_mbps: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    admin_status: Mapped[str] = mapped_column(String(24), default="unknown", nullable=False)
    oper_status: Mapped[str] = mapped_column(String(24), default="unknown", nullable=False)
    in_octets: Mapped[int] = mapped_column(Float, default=0.0, nullable=False)
    out_octets: Mapped[int] = mapped_column(Float, default=0.0, nullable=False)
    in_bps: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    out_bps: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    utilization_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    in_errors: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    out_errors: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    in_discards: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    out_discards: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_polled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    device = relationship("Device", back_populates="interfaces")

    __table_args__ = (Index("ix_interfaces_device_ifindex", "device_id", "if_index", unique=True),)


class MonitoringMetric(Base):
    __tablename__ = "monitoring_metrics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True)
    interface_id: Mapped[Optional[int]] = mapped_column(ForeignKey("interfaces.id", ondelete="SET NULL"), nullable=True)
    metric_type: Mapped[str] = mapped_column(String(32), default="poll", nullable=False)  # poll | snmp | agent | service
    latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    min_latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    max_latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    packet_loss_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    tcp_rtt_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    dns_rtt_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    cpu_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    memory_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    in_bps: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    out_bps: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    in_errors: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    out_errors: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    availability: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    device = relationship("Device", back_populates="metrics")


class Incident(Base):
    __tablename__ = "incidents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    severity: Mapped[str] = mapped_column(String(24), default="warning", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="open", nullable=False, index=True)  # open | acknowledged | resolved
    consecutive_triggers: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_lab_simulation: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    root_cause_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    acknowledged_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    incident_id: Mapped[Optional[int]] = mapped_column(ForeignKey("incidents.id", ondelete="SET NULL"), nullable=True, index=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True)
    device_name: Mapped[str] = mapped_column(String(128), nullable=False)
    ip_address: Mapped[str] = mapped_column(String(64), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(24), default="warning", nullable=False, index=True)  # warning | critical
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False, index=True)  # active | acknowledged | resolved
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    metric_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    threshold_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_lab_simulation: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    acknowledged_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    device = relationship("Device", back_populates="alerts")


class DiagnosticResult(Base):
    __tablename__ = "diagnostic_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[Optional[int]] = mapped_column(ForeignKey("devices.id", ondelete="SET NULL"), nullable=True, index=True)
    incident_id: Mapped[Optional[int]] = mapped_column(ForeignKey("incidents.id", ondelete="SET NULL"), nullable=True)
    target_ip: Mapped[str] = mapped_column(String(64), nullable=False)
    triggered_by: Mapped[str] = mapped_column(String(64), default="system", nullable=False)
    problem_summary: Mapped[str] = mapped_column(String(255), nullable=False)
    checks_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    possible_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    recommended_checks_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    raw_output: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)
    duration_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class NetworkEvent(Base):
    __tablename__ = "network_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[Optional[int]] = mapped_column(ForeignKey("devices.id", ondelete="SET NULL"), nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)  # status_change | alert_new | alert_resolved | discovery | simulation | monitor_error
    severity: Mapped[str] = mapped_column(String(24), default="info", nullable=False)
    source: Mapped[str] = mapped_column(String(64), default="monitor", nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    details_json: Mapped[Optional[dict]] = mapped_column(JSON, default=dict, nullable=True)
    is_lab_simulation: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class MonitoringConfiguration(Base):
    __tablename__ = "monitoring_configurations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    value_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    description: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    updated_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    username: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(128), nullable=False)
    target: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    details_json: Mapped[Optional[dict]] = mapped_column(JSON, default=dict, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class TopologyLink(Base):
    __tablename__ = "topology_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), nullable=False)
    target_device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), nullable=False)
    source_interface: Mapped[str] = mapped_column(String(64), default="eth0", nullable=False)
    target_interface: Mapped[str] = mapped_column(String(64), default="eth0", nullable=False)
    link_type: Mapped[str] = mapped_column(String(32), default="access", nullable=False)  # uplink | access | management
    bandwidth_mbps: Mapped[float] = mapped_column(Float, default=1000.0, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="up", nullable=False)


class SimulationRun(Base):
    __tablename__ = "simulation_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    scenario_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target_device_id: Mapped[Optional[int]] = mapped_column(ForeignKey("devices.id", ondelete="SET NULL"), nullable=True)
    target_container: Mapped[str] = mapped_column(String(64), nullable=False)
    parameters_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False)  # active | recovered | failed
    injected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    detected_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    alert_generated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    recovered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    accuracy_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by: Mapped[str] = mapped_column(String(64), default="admin", nullable=False)
