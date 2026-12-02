"""Pydantic v2 request and response schemas for NetPulse."""

from __future__ import annotations

from datetime import datetime
from typing import Any, List, Literal, Optional

from pydantic import BaseModel, Field

DeviceCategory = Literal[
    "Router",
    "Switch",
    "Linux Server",
    "Windows Host",
    "Workstation",
    "Firewall",
    "Other",
]


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


class UserOut(BaseModel):
    id: int
    username: str
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class UserCreateRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(default="NOC Operator", max_length=128)
    role: Literal["admin", "operator", "viewer"] = "operator"


class SnmpCredentialCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=128)
    version: Literal["v2c", "v3"] = "v2c"
    community: Optional[str] = None
    v3_username: Optional[str] = None
    v3_auth_protocol: Optional[Literal["SHA", "MD5"]] = "SHA"
    v3_auth_key: Optional[str] = None
    v3_priv_protocol: Optional[Literal["AES", "DES"]] = "AES"
    v3_priv_key: Optional[str] = None


class SnmpCredentialOut(BaseModel):
    id: int
    name: str
    version: str
    v3_username: Optional[str] = None
    v3_auth_protocol: Optional[str] = None
    v3_priv_protocol: Optional[str] = None
    has_community: bool = False
    has_v3_keys: bool = False
    created_at: datetime


class DeviceCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    hostname: Optional[str] = Field(default=None, max_length=255)
    ip_address: str = Field(..., min_length=7, max_length=64)
    device_type: DeviceCategory = "Other"
    os_info: Optional[str] = None
    vendor: Optional[str] = None
    location: Optional[str] = None
    is_monitored: bool = True
    snmp_enabled: bool = False
    snmp_version: Literal["none", "v2c", "v3"] = "none"
    snmp_port: int = Field(default=161, ge=1, le=65535)
    snmp_credential_id: Optional[int] = None
    ssh_enabled: bool = False
    ssh_port: int = Field(default=22, ge=1, le=65535)
    monitored_ports: List[int] = Field(default_factory=list)
    agent_url: Optional[str] = None
    manual_metadata: dict[str, Any] = Field(default_factory=dict)


class DeviceUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=128)
    hostname: Optional[str] = None
    device_type: Optional[DeviceCategory] = None
    os_info: Optional[str] = None
    location: Optional[str] = None
    is_monitored: Optional[bool] = None
    snmp_enabled: Optional[bool] = None
    snmp_version: Optional[Literal["none", "v2c", "v3"]] = None
    snmp_port: Optional[int] = Field(default=None, ge=1, le=65535)
    snmp_credential_id: Optional[int] = None
    monitored_ports: Optional[List[int]] = None
    agent_url: Optional[str] = None
    manual_metadata: Optional[dict[str, Any]] = None


class DeviceOut(BaseModel):
    id: int
    name: str
    hostname: Optional[str]
    ip_address: str
    mac_address: Optional[str]
    device_type: str
    os_info: Optional[str]
    vendor: Optional[str]
    location: Optional[str]
    discovery_source: str
    is_lab_device: bool
    container_name: Optional[str]
    is_monitored: bool
    snmp_enabled: bool
    snmp_version: str
    snmp_port: int
    snmp_credential_id: Optional[int]
    ssh_enabled: bool
    ssh_port: int
    monitored_ports: Optional[List[int]]
    agent_url: Optional[str]
    status: str
    consecutive_failures: int
    last_seen_at: Optional[datetime]
    last_failure_at: Optional[datetime]
    avg_latency_ms: Optional[float]
    packet_loss_pct: Optional[float]
    cpu_usage: Optional[float]
    memory_usage: Optional[float]
    auto_detected_metadata: Optional[dict[str, Any]]
    manual_metadata: Optional[dict[str, Any]]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class InterfaceOut(BaseModel):
    id: int
    device_id: int
    device_name: Optional[str] = None
    device_ip: Optional[str] = None
    if_index: int
    name: str
    description: Optional[str]
    mac_address: Optional[str]
    ip_address: Optional[str]
    speed_mbps: Optional[float]
    admin_status: str
    oper_status: str
    in_octets: float
    out_octets: float
    in_bps: float
    out_bps: float
    utilization_pct: Optional[float]
    in_errors: int
    out_errors: int
    in_discards: int
    out_discards: int
    last_polled_at: Optional[datetime]

    model_config = {"from_attributes": True}


