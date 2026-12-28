"""Universal SNMP Network Device Poller (SNMPv2-MIB, IF-MIB, HOST-RESOURCES-MIB)."""

import asyncio
import logging
import time
from typing import Any, Optional

from pysnmp.hlapi.v3arch.asyncio import (
    CommunityData,
    ContextData,
    ObjectIdentity,
    ObjectType,
    SnmpEngine,
    UdpTransportTarget,
    UsmUserData,
    bulk_walk_cmd,
    get_cmd,
    usmAesCfb128Protocol,
    usmDESPrivProtocol,
    usmHMACMD5AuthProtocol,
    usmHMACSHAAuthProtocol,
    usmHMAC192SHA256AuthProtocol,
    usmNoAuthProtocol,
    usmNoPrivProtocol,
)
from sqlalchemy.orm import Session

from core.crypto import decrypt_secret
from core.time_utils import utcnow
from models.network_device import NetworkDevice, NetworkInterface, NetworkMetric
from models.problem import ServerProblem
from services.probe_service import execute_probe

logger = logging.getLogger("pantau.snmp")

# Singleton SnmpEngine to avoid socket/MIB reload overhead per poll
_SNMP_ENGINE = SnmpEngine()
_POLL_SEMAPHORE = asyncio.Semaphore(10)
_ND_FAILURE_THRESHOLD = 3
_GW_CACHE_TTL_SEC = 20.0
_ND_STREAKS: dict[int, dict[str, int]] = {}
_GW_CACHE: dict[str, tuple[float, str, Optional[float]]] = {}
_GW_LOCKS: dict[str, asyncio.Lock] = {}


def _streak_active(device_id: int, key: str, condition: bool, threshold: int = _ND_FAILURE_THRESHOLD) -> bool:
    """Require `threshold` consecutive True samples before activating an incident."""
    streaks = _ND_STREAKS.setdefault(device_id, {})
    if condition:
        streaks[key] = streaks.get(key, 0) + 1
        return streaks[key] >= threshold
    streaks[key] = 0
    return False


async def _check_gateway_icmp(gateway_ip: str) -> tuple[str, Optional[float]]:
    """Run deduplicated multi-packet ICMP check for a gateway IP within a short TTL."""
    now_mono = time.monotonic()
    cached = _GW_CACHE.get(gateway_ip)
    if cached and (now_mono - cached[0]) < _GW_CACHE_TTL_SEC:
        return cached[1], cached[2]

    lock = _GW_LOCKS.setdefault(gateway_ip, asyncio.Lock())
    async with lock:
        now_mono = time.monotonic()
        cached = _GW_CACHE.get(gateway_ip)
        if cached and (now_mono - cached[0]) < _GW_CACHE_TTL_SEC:
            return cached[1], cached[2]

        gw_res = await execute_probe({
            "probe_type": "icmp",
            "target": gateway_ip,
            "timeout_seconds": 3,
            "latency_threshold_ms": 500,
        })
        gw_status = "up" if gw_res.status in ("up", "degraded") else "down"
        _GW_CACHE[gateway_ip] = (time.monotonic(), gw_status, gw_res.latency_ms)
        return gw_status, gw_res.latency_ms

# Universal IETF Numeric OIDs
OID_SYS_DESCR = "1.3.6.1.2.1.1.1.0"
OID_SYS_OBJECT_ID = "1.3.6.1.2.1.1.2.0"
OID_SYS_UPTIME = "1.3.6.1.2.1.1.3.0"
OID_SYS_NAME = "1.3.6.1.2.1.1.5.0"

