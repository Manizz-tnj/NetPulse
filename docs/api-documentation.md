# NetPulse REST & WebSocket API Documentation

All endpoints (except `/api/health` and `/api/auth/login`) require a valid JWT Bearer token in `Authorization: Bearer <token>`.

## Authentication
- `POST /api/auth/login` — Authenticate with `{ "username", "password" }`, returns JWT access token and user profile.
- `GET /api/auth/me` — Get current authenticated user.
- `GET /api/auth/users` — List users (`admin` only).
- `POST /api/auth/users` — Create user with RBAC role (`admin` | `operator` | `viewer`, `admin` only).

## Devices & Discovery
- `GET /api/devices` — List monitored inventory with status, latency, loss, CPU/memory, and metadata.
- `POST /api/devices` — Add device manually (`admin`/`operator`), restricted to authorized networks.
- `GET /api/devices/{id}` — Retrieve detailed device metadata and status.
- `PATCH /api/devices/{id}` — Update device configuration (`admin`/`operator`).
- `DELETE /api/devices/{id}` — Remove device (`admin` only).
- `POST /api/devices/discover` — Scan an authorized IPv4 CIDR (up to `/24`) using ICMP, reverse DNS, TCP, and SNMP.

## Monitoring, Interfaces & Topology
- `GET /api/overview/summary` — Aggregate device counts, active alerts, average latency/loss, and engine status.
- `GET /api/metrics?device_id=&minutes=30&limit=300` — Historical time-series metrics.
- `GET /api/interfaces?device_id=` — Polled MIB-II / agent interface counters, speeds, bps, and errors.
- `GET /api/topology` — Nodes and computed link states (`up`, `degraded`, `down`, `unknown`).
- `GET /api/events?limit=50` — Recent device transitions, alerts, discoveries, and simulation events.

## Alerts
- `GET /api/alerts?severity=&status_filter=&device_id=&search=` — Filter and search alerts.
- `PATCH /api/alerts/{id}` — `{ "action": "acknowledge" | "resolve" }` (`admin`/`operator`).

## Automated Diagnostics
- `POST /api/diagnostics/ping` — Safe ICMP probe (`{ "target_ip", "count" }`).
- `POST /api/diagnostics/traceroute` — Safe hop-by-hop trace (`{ "target_ip", "max_hops" }`).
- `POST /api/diagnostics/dns` — DNS A-record timing (`{ "domain", "dns_server" }`).
- `POST /api/diagnostics/tcp` — TCP handshake test (`{ "target_ip", "port" }`).
- `GET /api/diagnostics/routes` — Monitoring host kernel route table (`ip -j route show`).
- `POST /api/diagnostics/run` — Execute full automated diagnostic report for `{ "device_id" }`.
- `GET /api/diagnostics/history` — Retrieve saved diagnostic reports.

## Traffic Analysis (Optional Scapy)
- `GET /api/traffic/stats` — Packet count, protocol distribution, top flows, TCP SYN/RST, DNS queries.
- `POST /api/traffic/capture` — Start/stop capture on interface (`{ "enabled", "interface" }`).
- `POST /api/traffic/reset` — Reset capture counters.

## Reports, Settings & Lab Simulations
- `GET /api/reports?hours=24` — Device availability/SLA metrics and lab simulation accuracy report.
- `GET /api/settings/thresholds` / `PUT /api/settings/thresholds` — View/update polling interval and fault thresholds.
- `GET /api/settings/snmp-credentials` / `POST /api/settings/snmp-credentials` — Encrypted SNMP v2c/v3 profiles (secrets never returned).
- `GET /api/settings/audit-logs` — Security audit log (`admin`/`operator`).
- `POST /api/simulations/inject` — Inject controlled fault on allowlisted `lab-*` container (`admin` only).
- `POST /api/simulations/reset` — Restore all lab containers and clear `tc`/`iptables` rules (`admin` only).

## WebSocket
- `WS /ws/live?token=<jwt>` — Streams `connected`, `metrics_update`, `alert_event`, and `simulation_update` JSON frames.
