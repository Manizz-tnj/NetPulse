export type DeviceStatus = 'online' | 'offline' | 'warning' | 'critical' | 'unknown';

export interface User {
  id: number;
  username: string;
  email: string;
  full_name: string;
  role: 'admin' | 'operator' | 'viewer';
  is_active: boolean;
  created_at: string;
}

export interface Device {
  id: number;
  name: string;
  hostname: string | null;
  ip_address: string;
  mac_address: string | null;
  device_type: string;
  os_info: string | null;
  vendor: string | null;
  location: string | null;
  discovery_source: 'manual' | 'auto';
  is_lab_device: boolean;
  container_name: string | null;
  is_monitored: boolean;
  snmp_enabled: boolean;
  snmp_version: 'none' | 'v2c' | 'v3';
  snmp_port: number;
  snmp_credential_id: number | null;
  ssh_enabled: boolean;
  ssh_port: number;
  monitored_ports: number[];
  agent_url: string | null;
  status: DeviceStatus;
  consecutive_failures: number;
  last_seen_at: string | null;
  last_failure_at: string | null;
  avg_latency_ms: number | null;
  packet_loss_pct: number | null;
  cpu_usage: number | null;
  memory_usage: number | null;
  auto_detected_metadata: Record<string, unknown> | null;
  manual_metadata: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

export interface NetworkInterface {
  id: number;
  device_id: number;
  device_name: string | null;
  device_ip: string | null;
  if_index: number;
  name: string;
  description: string | null;
  mac_address: string | null;
  ip_address: string | null;
  speed_mbps: number | null;
  admin_status: string;
  oper_status: string;
  in_octets: number;
  out_octets: number;
  in_bps: number;
  out_bps: number;
  utilization_pct: number | null;
  in_errors: number;
  out_errors: number;
  in_discards: number;
  out_discards: number;
  last_polled_at: string | null;
}

export interface MetricPoint {
  id: number;
  device_id: number;
  interface_id: number | null;
  metric_type: string;
  latency_ms: number | null;
  min_latency_ms: number | null;
  max_latency_ms: number | null;
  packet_loss_pct: number | null;
  tcp_rtt_ms: number | null;
  dns_rtt_ms: number | null;
  cpu_pct: number | null;
  memory_pct: number | null;
  in_bps: number | null;
  out_bps: number | null;
  in_errors: number | null;
  out_errors: number | null;
  availability: number;
  recorded_at: string;
}

export interface AlertItem {
  id: number;
  incident_id: number | null;
  device_id: number;
  device_name: string;
  ip_address: string;
  category: string;
  severity: 'warning' | 'critical';
  status: 'active' | 'acknowledged' | 'resolved';
  title: string;
  description: string;
  metric_value: number | null;
  threshold_value: number | null;
  is_lab_simulation: boolean;
  detected_at: string;
  acknowledged_at: string | null;
  acknowledged_by: string | null;
  resolved_at: string | null;
}

export interface NetworkEvent {
  id: number;
  device_id: number | null;
  event_type: string;
  severity: string;
  source: string;
  message: string;
  details_json: Record<string, unknown> | null;
  is_lab_simulation: boolean;
  created_at: string;
}

export interface TopologyData {
  nodes: Array<{
    id: number;
    name: string;
    hostname: string | null;
    ip_address: string;
    device_type: string;
    status: DeviceStatus;
    avg_latency_ms: number | null;
    packet_loss_pct: number | null;
    cpu_usage: number | null;
    memory_usage: number | null;
    is_lab_device: boolean;
  }>;
  links: Array<{
    id: number;
    source: number;
    target: number;
    source_interface: string;
    target_interface: string;
    link_type: string;
    bandwidth_mbps: number;
    status: 'up' | 'down' | 'degraded' | 'unknown';
    latency_ms: number | null;
  }>;
}

export interface DiagnosticCheck {
  name: string;
  status: 'passed' | 'failed' | 'warning';
  detail: string;
}

export interface DiagnosticResult {
  id: number;
  device_id: number | null;
  incident_id: number | null;
  target_ip: string;
  triggered_by: string;
  problem_summary: string;
  checks_json: DiagnosticCheck[];
  possible_explanation: string;
  recommended_checks_json: string[];
  raw_output: string | null;
  status: string;
  duration_ms: number;
  executed_at: string;
}

export interface OverviewSummary {
  total_devices: number;
  online_devices: number;
  warning_devices: number;
  critical_devices: number;
  offline_devices: number;
  unknown_devices: number;
  active_alerts: number;
  avg_latency_ms: number | null;
  avg_packet_loss_pct: number | null;
  engine: {
    running: boolean;
    last_update: string | null;
    cycle_count: number;
    last_error: string | null;
  };
}

export interface ThresholdConfig {
  poll_interval_seconds: number;
  latency_warning_ms: number;
  latency_critical_ms: number;
  packet_loss_warning_pct: number;
  packet_loss_critical_pct: number;
  utilization_warning_pct: number;
  utilization_critical_pct: number;
  interface_errors_warning: number;
  consecutive_failures_threshold: number;
  dns_server: string;
  dns_test_domain: string;
  packet_capture_enabled: boolean;
  packet_capture_interface: string;
}

export interface SnmpCredential {
  id: number;
  name: string;
  version: 'v2c' | 'v3';
  v3_username: string | null;
  v3_auth_protocol: string | null;
  v3_priv_protocol: string | null;
  has_community: boolean;
  has_v3_keys: boolean;
  created_at: string;
}

export interface TrafficSnapshot {
  enabled: boolean;
  interface: string;
  available_interfaces: string[];
  error: string | null;
  total_packets: number;
  tcp_stats: { syn_count: number; rst_count: number };
  protocol_distribution: Array<{ protocol: string; count: number }>;
  top_flows: Array<{
    src_ip: string;
    dst_ip: string;
    protocol: string;
    src_port: number;
    dst_port: number;
    packet_count: number;
  }>;
  dns_queries: Array<{
    timestamp: number;
    src_ip: string;
    dns_server: string;
    query: string;
  }>;
  recent_packets: Array<{
    timestamp: number;
    src_ip: string;
    dst_ip: string;
    protocol: string;
    src_port: number;
    dst_port: number;
    length: number;
  }>;
}