# IF-MIB (RFC 2863)
OID_IF_DESCR = "1.3.6.1.2.1.2.2.1.2"
OID_IF_TYPE = "1.3.6.1.2.1.2.2.1.3"
OID_IF_SPEED = "1.3.6.1.2.1.2.2.1.5"
OID_IF_ADMIN_STATUS = "1.3.6.1.2.1.2.2.1.7"
OID_IF_OPER_STATUS = "1.3.6.1.2.1.2.2.1.8"
OID_IF_IN_OCTETS = "1.3.6.1.2.1.2.2.1.10"
OID_IF_IN_DISCARDS = "1.3.6.1.2.1.2.2.1.13"
OID_IF_IN_ERRORS = "1.3.6.1.2.1.2.2.1.14"
OID_IF_OUT_OCTETS = "1.3.6.1.2.1.2.2.1.16"
OID_IF_OUT_DISCARDS = "1.3.6.1.2.1.2.2.1.19"
OID_IF_OUT_ERRORS = "1.3.6.1.2.1.2.2.1.20"
OID_IF_NAME = "1.3.6.1.2.1.31.1.1.1.1"
OID_IF_HC_IN_OCTETS = "1.3.6.1.2.1.31.1.1.1.6"
OID_IF_HC_OUT_OCTETS = "1.3.6.1.2.1.31.1.1.1.10"
OID_IF_HIGH_SPEED = "1.3.6.1.2.1.31.1.1.1.15"
OID_IF_ALIAS = "1.3.6.1.2.1.31.1.1.1.18"

# HOST-RESOURCES-MIB (RFC 2790)
OID_HR_STORAGE_TYPE = "1.3.6.1.2.1.25.2.3.1.2"
OID_HR_STORAGE_ALLOC = "1.3.6.1.2.1.25.2.3.1.4"
OID_HR_STORAGE_SIZE = "1.3.6.1.2.1.25.2.3.1.5"
OID_HR_STORAGE_USED = "1.3.6.1.2.1.25.2.3.1.6"
OID_HR_PROCESSOR_LOAD = "1.3.6.1.2.1.25.3.3.1.2"
OID_HR_STORAGE_RAM = "1.3.6.1.2.1.25.2.1.2"

_VENDOR_PREFIXES = (
    ("1.3.6.1.4.1.14988", "MikroTik"),
    ("1.3.6.1.4.1.9", "Cisco"),
    ("1.3.6.1.4.1.41112", "Ubiquiti"),
    ("1.3.6.1.4.1.4413", "Ubiquiti"),
    ("1.3.6.1.4.1.4881", "Ruijie"),
    ("1.3.6.1.4.1.2636", "Juniper"),
    ("1.3.6.1.4.1.12356", "Fortinet"),
    ("1.3.6.1.4.1.2011", "Huawei"),
    ("1.3.6.1.4.1.8072", "Linux / Net-SNMP"),
    ("1.3.6.1.4.1.12325", "pfSense / FreeBSD"),
)

_AUTH_PROTOS = {
    "MD5": usmHMACMD5AuthProtocol,
    "SHA": usmHMACSHAAuthProtocol,
    "SHA256": usmHMAC192SHA256AuthProtocol,
}
_PRIV_PROTOS = {
    "DES": usmDESPrivProtocol,
    "AES": usmAesCfb128Protocol,
}


def classify_vendor(sys_object_id: str | None, sys_descr: str | None) -> str:
    """Identify network device vendor automatically from sysObjectID or sysDescr."""
    oid = (sys_object_id or "").lstrip(".")
    for prefix, vendor in _VENDOR_PREFIXES:
        if oid == prefix or oid.startswith(prefix + "."):
            return vendor
    descr = (sys_descr or "").lower()
    for keyword, vendor in (
        ("mikrotik", "MikroTik"),
        ("routeros", "MikroTik"),
        ("cisco", "Cisco"),
        ("ubiquiti", "Ubiquiti"),
        ("unifi", "Ubiquiti"),
        ("edgeos", "Ubiquiti"),
        ("ruijie", "Ruijie"),
        ("juniper", "Juniper"),
        ("fortigate", "Fortinet"),
        ("huawei", "Huawei"),
        ("pfsense", "pfSense"),
        ("opnsense", "OPNsense"),
    ):
        if keyword in descr:
            return vendor
    return "Generic SNMP"