class MetricOut(BaseModel):
    id: int
    device_id: int
    interface_id: Optional[int]
    metric_type: str
    latency_ms: Optional[float]
    min_latency_ms: Optional[float]
    max_latency_ms: Optional[float]
    packet_loss_pct: Optional[float]
    tcp_rtt_ms: Optional[float]
    dns_rtt_ms: Optional[float]
    cpu_pct: Optional[float]
    memory_pct: Optional[float]
    in_bps: Optional[float]
    out_bps: Optional[float]
    in_errors: Optional[int]
    out_errors: Optional[int]
    availability: float
    recorded_at: datetime

    model_config = {"from_attributes": True}


class AlertOut(BaseModel):
    id: int
    incident_id: Optional[int]
    device_id: int
    device_name: str
    ip_address: str
    category: str
    severity: str
    status: str
    title: str
    description: str
    metric_value: Optional[float]
    threshold_value: Optional[float]
    is_lab_simulation: bool
    detected_at: datetime
    acknowledged_at: Optional[datetime]
    acknowledged_by: Optional[str]
    resolved_at: Optional[datetime]

    model_config = {"from_attributes": True}


class AlertPatchRequest(BaseModel):
    action: Literal["acknowledge", "resolve"]


class DiscoveryRequest(BaseModel):
    cidr: str = Field(default="192.168.10.0/24", max_length=64)


class PingRequest(BaseModel):
    target_ip: str = Field(..., max_length=64)
    count: int = Field(default=4, ge=1, le=10)


class TracerouteRequest(BaseModel):
    target_ip: str = Field(..., max_length=64)
    max_hops: int = Field(default=15, ge=1, le=30)


class DnsCheckRequest(BaseModel):
    domain: str = Field(default="web.lab.internal", max_length=255)
    dns_server: Optional[str] = Field(default=None, max_length=64)


class TcpCheckRequest(BaseModel):
    target_ip: str = Field(..., max_length=64)
    port: int = Field(..., ge=1, le=65535)


class FullDiagnosticRequest(BaseModel):
    device_id: int


class DiagnosticResultOut(BaseModel):
    id: int
    device_id: Optional[int]
    incident_id: Optional[int]
    target_ip: str
    triggered_by: str
    problem_summary: str
    checks_json: list
    possible_explanation: str
    recommended_checks_json: list
    raw_output: Optional[str]
    status: str
    duration_ms: float
    executed_at: datetime

    model_config = {"from_attributes": True}


class ThresholdConfig(BaseModel):
    poll_interval_seconds: int = Field(default=5, ge=2, le=300)
    latency_warning_ms: float = Field(default=100.0, ge=1, le=5000)
    latency_critical_ms: float = Field(default=250.0, ge=5, le=10000)
    packet_loss_warning_pct: float = Field(default=2.0, ge=0.1, le=100)
    packet_loss_critical_pct: float = Field(default=10.0, ge=0.5, le=100)
    utilization_warning_pct: float = Field(default=80.0, ge=1, le=100)
    utilization_critical_pct: float = Field(default=95.0, ge=5, le=100)
    interface_errors_warning: int = Field(default=5, ge=1, le=10000)
    consecutive_failures_threshold: int = Field(default=2, ge=1, le=20)
    dns_server: str = Field(default="192.168.10.1", max_length=64)
    dns_test_domain: str = Field(default="web.lab.internal", max_length=255)
    packet_capture_enabled: bool = False
    packet_capture_interface: str = Field(default="eth0", max_length=32)


class SimulationRequest(BaseModel):
    scenario_type: Literal[
        "server_shutdown",
        "container_disconnect",
        "network_latency",
        "packet_loss",
        "port_failure",
        "dns_failure",
        "high_traffic",
    ]
    target_container: Literal[
        "lab-router",
        "lab-switch",
        "lab-web",
        "lab-db",
        "lab-client1",
        "lab-client2",
        "lab-agent",
    ]
    latency_ms: int = Field(default=180, ge=10, le=2000)
    loss_pct: int = Field(default=15, ge=1, le=100)
    port: int = Field(default=80, ge=1, le=65535)
    duration_seconds: int = Field(default=15, ge=5, le=120)
