#!/bin/sh
# Manual CLI helper for controlled virtual network lab simulations
set -e

ACTION="${1:-help}"
TARGET="${2:-lab-web}"

case "$ACTION" in
  latency)
    DELAY="${3:-180ms}"
    echo "[LAB SIMULATION] Adding ${DELAY} latency on ${TARGET} eth0"
    docker exec "$TARGET" tc qdisc replace dev eth0 root netem delay "$DELAY" 20ms
    ;;
  loss)
    PCT="${3:-15%}"
    echo "[LAB SIMULATION] Adding ${PCT} packet loss on ${TARGET} eth0"
    docker exec "$TARGET" tc qdisc replace dev eth0 root netem loss "$PCT"
    ;;
  block-port)
    PORT="${3:-80}"
    echo "[LAB SIMULATION] Blocking TCP port ${PORT} on ${TARGET}"
    docker exec "$TARGET" iptables -A INPUT -p tcp --dport "$PORT" -j DROP
    ;;
  block-dns)
    echo "[LAB SIMULATION] Blocking DNS UDP/53 on lab-router"
    docker exec lab-router iptables -A INPUT -p udp --dport 53 -j DROP
    ;;
  traffic)
    echo "[LAB SIMULATION] Generating 10s iperf3 burst from lab-client1 to ${TARGET}"
    docker exec lab-client1 iperf3 -c "$TARGET" -t 10 -b 25M
    ;;
  stop-node)
    echo "[LAB SIMULATION] Stopping container ${TARGET}"
    docker stop "$TARGET"
    ;;
  start-node)
    echo "[LAB SIMULATION] Starting container ${TARGET}"
    docker start "$TARGET"
    ;;
  reset)
    echo "[LAB SIMULATION] Resetting tc netem and iptables across lab containers"
    for c in lab-router lab-switch lab-web lab-db lab-client1 lab-client2; do
      docker start "$c" >/dev/null 2>&1 || true
      docker exec "$c" tc qdisc del dev eth0 root >/dev/null 2>&1 || true
      docker exec "$c" iptables -F INPUT >/dev/null 2>&1 || true
    done
    docker start lab-agent >/dev/null 2>&1 || true
    ;;
  *)
    echo "Usage: $0 {latency|loss|block-port|block-dns|traffic|stop-node|start-node|reset} [container] [param]"
    ;;
esac