def _build_auth_data(cfg: dict[str, Any]):
    """Build PySNMP CommunityData (v2c) or UsmUserData (v3)."""
    version = str(cfg.get("snmp_version") or "v2c").lower()
    if version == "v3":
        user = str(cfg.get("snmp_v3_user") or "")
        auth_pass = cfg.get("snmp_v3_auth_pass") or None
        priv_pass = cfg.get("snmp_v3_priv_pass") or None
        auth_proto = _AUTH_PROTOS.get(str(cfg.get("snmp_v3_auth_proto") or "SHA").upper(), usmHMACSHAAuthProtocol) if auth_pass else usmNoAuthProtocol
        priv_proto = _PRIV_PROTOS.get(str(cfg.get("snmp_v3_priv_proto") or "AES").upper(), usmAesCfb128Protocol) if priv_pass else usmNoPrivProtocol
        return UsmUserData(
            userName=user,
            authKey=auth_pass,
            privKey=priv_pass,
            authProtocol=auth_proto,
            privProtocol=priv_proto,
        )
    community = str(cfg.get("snmp_community") or "public")
    return CommunityData(community, mpModel=1)


def _to_int(val: Any) -> Optional[int]:
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


def _to_str(val: Any) -> str:
    try:
        return str(val.prettyPrint()).strip()
    except Exception:
        return str(val).strip()


async def _snmp_get_scalars(auth_data, target: UdpTransportTarget, oids: list[str]) -> dict[str, str]:
    obj_types = [ObjectType(ObjectIdentity(oid)) for oid in oids]
    err_ind, err_stat, _, var_binds = await get_cmd(_SNMP_ENGINE, auth_data, target, ContextData(), *obj_types)
    if err_ind:
        raise RuntimeError(str(err_ind))
    if err_stat:
        raise RuntimeError(str(err_stat.prettyPrint()))
    out: dict[str, str] = {}
    for name, val in var_binds:
        out[str(name)] = _to_str(val)
    return out


async def _snmp_walk_column(auth_data, target: UdpTransportTarget, base_oid: str) -> dict[int, Any]:
    results: dict[int, Any] = {}
    async for err_ind, err_stat, _, var_binds in bulk_walk_cmd(
        _SNMP_ENGINE,
        auth_data,
        target,
        ContextData(),
        0,
        25,
        ObjectType(ObjectIdentity(base_oid)),
        lexicographicMode=False,
    ):
        if err_ind or err_stat:
            break
        for name, val in var_binds:
            oid_str = str(name)
            if not oid_str.startswith(base_oid + "."):
                continue
            try:
                idx = int(oid_str.rsplit(".", 1)[-1])
            except ValueError:
                continue
            results[idx] = val
    return results


