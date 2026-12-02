"""Real SNMP v2c and v3 polling using pysnmp async engine (MIB-II + UCD-SNMP)."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from pysnmp.hlapi.v3arch.asyncio import (
    CommunityData,
    ContextData,
    ObjectIdentity,
    ObjectType,
    SnmpEngine,
    UdpTransportTarget,
    UsmUserData,
    get_cmd,
    usmAesCfb128Protocol,
    usmDESPrivProtocol,
    usmHMACMD5AuthProtocol,
    usmHMACSHAAuthProtocol,
    walk_cmd,
)

# Standard MIB-II System & UCD-SNMP OIDs
OID_SYS_DESCR = "1.3.6.1.2.1.1.1.0"
OID_SYS_UPTIME = "1.3.6.1.2.1.1.3.0"
OID_SYS_NAME = "1.3.6.1.2.1.1.5.0"

# UCD-SNMP CPU & Memory OIDs (supported by Net-SNMP on Linux)
OID_SS_CPU_IDLE = "1.3.6.1.4.1.2021.11.11.0"
OID_MEM_TOTAL_REAL = "1.3.6.1.4.1.2021.4.5.0"
OID_MEM_AVAIL_REAL = "1.3.6.1.4.1.2021.4.6.0"

# MIB-II IF-MIB ifTable base columns
OID_IF_DESCR = "1.3.6.1.2.1.2.2.1.2"
OID_IF_SPEED = "1.3.6.1.2.1.2.2.1.5"
OID_IF_PHYS_ADDR = "1.3.6.1.2.1.2.2.1.6"
OID_IF_ADMIN_STATUS = "1.3.6.1.2.1.2.2.1.7"
OID_IF_OPER_STATUS = "1.3.6.1.2.1.2.2.1.8"
OID_IF_IN_OCTETS = "1.3.6.1.2.1.2.2.1.10"
OID_IF_IN_DISCARDS = "1.3.6.1.2.1.2.2.1.13"
OID_IF_IN_ERRORS = "1.3.6.1.2.1.2.2.1.14"
OID_IF_OUT_OCTETS = "1.3.6.1.2.1.2.2.1.16"
OID_IF_OUT_DISCARDS = "1.3.6.1.2.1.2.2.1.19"
OID_IF_OUT_ERRORS = "1.3.6.1.2.1.2.2.1.20"

_OPER_STATUS_MAP = {
    1: "up",
    2: "down",
    3: "testing",
    4: "unknown",
    5: "dormant",
    6: "notPresent",
    7: "lowerLayerDown",
}


@dataclass
class SnmpInterfaceData:
    if_index: int
    name: str
    description: Optional[str] = None
    mac_address: Optional[str] = None
    speed_mbps: Optional[float] = None
    admin_status: str = "unknown"
    oper_status: str = "unknown"
    in_octets: int = 0
    out_octets: int = 0
    in_errors: int = 0
    out_errors: int = 0
    in_discards: int = 0
    out_discards: int = 0


@dataclass
class SnmpPollResult:
    reachable: bool
    sys_descr: Optional[str] = None
    sys_name: Optional[str] = None
    sys_uptime_ticks: Optional[int] = None
    cpu_usage: Optional[float] = None
    memory_usage: Optional[float] = None
    interfaces: List[SnmpInterfaceData] = field(default_factory=list)
    error: Optional[str] = None


def _build_auth_data(
    version: str,
    community: Optional[str] = None,
    v3_username: Optional[str] = None,
    v3_auth_protocol: Optional[str] = None,
    v3_auth_key: Optional[str] = None,
    v3_priv_protocol: Optional[str] = None,
    v3_priv_key: Optional[str] = None,
):
    if version == "v3" and v3_username:
        auth_proto = usmHMACMD5AuthProtocol if v3_auth_protocol == "MD5" else usmHMACSHAAuthProtocol
        priv_proto = usmDESPrivProtocol if v3_priv_protocol == "DES" else usmAesCfb128Protocol
        if v3_auth_key and v3_priv_key:
            return UsmUserData(
                v3_username,
                authKey=v3_auth_key,
                privKey=v3_priv_key,
                authProtocol=auth_proto,
                privProtocol=priv_proto,
            )
        if v3_auth_key:
            return UsmUserData(v3_username, authKey=v3_auth_key, authProtocol=auth_proto)
        return UsmUserData(v3_username)
    return CommunityData(community or "public", mpModel=1)


def _format_mac(val: Any) -> Optional[str]:
    try:
        raw = val.asOctets()
        if len(raw) == 6:
            return ":".join(f"{b:02x}" for b in raw)
    except Exception:
        pass
    return None


def _safe_int(val: Any) -> Optional[int]:
    try:
        txt = val.prettyPrint()
        if "No Such" in txt or "noSuch" in txt:
            return None
        return int(val)
    except Exception:
        return None


def _safe_str(val: Any) -> Optional[str]:
    try:
        txt = val.prettyPrint()
        if "No Such" in txt or "noSuch" in txt:
            return None
        return txt
    except Exception:
        return None


async def _walk_column(
    engine: SnmpEngine,
    auth_data: Any,
    transport: UdpTransportTarget,
    oid_prefix: str,
) -> Dict[int, Any]:
    results: Dict[int, Any] = {}
    try:
        async for error_indication, error_status, _, var_binds in walk_cmd(
            engine,
            auth_data,
            transport,
            ContextData(),
            ObjectType(ObjectIdentity(oid_prefix)),
            lexicographicMode=False,
        ):
            if error_indication or error_status:
                break
            for var_bind in var_binds:
                oid_str = str(var_bind[0])
                if not oid_str.startswith(oid_prefix + "."):
                    continue
                try:
                    idx = int(oid_str.split(".")[-1])
                    results[idx] = var_bind[1]
                except ValueError:
                    continue
    except Exception:
        pass
    return results


async def poll_snmp_device(
    ip_address: str,
    port: int = 161,
    version: str = "v2c",
    community: Optional[str] = None,
    v3_username: Optional[str] = None,
    v3_auth_protocol: Optional[str] = None,
    v3_auth_key: Optional[str] = None,
    v3_priv_protocol: Optional[str] = None,
    v3_priv_key: Optional[str] = None,
    timeout: float = 1.5,
) -> SnmpPollResult:
    """Query MIB-II system, CPU/memory (if supported), and interface counters gracefully."""
    engine = SnmpEngine()
    try:
        auth_data = _build_auth_data(
            version=version,
            community=community,
            v3_username=v3_username,
            v3_auth_protocol=v3_auth_protocol,
            v3_auth_key=v3_auth_key,
            v3_priv_protocol=v3_priv_protocol,
            v3_priv_key=v3_priv_key,
        )
        transport = await UdpTransportTarget.create((ip_address, port), timeout=timeout, retries=1)

        error_indication, error_status, _, var_binds = await get_cmd(
            engine,
            auth_data,
            transport,
            ContextData(),
            ObjectType(ObjectIdentity(OID_SYS_DESCR)),
            ObjectType(ObjectIdentity(OID_SYS_NAME)),
            ObjectType(ObjectIdentity(OID_SYS_UPTIME)),
            ObjectType(ObjectIdentity(OID_SS_CPU_IDLE)),
            ObjectType(ObjectIdentity(OID_MEM_TOTAL_REAL)),
            ObjectType(ObjectIdentity(OID_MEM_AVAIL_REAL)),
        )

        if error_indication:
            return SnmpPollResult(reachable=False, error=str(error_indication))
        if error_status:
            # Retry minimal MIB-II system group in case UCD-SNMP OIDs caused a strict agent error
            err_ind, err_stat, _, var_binds = await get_cmd(
                engine,
                auth_data,
                transport,
                ContextData(),
                ObjectType(ObjectIdentity(OID_SYS_DESCR)),
                ObjectType(ObjectIdentity(OID_SYS_NAME)),
                ObjectType(ObjectIdentity(OID_SYS_UPTIME)),
            )
            if err_ind or err_stat:
                return SnmpPollResult(
                    reachable=False,
                    error=str(err_ind or err_stat.prettyPrint()),
                )

        sys_descr = _safe_str(var_binds[0][1]) if len(var_binds) > 0 else None
        sys_name = _safe_str(var_binds[1][1]) if len(var_binds) > 1 else None
        sys_uptime = _safe_int(var_binds[2][1]) if len(var_binds) > 2 else None

        cpu_usage: Optional[float] = None
        memory_usage: Optional[float] = None
        if len(var_binds) >= 6:
            cpu_idle = _safe_int(var_binds[3][1])
            if cpu_idle is not None and 0 <= cpu_idle <= 100:
                cpu_usage = round(100.0 - float(cpu_idle), 2)
            mem_total = _safe_int(var_binds[4][1])
            mem_avail = _safe_int(var_binds[5][1])
            if mem_total and mem_avail is not None and mem_total > 0:
                memory_usage = round(((mem_total - mem_avail) / mem_total) * 100.0, 2)

        # Walk interface columns concurrently
        (
            descrs,
            speeds,
            macs,
            admins,
            opers,
            in_octs,
            out_octs,
            in_errs,
            out_errs,
            in_discs,
            out_discs,
        ) = await asyncio.gather(
            _walk_column(engine, auth_data, transport, OID_IF_DESCR),
            _walk_column(engine, auth_data, transport, OID_IF_SPEED),
            _walk_column(engine, auth_data, transport, OID_IF_PHYS_ADDR),
            _walk_column(engine, auth_data, transport, OID_IF_ADMIN_STATUS),
            _walk_column(engine, auth_data, transport, OID_IF_OPER_STATUS),
            _walk_column(engine, auth_data, transport, OID_IF_IN_OCTETS),
            _walk_column(engine, auth_data, transport, OID_IF_OUT_OCTETS),
            _walk_column(engine, auth_data, transport, OID_IF_IN_ERRORS),
            _walk_column(engine, auth_data, transport, OID_IF_OUT_ERRORS),
            _walk_column(engine, auth_data, transport, OID_IF_IN_DISCARDS),
            _walk_column(engine, auth_data, transport, OID_IF_OUT_DISCARDS),
        )

        interfaces: List[SnmpInterfaceData] = []
        for idx, name_val in sorted(descrs.items()):
            name = _safe_str(name_val) or f"if{idx}"
            if name == "lo":
                continue
            raw_speed = _safe_int(speeds.get(idx))
            speed_mbps = round(raw_speed / 1_000_000.0, 2) if raw_speed and raw_speed > 0 else 1000.0
            admin_code = _safe_int(admins.get(idx)) or 4
            oper_code = _safe_int(opers.get(idx)) or 4
            interfaces.append(
                SnmpInterfaceData(
                    if_index=idx,
                    name=name,
                    description=name,
                    mac_address=_format_mac(macs.get(idx)),
                    speed_mbps=speed_mbps,
                    admin_status=_OPER_STATUS_MAP.get(admin_code, "unknown"),
                    oper_status=_OPER_STATUS_MAP.get(oper_code, "unknown"),
                    in_octets=_safe_int(in_octs.get(idx)) or 0,
                    out_octets=_safe_int(out_octs.get(idx)) or 0,
                    in_errors=_safe_int(in_errs.get(idx)) or 0,
                    out_errors=_safe_int(out_errs.get(idx)) or 0,
                    in_discards=_safe_int(in_discs.get(idx)) or 0,
                    out_discards=_safe_int(out_discs.get(idx)) or 0,
                )
            )

        return SnmpPollResult(
            reachable=True,
            sys_descr=sys_descr,
            sys_name=sys_name,
            sys_uptime_ticks=sys_uptime,
            cpu_usage=cpu_usage,
            memory_usage=memory_usage,
            interfaces=interfaces,
        )
    except Exception as exc:
        return SnmpPollResult(reachable=False, error=str(exc))
    finally:
        try:
            engine.close_dispatcher()
        except Exception:
            pass
