#!/bin/sh
set -e

ROLE="${NODE_ROLE:-client}"

# Start SNMP daemon unless disabled (e.g., lab-client2 intentionally omits SNMP to test graceful fallback)
if [ "${ENABLE_SNMP:-true}" = "true" ]; then
    /usr/local/bin/gen_snmpd.sh
    snmpd -Lsd -Lf /dev/null -p /var/run/snmpd.pid
fi

case "$ROLE" in
    switch)
        # Create an internal Linux bridge interface br-lan0 to represent virtual L2 switching telemetry
        ip link add name br-lan0 type bridge 2>/dev/null || true
        ip link set dev br-lan0 up 2>/dev/null || true
        echo "[lab-switch] Switch bridge & SNMP node active on 192.168.10.2"
        ;;
    web)
        mkdir -p /run/nginx
        ssh-keygen -A >/dev/null 2>&1 || true
        /usr/sbin/sshd
        iperf3 -s -D >/dev/null 2>&1 || true
        echo "[lab-web] Nginx HTTP, sshd, snmpd, iperf3 active on 192.168.10.10"
        exec nginx -g "daemon off;"
        ;;
    client1)
        echo "[lab-client1] Active workstation generating periodic real HTTP/DNS traffic to lab-web & lab-router"
        # Periodic real traffic generator so interface counters and bandwidth reflect live traffic
        (
            while true; do
                curl -s -o /dev/null http://192.168.10.10/payload || true
                nslookup web.lab.internal 192.168.10.1 >/dev/null 2>&1 || true
                sleep 4
            done
        ) &
        ;;
    client2)
        echo "[lab-client2] Standard workstation (SNMP disabled by design) on 192.168.10.40"
        (
            while true; do
                curl -s -o /dev/null http://192.168.10.10/health || true
                sleep 7
            done
        ) &
        ;;
esac

# Keep container alive and respond to SIGTERM promptly
trap 'exit 0' TERM INT
while true; do
    sleep 2 &
    wait $!
done
