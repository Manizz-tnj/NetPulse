#!/bin/sh
set -e

SYS_NAME="${NODE_HOSTNAME:-$(hostname)}"
SYS_DESCR="${NODE_SYS_DESCR:-NetPulse Virtual Enterprise Linux Node}"
SYS_LOC="${NODE_LOCATION:-Lab-Rack-01}"

mkdir -p /etc/snmp /var/lib/net-snmp

cat > /etc/snmp/snmpd.conf <<EOF
agentAddress udp:161
sysName ${SYS_NAME}
sysDescr ${SYS_DESCR}
sysLocation ${SYS_LOC}
sysContact noc-admin@netpulse.local

view systemonly included .1.3.6.1.2.1.1
view systemonly included .1.3.6.1.2.1.2
view systemonly included .1.3.6.1.2.1.4
view systemonly included .1.3.6.1.2.1.25
view systemonly included .1.3.6.1.2.1.31
view all included .1

EOF

if [ -n "${SNMP_V2_COMMUNITY}" ]; then
    echo "rocommunity ${SNMP_V2_COMMUNITY} default -V all" >> /etc/snmp/snmpd.conf
fi

if [ -n "${SNMP_V3_USER}" ] && [ -n "${SNMP_V3_AUTH_PASS}" ] && [ -n "${SNMP_V3_PRIV_PASS}" ]; then
    cat > /var/lib/net-snmp/snmpd.conf <<EOF
createUser ${SNMP_V3_USER} SHA "${SNMP_V3_AUTH_PASS}" AES "${SNMP_V3_PRIV_PASS}"
EOF
    echo "rouser ${SNMP_V3_USER} priv -V all" >> /etc/snmp/snmpd.conf
fi

# Expose CPU load & memory via UCD-SNMP-MIB where supported
cat >> /etc/snmp/snmpd.conf <<EOF
load 12 10 5
includeAllDisks 10%
EOF
