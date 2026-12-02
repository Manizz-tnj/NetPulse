#!/bin/sh
set -e

# Enable IP forwarding if permitted
sysctl -w net.ipv4.ip_forward=1 >/dev/null 2>&1 || true

# Configure SNMP daemon
/usr/local/bin/gen_snmpd.sh
snmpd -Lsd -Lf /dev/null -p /var/run/snmpd.pid

# Configure SSH host keys without hardcoded passwords
ssh-keygen -A >/dev/null 2>&1 || true
mkdir -p /run/sshd
/usr/sbin/sshd

# Start iperf3 server for real bandwidth tests
iperf3 -s -D >/dev/null 2>&1 || true

# Start dnsmasq DNS server in foreground
echo "[lab-router] Started dnsmasq, snmpd, sshd, iperf3 on 192.168.10.1"
exec dnsmasq --no-daemon --conf-file=/etc/dnsmasq.conf