async def fetch_snmp_snapshot(cfg: dict[str, Any]) -> dict[str, Any]:
    """Perform a full universal SNMP poll (system, CPU/RAM, interfaces) on a device."""
    ip = str(cfg["ip_address"]).strip()
    port = int(cfg.get("snmp_port") or 161)
    auth_data = _build_auth_data(cfg)
    target = await UdpTransportTarget.create((ip, port), timeout=3.0, retries=1)

    scalars = await _snmp_get_scalars(
        auth_data,
        target,
        [OID_SYS_DESCR, OID_SYS_OBJECT_ID, OID_SYS_UPTIME, OID_SYS_NAME],
    )
    sys_descr = scalars.get(OID_SYS_DESCR, "")
    sys_object_id = scalars.get(OID_SYS_OBJECT_ID, "")
    sys_name = scalars.get(OID_SYS_NAME, "")
    uptime_ticks = _to_int(scalars.get(OID_SYS_UPTIME))
    uptime_secs = (uptime_ticks // 100) if uptime_ticks is not None else None

    # Walk HOST-RESOURCES-MIB & IF-MIB concurrently
    (
        cpu_loads,
        st_types,
        st_alloc,
        st_size,
        st_used,
        if_descr,
        if_name,
        if_alias,
        if_type,
        if_admin,
        if_oper,
        if_speed,
        if_high_speed,
        if_hc_in,
        if_hc_out,
        if_in32,
        if_out32,
        if_in_err,
        if_out_err,
        if_in_disc,
        if_out_disc,
    ) = await asyncio.gather(
        _snmp_walk_column(auth_data, target, OID_HR_PROCESSOR_LOAD),
        _snmp_walk_column(auth_data, target, OID_HR_STORAGE_TYPE),
        _snmp_walk_column(auth_data, target, OID_HR_STORAGE_ALLOC),
        _snmp_walk_column(auth_data, target, OID_HR_STORAGE_SIZE),
        _snmp_walk_column(auth_data, target, OID_HR_STORAGE_USED),
        _snmp_walk_column(auth_data, target, OID_IF_DESCR),
        _snmp_walk_column(auth_data, target, OID_IF_NAME),
        _snmp_walk_column(auth_data, target, OID_IF_ALIAS),
        _snmp_walk_column(auth_data, target, OID_IF_TYPE),
        _snmp_walk_column(auth_data, target, OID_IF_ADMIN_STATUS),
        _snmp_walk_column(auth_data, target, OID_IF_OPER_STATUS),
        _snmp_walk_column(auth_data, target, OID_IF_SPEED),
        _snmp_walk_column(auth_data, target, OID_IF_HIGH_SPEED),
        _snmp_walk_column(auth_data, target, OID_IF_HC_IN_OCTETS),
        _snmp_walk_column(auth_data, target, OID_IF_HC_OUT_OCTETS),
        _snmp_walk_column(auth_data, target, OID_IF_IN_OCTETS),
        _snmp_walk_column(auth_data, target, OID_IF_OUT_OCTETS),
        _snmp_walk_column(auth_data, target, OID_IF_IN_ERRORS),
        _snmp_walk_column(auth_data, target, OID_IF_OUT_ERRORS),
        _snmp_walk_column(auth_data, target, OID_IF_IN_DISCARDS),
        _snmp_walk_column(auth_data, target, OID_IF_OUT_DISCARDS),
    )

    cpu_vals = [v for v in (_to_int(x) for x in cpu_loads.values()) if v is not None and 0 <= v <= 100]
    cpu_pct = round(sum(cpu_vals) / len(cpu_vals), 1) if cpu_vals else None

    mem_total_mb = None
    mem_used_mb = None
    mem_pct = None
    for idx, st_type in st_types.items():
        if _to_str(st_type).lstrip(".") == OID_HR_STORAGE_RAM:
            alloc = _to_int(st_alloc.get(idx)) or 1
            size = _to_int(st_size.get(idx)) or 0
            used = _to_int(st_used.get(idx)) or 0
            if size > 0:
                mem_total_mb = round((size * alloc) / (1024 * 1024), 1)
                mem_used_mb = round((used * alloc) / (1024 * 1024), 1)
                mem_pct = round((used / size) * 100.0, 1)
                break

    all_indices = sorted(set(if_descr.keys()) | set(if_name.keys()))
    interfaces: list[dict[str, Any]] = []
    status_map = {1: "up", 2: "down", 3: "testing"}

    for idx in all_indices:
        name = _to_str(if_name.get(idx) or if_descr.get(idx) or f"if{idx}")
        descr = _to_str(if_descr.get(idx) or name)
        alias = _to_str(if_alias.get(idx) or "")
        itype = _to_int(if_type.get(idx))
        # Skip loopback (24) by default
        if itype == 24 or name.lower() == "lo":
            continue
        hi_spd = _to_int(if_high_speed.get(idx))
        raw_spd = _to_int(if_speed.get(idx))
        speed_mbps = hi_spd if (hi_spd and hi_spd > 0) else ((raw_spd // 1_000_000) if raw_spd else 0)
        in_oct = _to_int(if_hc_in.get(idx))
        if in_oct is None:
            in_oct = _to_int(if_in32.get(idx))
        out_oct = _to_int(if_hc_out.get(idx))
        if out_oct is None:
            out_oct = _to_int(if_out32.get(idx))

        interfaces.append({
            "if_index": idx,
            "if_name": name[:120],
            "if_descr": descr[:255],
            "if_alias": alias[:255] if alias else None,
            "if_type": itype,
            "admin_status": status_map.get(_to_int(if_admin.get(idx)) or 0, "unknown"),
            "oper_status": status_map.get(_to_int(if_oper.get(idx)) or 0, "unknown"),
            "speed_mbps": speed_mbps,
            "in_octets": in_oct,
            "out_octets": out_oct,
            "in_errors": _to_int(if_in_err.get(idx)) or 0,
            "out_errors": _to_int(if_out_err.get(idx)) or 0,
            "in_discards": _to_int(if_in_disc.get(idx)) or 0,
            "out_discards": _to_int(if_out_disc.get(idx)) or 0,
        })

    return {
        "sys_name": sys_name[:255] if sys_name else None,
        "sys_descr": sys_descr[:500] if sys_descr else None,
        "sys_object_id": sys_object_id[:128] if sys_object_id else None,
        "vendor": classify_vendor(sys_object_id, sys_descr),
        "uptime_secs": uptime_secs,
        "cpu_pct": cpu_pct,
        "mem_total_mb": mem_total_mb,
        "mem_used_mb": mem_used_mb,
        "mem_pct": mem_pct,
        "interfaces": interfaces,
    }


def _sync_nd_problem(
    db: Session,
    device_id: int,
    key: str,
    is_active: bool,
    severity: str,
    message: str,
    tip: str,
) -> None:
    """Open, update, or auto-resolve a network device incident in server_problems."""
    now = utcnow()
    existing = (
        db.query(ServerProblem)
        .filter(
            ServerProblem.network_device_id == device_id,
            ServerProblem.key == key,
            ServerProblem.resolved_at.is_(None),
        )
        .first()
    )
    if is_active:
        if existing:
            existing.severity = severity
            existing.message = message[:255]
            existing.tip = tip[:500]
            existing.last_active_at = now
        else:
            db.add(
                ServerProblem(
                    network_device_id=device_id,
                    key=key,
                    severity=severity,
                    message=message[:255],
                    tip=tip[:500],
                    started_at=now,
                    last_active_at=now,
                )
            )
    elif existing:
        existing.resolved_at = now
        existing.resolved_note = "Condition recovered automatically"


def _resolve_all_nd_problems_except(db: Session, device_id: int, keep_key: str) -> None:
    now = utcnow()
    rows = (
        db.query(ServerProblem)
        .filter(
            ServerProblem.network_device_id == device_id,
            ServerProblem.resolved_at.is_(None),
            ServerProblem.key != keep_key,
        )
        .all()
    )
    for row in rows:
        row.resolved_at = now
        row.resolved_note = "Superseded by device offline state"


def _build_device_cfg(dev: NetworkDevice) -> dict[str, Any]:
    return {
        "id": dev.id,
        "name": dev.name,
        "ip_address": dev.ip_address,
        "snmp_port": dev.snmp_port or 161,
        "snmp_version": dev.snmp_version or "v2c",
        "snmp_community": decrypt_secret(dev.snmp_community_enc) or "public",
        "snmp_v3_user": dev.snmp_v3_user,
        "snmp_v3_auth_proto": dev.snmp_v3_auth_proto,
        "snmp_v3_auth_pass": decrypt_secret(dev.snmp_v3_auth_pass_enc),
        "snmp_v3_priv_proto": dev.snmp_v3_priv_proto,
        "snmp_v3_priv_pass": decrypt_secret(dev.snmp_v3_priv_pass_enc),
        "gateway_ip": dev.gateway_ip,
    }


async def poll_single_network_device(db_factory, device_id: int) -> None:
    """Poll one network device via SNMP + optional gateway ICMP and persist telemetry."""
    db: Session = db_factory()
    try:
        dev = db.query(NetworkDevice).filter(NetworkDevice.id == device_id, NetworkDevice.is_active == 1).first()
        if not dev:
            return
        cfg = _build_device_cfg(dev)
    finally:
        db.close()

    snapshot = None
    snmp_error = None
    try:
        snapshot = await fetch_snmp_snapshot(cfg)
    except Exception as exc:
        snmp_error = str(exc)[:250]

    gw_status = "unknown"
    gw_latency = None
    if cfg.get("gateway_ip"):
        gw_status, gw_latency = await _check_gateway_icmp(cfg["gateway_ip"])

    db = db_factory()
    try:
        dev = db.query(NetworkDevice).filter(NetworkDevice.id == device_id).first()
        if not dev:
            return
        now = utcnow()
        dev.last_polled_at = now
        dev.gateway_status = gw_status
        dev.gateway_latency_ms = gw_latency
        from services.problem_helpers import cap_severity_for_env, normalize_environment
        dev_env = normalize_environment(getattr(dev, "environment", None))

        if snmp_error or snapshot is None:
            dev.last_error = snmp_error or "SNMP poll failed"
            if _streak_active(dev.id, "nd_offline", True):
                dev.status = "down"
                _sync_nd_problem(
                    db,
                    dev.id,
                    "nd_offline",
                    True,
                    cap_severity_for_env("high", dev_env),
                    f"Network device {dev.name} ({dev.ip_address}) is unreachable via SNMP",
                    f"Check device power, SNMP service, or network reachability. Error: {dev.last_error}",
                )
                _resolve_all_nd_problems_except(db, dev.id, "nd_offline")
            db.commit()
            return

        _streak_active(dev.id, "nd_offline", False)

        prev_uptime = dev.uptime_secs
        rebooted = prev_uptime is not None and snapshot["uptime_secs"] is not None and snapshot["uptime_secs"] < prev_uptime

        dev.sys_name = snapshot["sys_name"]
        dev.sys_descr = snapshot["sys_descr"]
        dev.sys_object_id = snapshot["sys_object_id"]
        dev.vendor = snapshot["vendor"]
        dev.uptime_secs = snapshot["uptime_secs"]
        dev.cpu_pct = snapshot["cpu_pct"]
        dev.mem_total_mb = snapshot["mem_total_mb"]
        dev.mem_used_mb = snapshot["mem_used_mb"]
        dev.mem_pct = snapshot["mem_pct"]
        dev.last_error = None
        _sync_nd_problem(db, dev.id, "nd_offline", False, "high", "", "")

        existing_ifaces = {
            row.if_index: row
            for row in db.query(NetworkInterface).filter(NetworkInterface.device_id == dev.id).all()
        }

        wan_down = False
        wan_saturated_sev: Optional[str] = None
        wan_sat_msg = ""
        iface_error_msg = ""
        iface_error_sev = "warning"
        iface_error_tip = "Inspect Ethernet/SFP cable quality, duplex mismatch, or port hardware."

        for item in snapshot["interfaces"]:
            idx = item["if_index"]
            iface = existing_ifaces.get(idx)
            if not iface:
                iface = NetworkInterface(device_id=dev.id, if_index=idx)
                db.add(iface)
                db.flush()

            in_bps = 0
            out_bps = 0
            if (
                not rebooted
                and iface.last_counter_at is not None
                and iface.last_in_octets is not None
                and iface.last_out_octets is not None
                and item["in_octets"] is not None
                and item["out_octets"] is not None
            ):
                dt = (now - iface.last_counter_at).total_seconds()
                if dt > 0:
                    d_in = item["in_octets"] - iface.last_in_octets
                    if d_in < 0 and iface.last_in_octets < (1 << 32) and item["in_octets"] < (1 << 32):
                        d_in += 1 << 32
                    d_out = item["out_octets"] - iface.last_out_octets
                    if d_out < 0 and iface.last_out_octets < (1 << 32) and item["out_octets"] < (1 << 32):
                        d_out += 1 << 32
                    if d_in >= 0:
                        in_bps = int((d_in * 8) / dt)
                    if d_out >= 0:
                        out_bps = int((d_out * 8) / dt)

            if iface.is_monitored and not rebooted and iface.last_counter_at is not None:
                in_err_d = max(0, item["in_errors"] - (iface.in_errors or 0))
                out_err_d = max(0, item["out_errors"] - (iface.out_errors or 0))
                err_delta = in_err_d + out_err_d
                if err_delta > 5:
                    if_low = (item["if_name"] or "").lower()
                    is_virtual_iface = if_low.startswith(("wg", "tun", "tap", "ppp", "l2tp", "ovpn", "vlan", "br", "lo", "gre", "vxlan"))
                    if is_virtual_iface:
                        cand_msg = f"Tunnel {item['if_name']}: +{err_delta} dropped/error packets (RX +{in_err_d}, TX +{out_err_d})"
                        cand_sev = "warning" if err_delta >= 500 else "info"
                        cand_tip = "Check VPN/tunnel peer connectivity, handshake status, or MTU settings."
                    else:
                        cand_msg = f"Port {item['if_name']}: +{err_delta} packet errors (RX +{in_err_d}, TX +{out_err_d})"
                        cand_sev = "warning"
                        cand_tip = "Inspect Ethernet/SFP cable quality, duplex mismatch, or port hardware."
                    sev_rank = {"info": 1, "warning": 2, "average": 3, "high": 4}
                    if not iface_error_msg or sev_rank.get(cand_sev, 0) > sev_rank.get(iface_error_sev, 0):
                        iface_error_msg, iface_error_sev, iface_error_tip = cand_msg, cand_sev, cand_tip

            iface.if_name = item["if_name"]
            iface.if_descr = item["if_descr"]
            iface.if_alias = item["if_alias"]
            iface.if_type = item["if_type"]
            iface.admin_status = item["admin_status"]
            iface.oper_status = item["oper_status"]
            iface.speed_mbps = item["speed_mbps"]
            iface.in_bps = in_bps
            iface.out_bps = out_bps
            iface.in_errors = item["in_errors"]
            iface.out_errors = item["out_errors"]
            iface.in_discards = item["in_discards"]
            iface.out_discards = item["out_discards"]
            iface.last_in_octets = item["in_octets"]
            iface.last_out_octets = item["out_octets"]
            iface.last_counter_at = now
            iface.updated_at = now

            if iface.is_wan:
                if iface.oper_status == "down":
                    wan_down = True
                cap_mbps = iface.isp_capacity_mbps or (iface.speed_mbps if iface.speed_mbps else None)
                if cap_mbps and cap_mbps > 0:
                    peak_mbps = max(in_bps, out_bps) / 1_000_000.0
                    util_pct = (peak_mbps / cap_mbps) * 100.0
                    if util_pct >= 95.0:
                        wan_saturated_sev = "average"
                        wan_sat_msg = f"WAN {iface.if_name} bandwidth saturated ({peak_mbps:.1f}/{cap_mbps:.0f} Mbps, {util_pct:.0f}%)"
                    elif util_pct >= 85.0 and wan_saturated_sev != "average":
                        wan_saturated_sev = "warning"
                        wan_sat_msg = f"WAN {iface.if_name} bandwidth high ({peak_mbps:.1f}/{cap_mbps:.0f} Mbps, {util_pct:.0f}%)"

                db.add(
                    NetworkMetric(
                        device_id=dev.id,
                        interface_id=iface.id,
                        recorded_at=now,
                        in_bps=in_bps,
                        out_bps=out_bps,
                    )
                )

        # Device-level metric sample
        db.add(
            NetworkMetric(
                device_id=dev.id,
                interface_id=None,
                recorded_at=now,
                cpu_pct=dev.cpu_pct,
                mem_pct=dev.mem_pct,
                gateway_latency_ms=gw_latency,
            )
        )

        # Incident triaging (hysteresis prevents single-poll flapping)
        gw_down_confirmed = _streak_active(dev.id, "nd_gateway_down", (not wan_down and gw_status == "down"))
        wan_sat_confirmed = _streak_active(dev.id, "nd_wan_saturated", bool(wan_saturated_sev))
        cpu_high_sev = "average" if (dev.cpu_pct or 0) >= 95 else ("warning" if (dev.cpu_pct or 0) >= 85 else None)
        cpu_high_confirmed = _streak_active(dev.id, "nd_cpu_high", bool(cpu_high_sev))

        _sync_nd_problem(
            db,
            dev.id,
            "nd_wan_down",
            wan_down,
            cap_severity_for_env("high", dev_env),
            f"WAN interface link DOWN on {dev.name} ({dev.ip_address})",
            "Check physical ISP cable/SFP transceiver or modem connection on the WAN port.",
        )
        _sync_nd_problem(
            db,
            dev.id,
            "nd_gateway_down",
            gw_down_confirmed,
            cap_severity_for_env("average", dev_env),
            f"Gateway {dev.gateway_ip} unreachable from monitoring server (device: {dev.name})",
            "WAN link is UP, but the configured gateway IP failed 3 consecutive multi-packet ICMP checks from the monitoring server.",
        )
        _sync_nd_problem(
            db,
            dev.id,
            "nd_wan_saturated",
            wan_sat_confirmed,
            cap_severity_for_env(wan_saturated_sev or "warning", dev_env),
            wan_sat_msg or f"WAN bandwidth saturation on {dev.name}",
            "Inspect top bandwidth consumers or upgrade ISP capacity.",
        )
        _sync_nd_problem(
            db,
            dev.id,
            "nd_cpu_high",
            cpu_high_confirmed,
            cap_severity_for_env(cpu_high_sev or "warning", dev_env),
            f"High CPU load ({dev.cpu_pct}%) on {dev.name}",
            "Check routing, queues, or heavy firewall rules causing router CPU saturation.",
        )
        _sync_nd_problem(
            db,
            dev.id,
            "nd_iface_errors",
            bool(iface_error_msg),
            cap_severity_for_env(iface_error_sev, dev_env),
            iface_error_msg or f"Interface packet errors on {dev.name}",
            iface_error_tip,
        )

        if wan_down or gw_down_confirmed or wan_sat_confirmed or cpu_high_confirmed or iface_error_msg:
            dev.status = "degraded"
        else:
            dev.status = "up"

        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Failed persisting SNMP poll for device %s", device_id)
    finally:
        db.close()


async def run_due_network_devices(db_factory) -> None:
    """Trigger SNMP polling for active network devices whose poll interval has elapsed."""
    db: Session = db_factory()
    try:
        now = utcnow()
        devices = db.query(NetworkDevice).filter(NetworkDevice.is_active == 1).all()
        due_ids = [
            d.id
            for d in devices
            if d.last_polled_at is None or (now - d.last_polled_at).total_seconds() >= max(15, d.poll_interval_seconds or 30)
        ]
    finally:
        db.close()

    if not due_ids:
        return

    async def _bounded(did: int) -> None:
        async with _POLL_SEMAPHORE:
            await poll_single_network_device(db_factory, did)

    await asyncio.gather(*(_bounded(did) for did in due_ids), return_exceptions=True)
