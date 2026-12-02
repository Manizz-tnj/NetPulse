# NetPulse — Real-Time Enterprise Network Monitoring & Automated Troubleshooting Platform

**Tagline:** *Real-Time Network Visibility. Intelligent Fault Detection. Automated Troubleshooting.*

**NetPulse** is a full-stack Network Operations Center (NOC) monitoring, fault detection, and automated diagnostic platform that runs completely locally on a developer laptop (tested on Windows 11 + Docker Desktop WSL2 using ~310 MB total RAM across all 10 containers).

Unlike static mockups, every metric in NetPulse comes from **real network protocol probes**—ICMP echo, SNMP v2c & v3 (`MIB-II` / `UCD-SNMP`), TCP port handshakes, DNS resolution timing, `/proc/net/dev` agent telemetry, and optional Scapy packet capture—operating against a live **7-node Virtual Enterprise Network Lab** inside Docker.

---

## Dashboard Screenshots

### 1. NOC Overview
Live summary KPIs, virtual topology preview, real-time ICMP latency and SNMP/agent bandwidth charts, WebSocket connection indicator (`WS LIVE` / `WS DISCONNECTED`), and event log.

![NetPulse NOC Overview](docs/images/noc-overview.jpg)

### 2. Interactive Network Topology
Logical enterprise network map (`Core-Router-01` -> `Core-Switch-01` -> Servers, Workstations, Monitoring Agent, and NetPulse collector) with live hop latencies and color-coded node/link health.

![NetPulse Network Topology](docs/images/network-topology.png)

### 3. Device Inventory & Discovery
Manages manually added and CIDR-discovered devices (`192.168.10.0/24`), displaying live ICMP RTT, packet loss, CPU/memory (showing `Unsupported` cleanly where SNMP/agent is absent), and last-seen/last-failure timestamps.

![NetPulse Device Inventory](docs/images/device-inventory.jpg)

### 4. Packet & Traffic Analysis (Scapy)
Optional live packet inspection on the monitored interface (`eth0`), reporting packet counts, protocol distribution, TCP SYN/RST counters, DNS queries, and top traffic flows.

![NetPulse Traffic Analysis](docs/images/traffic-analysis.png)

---

## Architecture & Virtual Enterprise Network Lab

NetPulse deploys both the monitoring platform and a realistic isolated enterprise subnet (`netpulse_enterprise_lan`, `192.168.10.0/24`):

```
                        +-------------------------------------+
                        |   Web Browser (localhost:3000)      |
                        |   React 19 + TypeScript + Recharts  |
                        +------------------+------------------+
                                           | HTTP (/api) + WS (/ws/live)
                                           v
+-------------------+   SQL    +--------------------------------------+
|   netpulse-db     |<-------->|   netpulse-backend (192.168.10.100)  |
| PostgreSQL 16     |          |   FastAPI + AsyncIO + Monitoring     |
+-------------------+          +------------------+-------------------+
                                                  |
          +---------------------------------------+---------------------------------------+
          |                         netpulse_enterprise_lan (/24)                         |
          v                                                                               v
+-------------------+     +-------------------+     +-------------------+     +-------------------+
|    lab-router     |---->|    lab-switch     |---->|      lab-web      |     |      lab-db       |
|   192.168.10.1    |     |   192.168.10.2    |     |   192.168.10.10   |     |   192.168.10.20   |
| dnsmasq/SNMPv3/SSH|     | br-lan0 / SNMPv2c |     | Nginx / SNMPv2c   |     | Postgres16/SNMPv2c|
+-------------------+     +---------+---------+     +-------------------+     +-------------------+
                                    |
          +-------------------------+-------------------------+
          v                         v                         v
+-------------------+     +-------------------+     +-------------------+
|    lab-client1    |     |    lab-client2    |     |     lab-agent     |
|   192.168.10.30   |     |   192.168.10.40   |     |   192.168.10.50   |
| Traffic Gen/SNMP  |     | No SNMP (ICMP)    |     | psutil + /proc    |
+-------------------+     +-------------------+     +-------------------+
```

### Virtual Lab Nodes

