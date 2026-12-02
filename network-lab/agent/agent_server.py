"""NetPulse Lightweight Monitoring Agent.

Runs inside the virtual enterprise lab (192.168.10.50:8081) and exposes real
Linux host metrics (CPU, memory, disk, /proc/net/dev interface counters, and
local gateway reachability) using psutil.
"""

from __future__ import annotations

import json
import os
import platform
import socket
import subprocess
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import psutil

AGENT_TOKEN = os.environ.get("AGENT_SHARED_TOKEN", "")
AGENT_PORT = int(os.environ.get("AGENT_PORT", "8081"))
START_TIME = time.time()


def read_proc_net_dev() -> dict[str, dict[str, int]]:
    """Read raw Linux /proc/net/dev rx/tx counters per interface."""
    stats: dict[str, dict[str, int]] = {}
    try:
        with open("/proc/net/dev", "r", encoding="utf-8") as fh:
            lines = fh.readlines()[2:]
        for line in lines:
            if ":" not in line:
                continue
            iface, rest = line.split(":", 1)
            iface = iface.strip()
            cols = rest.split()
            if len(cols) >= 16:
                stats[iface] = {
                    "rx_bytes": int(cols[0]),
                    "rx_packets": int(cols[1]),
                    "rx_errors": int(cols[2]),
                    "rx_dropped": int(cols[3]),
                    "tx_bytes": int(cols[8]),
                    "tx_packets": int(cols[9]),
                    "tx_errors": int(cols[10]),
                    "tx_dropped": int(cols[11]),
                }
    except OSError:
        pass
    return stats


def collect_telemetry() -> dict[str, Any]:
    cpu_pct = psutil.cpu_percent(interval=0.1)
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage("/")
    load_avg = os.getloadavg() if hasattr(os, "getloadavg") else (0.0, 0.0, 0.0)
    net_io = psutil.net_io_counters(pernic=True)
    proc_net = read_proc_net_dev()

    interfaces = []
    for name, counters in net_io.items():
        if name == "lo":
            continue
        p = proc_net.get(name, {})
        interfaces.append(
            {
                "name": name,
                "rx_bytes": p.get("rx_bytes", counters.bytes_recv),
                "tx_bytes": p.get("tx_bytes", counters.bytes_sent),
                "rx_packets": p.get("rx_packets", counters.packets_recv),
                "tx_packets": p.get("tx_packets", counters.packets_sent),
                "rx_errors": p.get("rx_errors", counters.errin),
                "tx_errors": p.get("tx_errors", counters.errout),
                "rx_dropped": p.get("rx_dropped", counters.dropin),
                "tx_dropped": p.get("tx_dropped", counters.dropout),
            }
        )

    return {
        "agent_id": os.environ.get("NODE_HOSTNAME", socket.gethostname()),
        "status": "online",
        "os": f"{platform.system()} {platform.release()}",
        "uptime_seconds": round(time.time() - START_TIME, 1),
        "cpu_percent": cpu_pct,
        "memory_percent": mem.percent,
        "memory_total_mb": round(mem.total / (1024 * 1024), 1),
        "memory_used_mb": round(mem.used / (1024 * 1024), 1),
        "disk_percent": disk.percent,
        "load_avg": [round(x, 2) for x in load_avg],
        "interfaces": interfaces,
        "timestamp_utc": time.time(),
    }


class AgentHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _authorized(self) -> bool:
        if not AGENT_TOKEN:
            return True
        return self.headers.get("X-Agent-Token", "") == AGENT_TOKEN

    def _send_json(self, code: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/health":
            self._send_json(200, {"status": "healthy", "agent": socket.gethostname()})
            return
        if not self._authorized():
            self._send_json(401, {"detail": "Invalid agent token"})
            return
        if self.path == "/metrics":
            self._send_json(200, collect_telemetry())
            return
        if self.path == "/routes":
            try:
                proc = subprocess.run(
                    ["ip", "-j", "route", "show"],
                    capture_output=True,
                    text=True,
                    timeout=3,
                    check=False,
                )
                routes = json.loads(proc.stdout) if proc.returncode == 0 and proc.stdout else []
            except Exception:
                routes = []
            self._send_json(200, {"routes": routes})
            return
        self._send_json(404, {"detail": "Not found"})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", AGENT_PORT), AgentHandler)
    print(f"[lab-agent] Listening on 0.0.0.0:{AGENT_PORT}", flush=True)
    server.serve_forever()
