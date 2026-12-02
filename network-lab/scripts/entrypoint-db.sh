#!/bin/sh
set -e

# Configure SNMP daemon on lab-db
/usr/local/bin/gen_snmpd.sh
snmpd -Lsd -Lf /dev/null -p /var/run/snmpd.pid

# Initialize PostgreSQL data dir for isolated lab database
PGDATA="/var/lib/postgresql/data"
mkdir -p "$PGDATA" /run/postgresql
chown -R postgres:postgres "$PGDATA" /run/postgresql

if [ ! -f "$PGDATA/PG_VERSION" ]; then
    su - postgres -c "initdb -D $PGDATA --auth-host=scram-sha-256 --auth-local=trust >/dev/null"
    echo "host all all 192.168.10.0/24 scram-sha-256" >> "$PGDATA/pg_hba.conf"
    echo "listen_addresses = '*'" >> "$PGDATA/postgresql.conf"
    echo "shared_buffers = 16MB" >> "$PGDATA/postgresql.conf"
    echo "max_connections = 20" >> "$PGDATA/postgresql.conf"

    su - postgres -c "pg_ctl -D $PGDATA -o '-k /run/postgresql' start >/dev/null"
    DB_USER="${LAB_DB_USER:-appuser}"
    DB_PASS="${LAB_DB_PASSWORD:-labdbpass}"
    DB_NAME="${LAB_DB_NAME:-enterprise_app}"
    su - postgres -c "psql -c \"CREATE USER ${DB_USER} WITH PASSWORD '${DB_PASS}';\""
    su - postgres -c "psql -c \"CREATE DATABASE ${DB_NAME} OWNER ${DB_USER};\""
    su - postgres -c "pg_ctl -D $PGDATA stop >/dev/null"
fi

echo "[lab-db] PostgreSQL & snmpd active on 192.168.10.20"
exec su - postgres -c "postgres -D $PGDATA"