| Container | IP Address | Role & Active Services |
|---|---|---|
| `lab-router` | `192.168.10.1` | Alpine Linux router: `dnsmasq` DNS (`:53`), `snmpd` (v2c & v3 `:161`), `sshd` (`:22`), `iperf3 -s` (`:5201`), `tc`/`iptables` |
| `lab-switch` | `192.168.10.2` | Virtual L2 switch with Linux bridge `br-lan0` and `snmpd` (`:161`) |
| `lab-web` | `192.168.10.10` | Enterprise Nginx web server (`:80`), `sshd` (`:22`), `snmpd` (`:161`), `iperf3 -s` |
| `lab-db` | `192.168.10.20` | PostgreSQL 16 server (`:5432`) and `snmpd` (`:161`) |
| `lab-client1` | `192.168.10.30` | Active Linux workstation generating periodic HTTP & DNS traffic (`snmpd` enabled) |
| `lab-client2` | `192.168.10.40` | Workstation with SNMP disabled (verifies graceful handling of unsupported metrics) |
| `lab-agent` | `192.168.10.50` | Python `psutil` + `/proc/net/dev` telemetry agent (`HTTP :8081`) |
| `netpulse-backend` | `192.168.10.100` | NetPulse FastAPI API, async monitoring collector, fault engine, and WebSocket server |

---

## Core Functional Modules

1. **Network Device Discovery & Inventory**
   - Manual device registration (`Router`, `Switch`, `Linux Server`, `Windows Host`, `Workstation`, `Firewall`, `Other`) and authorized IPv4 subnet scanning (`/24` CIDR).
   - Separates automatically detected telemetry (`sysDescr`, open TCP ports, reverse DNS) from manually configured metadata.
2. **Real-Time Multi-Protocol Monitoring**
   - Configurable polling interval (default **5 seconds**) across ICMP (`icmplib`), SNMP v2c & v3 (`pysnmp`), TCP service ports, DNS resolution (`dnspython`), and agent metrics (`psutil`).
   - Computes real inbound/outbound bandwidth (`bps`) from SNMP `ifInOctets`/`ifOutOctets` and `/proc/net/dev` counter deltas over elapsed time (never from ICMP probe traffic).
3. **Rule-Based Fault Detection Engine**
   - Detects unreachable hosts, high latency, packet loss, interface down, TCP port failures, DNS resolution failures, high interface utilization, abnormal interface errors, and agent outages.
   - Uses configurable **consecutive failure thresholds** to prevent false positives, suppresses duplicate alerts for ongoing incidents, and auto-resolves incidents on recovery.
4. **Automated Troubleshooting & Diagnostics**
   - Runs non-destructive protocol checks (`ping`, `traceroute`, `DNS`, `TCP connect`, gateway reachability, interface operational state, kernel route table via `ip -j route show`) using safe arg-list subprocesses (zero shell injection).
   - Generates structured diagnostic reports with evidence-based explanations and recommended next steps.
5. **Packet & Traffic Analysis (Optional Scapy)**
   - Captures live packets on the selected container interface, displaying protocol distribution, TCP SYN/RST counts, observed DNS queries, and top flows.
6. **Controlled Lab Failure Simulations (`LAB SIMULATION`)**
   - Admin-only fault injection restricted strictly to allowlisted `lab-*` containers: `tc netem` latency/packet loss, `iptables` port/DNS drops, `iperf3` traffic bursts, and container stop/disconnect.
   - Records injection, detection, alert, and recovery timestamps for **Monitoring Accuracy Reports**.
7. **Security & RBAC**
   - JWT authentication with `admin`, `operator`, and `viewer` roles, Fernet-encrypted SNMP community/v3 secrets (never returned in API responses or logs), target IP allowlisting, and audit logging.

---

## Technology Stack

- **Frontend**: React 19, TypeScript, Vite, Tailwind CSS, Recharts, React Router, Lucide Icons, WebSockets
- **Backend**: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy (AsyncIO), `icmplib`, `pysnmp`, `dnspython`, `scapy`, `psutil`, `paramiko`, `PyJWT`, `bcrypt`, `cryptography`
- **Database**: PostgreSQL 16 (production/Docker) with SQLite (`aiosqlite`) support for lightweight tests
- **Network Lab & Deployment**: Docker Compose, Alpine Linux containers, `iproute2` (`tc netem`), `iptables`, `net-snmp`, `dnsmasq`, `iperf3`, `tcpdump`, Nginx

---

## Quick Start (Windows 11 + Docker Desktop WSL2)

### Prerequisites
- **Docker Desktop** running with WSL2 backend
- **8 GB RAM** or more (all 10 containers combined consume ~310 MB RAM)

### Step 1: Clone the Repository
```powershell
git clone https://github.com/Manizz-tnj/NetPulse.git
cd NetPulse
```

### Step 2: Configure Environment Variables
Copy the example environment file and replace all placeholder passwords/keys with your own values:

```powershell
Copy-Item .env.example .env
```

