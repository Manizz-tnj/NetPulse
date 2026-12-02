"""Optional Scapy packet capture and traffic analysis service."""

from __future__ import annotations

import asyncio
import threading
import time
from collections import Counter, deque
from typing import Any, Deque, Dict, Optional

import psutil


class TrafficAnalyzer:
    """Safe, bounded packet capture analyzer using Scapy when enabled and permitted."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._running = False
        self._interface: str = "eth0"
        self._error: Optional[str] = None
        self._total_packets = 0
        self._protocol_counts: Counter[str] = Counter()
        self._flows: Counter[tuple[str, str, str, int, int]] = Counter()
        self._dns_queries: Deque[Dict[str, Any]] = deque(maxlen=50)
        self._recent_packets: Deque[Dict[str, Any]] = deque(maxlen=100)
        self._tcp_syn_count = 0
        self._tcp_rst_count = 0
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._started_at: Optional[float] = None

    @staticmethod
    def list_interfaces() -> list[str]:
        return [name for name in psutil.net_if_addrs().keys() if name != "lo"]

    def _process_packet(self, pkt: Any) -> None:
        try:
            from scapy.layers.dns import DNS, DNSQR
            from scapy.layers.inet import ICMP, IP, TCP, UDP
        except Exception:
            return

        if not pkt.haslayer(IP):
            return

        ip_layer = pkt[IP]
        src_ip = ip_layer.src
        dst_ip = ip_layer.dst
        proto = "OTHER"
        sport = 0
        dport = 0

        if pkt.haslayer(TCP):
            proto = "TCP"
            tcp_layer = pkt[TCP]
            sport = int(tcp_layer.sport)
            dport = int(tcp_layer.dport)
            flags = str(tcp_layer.flags)
            if "S" in flags and "A" not in flags:
                self._tcp_syn_count += 1
            if "R" in flags:
                self._tcp_rst_count += 1
        elif pkt.haslayer(UDP):
            proto = "UDP"
            udp_layer = pkt[UDP]
            sport = int(udp_layer.sport)
            dport = int(udp_layer.dport)
            if pkt.haslayer(DNS) and pkt.haslayer(DNSQR):
                proto = "DNS"
                qname = pkt[DNSQR].qname.decode("utf-8", errors="replace").rstrip(".")
                with self._lock:
                    self._dns_queries.appendleft(
                        {
                            "timestamp": time.time(),
                            "src_ip": src_ip,
                            "dns_server": dst_ip,
                            "query": qname,
                        }
                    )
        elif pkt.haslayer(ICMP):
            proto = "ICMP"

        with self._lock:
            self._total_packets += 1
            self._protocol_counts[proto] += 1
            self._flows[(src_ip, dst_ip, proto, sport, dport)] += 1
            self._recent_packets.appendleft(
                {
                    "timestamp": time.time(),
                    "src_ip": src_ip,
                    "dst_ip": dst_ip,
                    "protocol": proto,
                    "src_port": sport,
                    "dst_port": dport,
                    "length": len(pkt),
                }
            )

    def _capture_loop(self, iface: str) -> None:
        try:
            from scapy.all import sniff

            sniff(
                iface=iface,
                prn=self._process_packet,
                store=False,
                stop_filter=lambda _: self._stop_event.is_set(),
                timeout=2,
            )
            while not self._stop_event.is_set():
                sniff(
                    iface=iface,
                    prn=self._process_packet,
                    store=False,
                    stop_filter=lambda _: self._stop_event.is_set(),
                    timeout=2,
                )
        except Exception as exc:
            with self._lock:
                self._error = f"Packet capture unavailable on {iface}: {exc}"
                self._running = False

    def start(self, interface: str = "eth0") -> Dict[str, Any]:
        available = self.list_interfaces()
        target_iface = interface if interface in available else (available[0] if available else interface)
        with self._lock:
            if self._running and self._interface == target_iface:
                return self.snapshot()
            self._stop_event.set()
            self._error = None
            self._interface = target_iface
            self._stop_event.clear()
            self._running = True
            self._started_at = time.time()
            self._thread = threading.Thread(
                target=self._capture_loop,
                args=(target_iface,),
                daemon=True,
                name="netpulse-scapy",
            )
            self._thread.start()
        return self.snapshot()

    def stop(self) -> Dict[str, Any]:
        self._stop_event.set()
        with self._lock:
            self._running = False
        return self.snapshot()

    def reset(self) -> Dict[str, Any]:
        with self._lock:
            self._total_packets = 0
            self._protocol_counts.clear()
            self._flows.clear()
            self._dns_queries.clear()
            self._recent_packets.clear()
            self._tcp_syn_count = 0
            self._tcp_rst_count = 0
        return self.snapshot()

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            top_flows = [
                {
                    "src_ip": k[0],
                    "dst_ip": k[1],
                    "protocol": k[2],
                    "src_port": k[3],
                    "dst_port": k[4],
                    "packet_count": v,
                }
                for k, v in self._flows.most_common(25)
            ]
            proto_dist = [
                {"protocol": proto, "count": count}
                for proto, count in self._protocol_counts.most_common()
            ]
            return {
                "enabled": self._running,
                "interface": self._interface,
                "available_interfaces": self.list_interfaces(),
                "error": self._error,
                "total_packets": self._total_packets,
                "tcp_stats": {
                    "syn_count": self._tcp_syn_count,
                    "rst_count": self._tcp_rst_count,
                },
                "protocol_distribution": proto_dist,
                "top_flows": top_flows,
                "dns_queries": list(self._dns_queries)[:20],
                "recent_packets": list(self._recent_packets)[:30],
            }


traffic_analyzer = TrafficAnalyzer()


async def capture_burst(interface: str = "eth0", count: int = 30, timeout: int = 3) -> Dict[str, Any]:
    """Run a short bounded packet capture when user triggers on-demand refresh."""
    loop = asyncio.get_running_loop()

    def _run():
        traffic_analyzer.start(interface=interface)
        time.sleep(min(timeout, 3))
        return traffic_analyzer.snapshot()

    return await loop.run_in_executor(None, _run)
