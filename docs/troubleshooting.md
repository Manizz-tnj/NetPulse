# NetPulse Troubleshooting & Lab Simulation Guide

## Controlled Lab Failure Simulations

NetPulse supports controlled failure injection inside the isolated `netpulse_enterprise_lan` Docker network (`192.168.10.0/24`).

### Available Scenarios (Admin Only)

1. **Network Latency (`tc netem delay`)**: Adds real queuing delay to `eth0` on a lab container. NetPulse detects elevated ICMP RTT and triggers `high_latency` warning (>100ms) or critical (>250ms) alerts.
2. **Packet Loss (`tc netem loss`)**: Drops real packets on `eth0`. NetPulse detects ICMP loss and raises `packet_loss` alerts.
3. **Service Port Failure (`iptables INPUT DROP`)**: Blocks a specific TCP port (e.g., port `80` on `lab-web`). ICMP still passes while TCP fails; automated diagnostics identifies layer-3 UP + service port DOWN.
4. **DNS Failure (`iptables INPUT -p udp --dport 53 -j DROP`)**: Blocks DNS resolution on `lab-router` (`192.168.10.1`).
5. **Server Shutdown (`docker stop`)**: Stops the target lab container; NetPulse marks the node `offline` and raises `device_unreachable`.
6. **Container Disconnect**: Detaches the container from `netpulse_enterprise_lan` without stopping it.
7. **High Traffic (`iperf3`)**: Generates a bounded 35 Mbps burst from `lab-client1`, causing real interface counter increments and bandwidth spikes.

### Resetting the Lab

Click **Reset All Lab Nodes** in **Fault Detection**, call `POST /api/simulations/reset`, or run:

```powershell
sh network-lab/scenarios/simulate.sh reset
```

## Common Operational Issues

- **UI shows `WS DISCONNECTED`**: Check `docker ps` to confirm `netpulse-backend` is healthy (`http://localhost:8000/api/health`).
- **Packet capture shows permission error**: Ensure `netpulse-backend` has `NET_RAW` and `NET_ADMIN` capabilities in `docker-compose.yml`.
- **Device shows `Unsupported` for CPU/Memory**: Expected for devices without UCD-SNMP-MIB or Monitoring Agent (such as `lab-client2`). NetPulse displays `Unsupported` or `N/A` instead of fabricating values.