Generate a strong Fernet key for SNMP secret encryption (optional if you have Python installed, or set a valid 32-byte url-safe base64 key in `.env`):
```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Edit `.env` and set:
- `POSTGRES_PASSWORD`
- `NETPULSE_SECRET_KEY` & `NETPULSE_FERNET_KEY`
- `ADMIN_USERNAME` & `ADMIN_PASSWORD` (your initial NOC admin login)
- `SNMP_V2_COMMUNITY`, `SNMP_V3_USER`, `SNMP_V3_AUTH_PASS`, `SNMP_V3_PRIV_PASS`, `AGENT_SHARED_TOKEN`

> **Note:** `.env` is gitignored so your local credentials are never committed.

### Step 3: Start the Virtual Enterprise Network Lab
```powershell
docker compose --env-file .env -f network-lab/docker-compose.yml up -d --build
```

Verify all 7 lab containers are running:
```powershell
docker compose --env-file .env -f network-lab/docker-compose.yml ps
```

### Step 4: Start the NetPulse Platform (Database, Backend, Frontend)
```powershell
docker compose --env-file .env up -d --build
```

### Step 5: Open the NOC Dashboard
- **Web Dashboard**: `http://localhost:3000`
- **FastAPI Swagger Docs**: `http://localhost:8000/docs`
- **Health Endpoint**: `http://localhost:8000/api/health`

Sign in with the `ADMIN_USERNAME` and `ADMIN_PASSWORD` values you configured in `.env`.

---

## Testing & Simulating Network Failures

### Run Backend Automated Tests
```powershell
docker exec netpulse-backend pytest -v
```
Covers JWT/RBAC security, Fernet encryption, IP/hostname injection prevention, consecutive-failure fault detection, duplicate alert suppression, and API integration.

### Try a Live Controlled Failure Simulation
1. In the NetPulse UI, open **Fault Detection**.
2. Under **LAB SIMULATION**, select `Network Latency (tc netem)`, target `lab-web (192.168.10.10)`, delay `200 ms`, and click **Inject Lab Fault**.
3. Observe live latency jump on **Overview** / **Devices**, automatic `LAB SIMULATION` alert creation in **Alerts**, and root-cause analysis in **Troubleshooting -> Run Full Diagnosis**.
4. Click **Reset All Lab Nodes** to restore `lab-web`, verify automatic alert resolution, and view detection/recovery timing accuracy under **Reports**.

---

## Project Structure

```text
NetPulse/
├── backend/
│   ├── app/
│   │   ├── api/            # REST & WebSocket routers
│   │   ├── alerts/         # Rule-based fault detection engine
│   │   ├── core/           # Config, JWT/RBAC, Fernet vault, WS manager
│   │   ├── database/       # Async SQLAlchemy engine & seeding
│   │   ├── diagnostics/    # Automated troubleshooting engine
│   │   ├── models/         # ORM models
│   │   ├── monitoring/     # ICMP, SNMP v2c/v3, TCP/DNS, discovery, Scapy
│   │   ├── schemas/        # Pydantic v2 schemas
│   │   ├── services/       # Lab simulation runner & SLA reporter
│   │   └── main.py
│   ├── tests/              # Unit & API integration tests
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/     # Shared NOC UI components
│   │   ├── hooks/          # Auth & live WebSocket context
│   │   ├── layouts/        # Compact NOC sidebar & status header
│   │   ├── pages/          # All 11 NOC operational views + Login
│   │   ├── services/       # API client & formatters
│   │   ├── topology/       # Interactive SVG network topology map
│   │   └── types/
│   ├── Dockerfile
│   └── nginx.conf
├── network-lab/
│   ├── agent/              # psutil + /proc/net/dev HTTP telemetry agent
│   ├── configs/            # dnsmasq & Nginx lab configs
│   ├── images/             # Router, Node, DB, and Agent Dockerfiles
│   ├── scenarios/          # CLI simulation helper script
│   ├── scripts/            # Container entrypoints & dynamic snmpd generator
│   ├── topology/           # Reference lab topology JSON
│   └── docker-compose.yml
├── database/migrations/    # PostgreSQL baseline DDL reference
├── docs/                   # Architecture, install, troubleshooting, API docs, screenshots
├── docker-compose.yml      # Full-stack compose entrypoint
└── .env.example            # Environment variable template
```

## Additional Documentation

- [System Architecture](docs/architecture.md)
- [Installation & Execution Guide](docs/installation.md)
- [Troubleshooting & Lab Simulations](docs/troubleshooting.md)
- [REST & WebSocket API Reference](docs/api-documentation.md)
