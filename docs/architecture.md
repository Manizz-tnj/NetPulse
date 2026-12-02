# NetPulse System Architecture

**Tagline:** Real-Time Network Visibility. Intelligent Fault Detection. Automated Troubleshooting.

## 1. High-Level Architecture

NetPulse is a containerized Network Operations Center (NOC) monitoring and automated troubleshooting platform built for local execution on Windows 11 + Docker Desktop (WSL2) within an 8 GB RAM budget (~350–400 MB total runtime memory).

```
+-----------------------------------------------------------------------+
|                       Browser (React 19 + Recharts)                   |
|                    http://localhost:3000 (Nginx Proxy)                |
+-----------------------------+----------------------+------------------+
                              | REST (/api/*)        | WebSocket (/ws/live)
                              v                      v
+-----------------------------------------------------------------------+
|               netpulse-backend (192.168.10.100:8000)                  |
|  - FastAPI + Uvicorn + AsyncIO                                        |
|  - MonitoringEngine (ICMP, SNMP v2c/v3, TCP, DNS, Agent, Scapy)       |
|  - FaultDetectionEngine (rule-based consecutive failures)             |
|  - AutomatedTroubleshooter (ping, traceroute, DNS, TCP, route table)  |
|  - Controlled Lab Simulator (allowlisted Docker SDK actions)          |
+-------------+-----------------------------------------+---------------+
              | SQLAlchemy Async                        | ICMP / SNMP / TCP / DNS / HTTP
              v                                         v
+---------------------------+     +-------------------------------------+
| netpulse-db (PostgreSQL)  |     |   netpulse_enterprise_lan (/24)     |
| Persistent time-series,   |     |  - lab-router  (192.168.10.1)       |
| inventory, alerts, audits |     |  - lab-switch  (192.168.10.2)       |
+---------------------------+     |  - lab-web     (192.168.10.10)      |
                                  |  - lab-db      (192.168.10.20)      |
                                  |  - lab-client1 (192.168.10.30)      |
                                  |  - lab-client2 (192.168.10.40)      |
                                  |  - lab-agent   (192.168.10.50)      |
                                  +-------------------------------------+
```

## 2. Virtual Enterprise Lab Components

| Container | IP Address | Role & Protocols |
|---|---|---|
| `lab-router` | `192.168.10.1` | Alpine Linux router: `dnsmasq` DNS (`:53`), `snmpd` (v2c & v3 `:161`), `sshd` (`:22`), `iperf3 -s` (`:5201`), `tc`/`iptables` |
| `lab-switch` | `192.168.10.2` | Virtual L2 switch with Linux bridge `br-lan0` + `snmpd` (`:161`) |
| `lab-web` | `192.168.10.10` | Nginx web server (`:80`), `sshd` (`:22`), `snmpd` (`:161`), `iperf3 -s` |
| `lab-db` | `192.168.10.20` | PostgreSQL 16 database server (`:5432`) + `snmpd` (`:161`) |
| `lab-client1` | `192.168.10.30` | Active Linux workstation generating periodic HTTP/DNS traffic + `snmpd` |
| `lab-client2` | `192.168.10.40` | Workstation with SNMP intentionally disabled (verifies graceful fallback) |
| `lab-agent` | `192.168.10.50` | Python `psutil` + `/proc/net/dev` telemetry agent (`HTTP :8081`) |
| `netpulse-backend` | `192.168.10.100` | NetPulse FastAPI server and continuous async monitoring collector |

## 3. Monitoring & Fault Pipeline

1. **Collection**: Every `poll_interval_seconds` (default 5s), `MonitoringEngine` probes monitored devices concurrently for ICMP RTT/loss, TCP port handshakes, DNS resolution latency, SNMP v2c/v3 MIB-II system & `ifTable` counters, and Monitoring Agent host metrics.
2. **Bandwidth Calculation**: Interface inbound/outbound bps are calculated strictly from counter deltas `(delta_octets * 8) / elapsed_seconds` (handling 32-bit counter wraparound), never from ICMP probe bytes.
3. **Fault Detection**: `evaluate_device_faults()` tracks per-device, per-category consecutive breaches (`consecutive_failures_threshold`) before opening an `Incident` and `Alert`, preventing duplicate alerts for the same ongoing incident and auto-resolving when metrics return below threshold.
4. **Automated Diagnostics**: `run_full_device_diagnostics()` executes ICMP, gateway, DNS, TCP port, interface, traceroute, and kernel route checks using arg-list subprocesses (never `shell=True`) and produces cautious, evidence-backed explanations.
5. **Real-Time Delivery**: Updates are broadcast over authenticated WebSockets (`/ws/live?token=...`) to connected NOC UI clients. If the WebSocket disconnects, the UI displays an explicit disconnected warning state.
