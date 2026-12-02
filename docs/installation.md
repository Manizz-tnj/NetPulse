# NetPulse Installation & Execution Guide

## Prerequisites (Windows 11 + WSL2)

- Windows 11 with **Docker Desktop** (WSL2 backend enabled)
- At least **8 GB RAM** (NetPulse + all 7 virtual lab nodes require ~350–450 MB total container RAM)
- Optional for native backend unit tests: Python 3.12+

## 1. Configure Environment Variables

Copy `.env.example` to `.env` and replace all placeholder secrets:

```powershell
Copy-Item .env.example .env
```

Generate a valid Fernet key if customizing `NETPULSE_FERNET_KEY`:

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Update `ADMIN_PASSWORD`, `SNMP_V2_COMMUNITY`, `SNMP_V3_AUTH_PASS`, `SNMP_V3_PRIV_PASS`, `AGENT_SHARED_TOKEN`, and `POSTGRES_PASSWORD` in `.env`. Never commit `.env` to Git.

## 2. Start the Virtual Enterprise Network Lab

```powershell
docker compose --env-file .env -f network-lab/docker-compose.yml up -d --build
```

Verify all 7 lab containers are running:

```powershell
docker compose --env-file .env -f network-lab/docker-compose.yml ps
```

## 3. Start NetPulse Platform (Database, Backend, Frontend)

```powershell
docker compose --env-file .env up -d --build
```

Access the NOC dashboard:
- **Web UI**: `http://localhost:3000`
- **Backend API / Swagger Docs**: `http://localhost:8000/docs`
- **Health Check**: `http://localhost:8000/api/health`

Sign in using `ADMIN_USERNAME` and `ADMIN_PASSWORD` from `.env`.

## 4. Running Backend Automated Tests

Inside the running backend container:

```powershell
docker exec netpulse-backend pytest -v
```

## 5. Stopping & Cleaning Up

```powershell
docker compose --env-file .env down
docker compose --env-file .env -f network-lab/docker-compose.yml down
```
