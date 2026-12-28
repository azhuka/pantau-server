"""Network Device CRUD, discovery, interface configuration, and metric query service."""

from datetime import timedelta
from typing import Any, Optional
from fastapi import HTTPException
from sqlalchemy.orm import Session

from core.crypto import encrypt_secret
from core.database import SessionLocal
from core.time_utils import utcnow
from core.utils import get_masked_master_names, mask_master_actor
from models.misc import AuditLog
from models.network_device import NetworkDevice, NetworkInterface, NetworkMetric
from models.problem import ServerProblem
from models.user import User
from services.snmp_service import fetch_snmp_snapshot, poll_single_network_device


def _record_audit(db: Session, username: str, action: str, target: str) -> None:
    db.add(AuditLog(username=username, action=action, target=target[:255], result="success", created_at=utcnow()))


def _serialize_interface(iface: NetworkInterface) -> dict[str, Any]:
    cap_mbps = iface.isp_capacity_mbps or (float(iface.speed_mbps) if iface.speed_mbps else None)
    in_mbps = round((iface.in_bps or 0) / 1_000_000.0, 2)
    out_mbps = round((iface.out_bps or 0) / 1_000_000.0, 2)
    util_pct = None
    avail_mbps = None
    if cap_mbps and cap_mbps > 0:
        peak = max(in_mbps, out_mbps)
        util_pct = round(min(100.0, (peak / cap_mbps) * 100.0), 1)
        avail_mbps = round(max(0.0, cap_mbps - peak), 2)

    return {
        "id": iface.id,
        "device_id": iface.device_id,
        "if_index": iface.if_index,
        "if_name": iface.if_name,
        "if_descr": iface.if_descr,
        "if_alias": iface.if_alias,
        "if_type": iface.if_type,
        "oper_status": iface.oper_status,
        "admin_status": iface.admin_status,
        "speed_mbps": iface.speed_mbps,
        "isp_capacity_mbps": iface.isp_capacity_mbps,
        "is_wan": bool(iface.is_wan),
        "is_monitored": bool(iface.is_monitored),
        "in_bps": iface.in_bps or 0,
        "out_bps": iface.out_bps or 0,
        "in_mbps": in_mbps,
        "out_mbps": out_mbps,
        "utilization_pct": util_pct,
        "available_mbps": avail_mbps,
        "in_errors": iface.in_errors or 0,
        "out_errors": iface.out_errors or 0,
        "in_discards": iface.in_discards or 0,
        "out_discards": iface.out_discards or 0,
        "updated_at": iface.updated_at.isoformat() if iface.updated_at else None,
    }


def _serialize_device(
    dev: NetworkDevice,
    wan_ifaces: list[NetworkInterface] | None = None,
    active_incident_count: int = 0,
) -> dict[str, Any]:
    wan_list = [_serialize_interface(i) for i in (wan_ifaces or [])]
    return {
        "id": dev.id,
        "name": dev.name,
        "ip_address": dev.ip_address,
        "snmp_port": dev.snmp_port or 161,
        "snmp_version": dev.snmp_version or "v2c",
        "snmp_v3_user": dev.snmp_v3_user,
        "snmp_v3_auth_proto": dev.snmp_v3_auth_proto,
        "snmp_v3_priv_proto": dev.snmp_v3_priv_proto,
        "has_credentials": bool(dev.snmp_community_enc or dev.snmp_v3_auth_pass_enc),
        "gateway_ip": dev.gateway_ip,
        "group_name": dev.group_name,
        "environment": getattr(dev, "environment", None) or "production_core",
        "poll_interval_seconds": dev.poll_interval_seconds or 30,
        "is_active": bool(dev.is_active),
        "sys_name": dev.sys_name,
        "sys_descr": dev.sys_descr,
        "sys_object_id": dev.sys_object_id,
        "vendor": dev.vendor or "Generic SNMP",
        "uptime_secs": dev.uptime_secs,
        "cpu_pct": dev.cpu_pct,
        "mem_total_mb": dev.mem_total_mb,
        "mem_used_mb": dev.mem_used_mb,
        "mem_pct": dev.mem_pct,
        "status": dev.status or "unknown",
        "gateway_status": dev.gateway_status or "unknown",
        "gateway_latency_ms": dev.gateway_latency_ms,
        "last_polled_at": dev.last_polled_at.isoformat() if dev.last_polled_at else None,
        "last_error": dev.last_error,
        "notes": dev.notes,
        "wan_interfaces": wan_list,
        "active_incidents": active_incident_count,
        "created_at": dev.created_at.isoformat() if dev.created_at else None,
    }


def list_devices_payload(db: Session, search: Optional[str] = None, status_filter: Optional[str] = None) -> dict[str, Any]:
    query = db.query(NetworkDevice)
    if status_filter and status_filter != "all":
        query = query.filter(NetworkDevice.status == status_filter)
    devices = query.order_by(NetworkDevice.id.asc()).all()
    if search:
        q = search.strip().lower()
        devices = [
            d for d in devices
            if q in (d.name or "").lower()
            or q in (d.ip_address or "").lower()
            or q in (d.vendor or "").lower()
            or q in (d.sys_name or "").lower()
        ]

    dev_ids = [d.id for d in devices]
    wan_map: dict[int, list[NetworkInterface]] = {did: [] for did in dev_ids}
    inc_map: dict[int, int] = {did: 0 for did in dev_ids}

    if dev_ids:
        wans = (
            db.query(NetworkInterface)
            .filter(NetworkInterface.device_id.in_(dev_ids), NetworkInterface.is_wan == 1)
            .all()
        )
        for w in wans:
            wan_map.setdefault(w.device_id, []).append(w)

        probs = (
            db.query(ServerProblem.network_device_id)
            .filter(ServerProblem.network_device_id.in_(dev_ids), ServerProblem.resolved_at.is_(None))
            .all()
        )
        for (nd_id,) in probs:
            if nd_id is not None:
                inc_map[nd_id] = inc_map.get(nd_id, 0) + 1

    items = [_serialize_device(d, wan_map.get(d.id, []), inc_map.get(d.id, 0)) for d in devices]
    return {
        "devices": items,
        "summary": {
            "total": len(items),
            "up": sum(1 for d in items if d["status"] == "up"),
            "degraded": sum(1 for d in items if d["status"] == "degraded"),
            "down": sum(1 for d in items if d["status"] == "down"),
        },
    }


def get_device_detail_payload(db: Session, device_id: int, user: User | None = None) -> dict[str, Any]:
    dev = db.query(NetworkDevice).filter(NetworkDevice.id == device_id).first()
    if not dev:
        raise HTTPException(status_code=404, detail="Network device not found")

    ifaces = (
        db.query(NetworkInterface)
        .filter(NetworkInterface.device_id == device_id)
        .order_by(NetworkInterface.is_wan.desc(), NetworkInterface.oper_status.desc(), NetworkInterface.if_index.asc())
        .all()
    )
    incidents = (
        db.query(ServerProblem)
        .filter(ServerProblem.network_device_id == device_id)
        .order_by(ServerProblem.resolved_at.is_not(None), ServerProblem.started_at.desc())
        .limit(50)
        .all()
    )
    masked_names = get_masked_master_names(db, user)
    wan_ifaces = [i for i in ifaces if i.is_wan]
    active_count = sum(1 for p in incidents if p.resolved_at is None)
    return {
        "device": _serialize_device(dev, wan_ifaces, active_count),
        "interfaces": [_serialize_interface(i) for i in ifaces],
        "incidents": [
            {
                "id": p.id,
                "key": p.key,
                "severity": p.severity,
                "message": p.message,
                "tip": p.tip,
                "started_at": p.started_at.isoformat() if p.started_at else None,
                "resolved_at": p.resolved_at.isoformat() if p.resolved_at else None,
                "acknowledged_by": mask_master_actor(p.acknowledged_by, masked_names),
            }
            for p in incidents
        ],
    }


def _apply_device_fields(dev: NetworkDevice, body: dict[str, Any], is_create: bool) -> None:
    if "name" in body:
        name = str(body["name"] or "").strip()
        if not name:
            raise HTTPException(status_code=400, detail="Device name is required")
        dev.name = name[:120]
    if "ip_address" in body:
        ip = str(body["ip_address"] or "").strip()
        if not ip:
            raise HTTPException(status_code=400, detail="IP address is required")
        dev.ip_address = ip[:45]
    if "snmp_port" in body:
        dev.snmp_port = max(1, min(65535, int(body["snmp_port"] or 161)))
    if "snmp_version" in body:
        ver = str(body["snmp_version"] or "v2c").lower()
        if ver not in ("v2c", "v3"):
            raise HTTPException(status_code=400, detail="Unsupported SNMP version; expected v2c or v3")
        dev.snmp_version = ver

    if body.get("snmp_community"):
        dev.snmp_community_enc = encrypt_secret(str(body["snmp_community"]))
    elif is_create and dev.snmp_version == "v2c" and not dev.snmp_community_enc:
        dev.snmp_community_enc = encrypt_secret("public")

    if "snmp_v3_user" in body:
        dev.snmp_v3_user = str(body["snmp_v3_user"] or "").strip()[:100] or None
    if "snmp_v3_auth_proto" in body:
        dev.snmp_v3_auth_proto = str(body["snmp_v3_auth_proto"] or "SHA").upper()[:16]
    if body.get("snmp_v3_auth_pass"):
        dev.snmp_v3_auth_pass_enc = encrypt_secret(str(body["snmp_v3_auth_pass"]))
    if "snmp_v3_priv_proto" in body:
        dev.snmp_v3_priv_proto = str(body["snmp_v3_priv_proto"] or "AES").upper()[:16]
    if body.get("snmp_v3_priv_pass"):
        dev.snmp_v3_priv_pass_enc = encrypt_secret(str(body["snmp_v3_priv_pass"]))

    if "gateway_ip" in body:
        dev.gateway_ip = str(body["gateway_ip"] or "").strip()[:45] or None
    if "group_name" in body:
        dev.group_name = str(body["group_name"] or "").strip()[:64] or None
    if "environment" in body:
        from services.problem_helpers import normalize_environment
        dev.environment = normalize_environment(body["environment"])
    if "poll_interval_seconds" in body:
        dev.poll_interval_seconds = max(15, min(3600, int(body["poll_interval_seconds"] or 30)))
    if "notes" in body:
        dev.notes = str(body["notes"] or "").strip() or None


async def test_snmp_adhoc_entry(body: dict[str, Any]) -> dict[str, Any]:
    ip = str(body.get("ip_address") or "").strip()
    if not ip:
        raise HTTPException(status_code=400, detail="IP address is required")
    cfg = {
        "ip_address": ip,
        "snmp_port": int(body.get("snmp_port") or 161),
        "snmp_version": str(body.get("snmp_version") or "v2c").lower(),
        "snmp_community": body.get("snmp_community") or "public",
        "snmp_v3_user": body.get("snmp_v3_user"),
        "snmp_v3_auth_proto": body.get("snmp_v3_auth_proto"),
        "snmp_v3_auth_pass": body.get("snmp_v3_auth_pass"),
        "snmp_v3_priv_proto": body.get("snmp_v3_priv_proto"),
        "snmp_v3_priv_pass": body.get("snmp_v3_priv_pass"),
    }
    try:
        snap = await fetch_snmp_snapshot(cfg)
        return {
            "ok": True,
            "vendor": snap["vendor"],
            "sys_name": snap["sys_name"],
            "sys_descr": snap["sys_descr"],
            "cpu_pct": snap["cpu_pct"],
            "mem_pct": snap["mem_pct"],
            "interface_count": len(snap["interfaces"]),
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:250]}


async def create_device_entry(db: Session, user: User, body: dict[str, Any]) -> dict[str, Any]:
    dev = NetworkDevice()
    _apply_device_fields(dev, body, is_create=True)
    db.add(dev)
    db.flush()
    _record_audit(db, user.username, "create_network_device", f"{dev.name} ({dev.ip_address} {dev.snmp_version})")
    db.commit()
    await poll_single_network_device(SessionLocal, dev.id)
    db.refresh(dev)
    return {"status": "ok", "device": _serialize_device(dev)}


async def update_device_entry(db: Session, user: User, device_id: int, body: dict[str, Any]) -> dict[str, Any]:
    dev = db.query(NetworkDevice).filter(NetworkDevice.id == device_id).first()
    if not dev:
        raise HTTPException(status_code=404, detail="Network device not found")
    _apply_device_fields(dev, body, is_create=False)
    _record_audit(db, user.username, "update_network_device", f"{dev.name} ({dev.ip_address})")
    db.commit()
    return {"status": "ok", "device": _serialize_device(dev)}


def delete_device_entry(db: Session, user: User, device_id: int) -> dict[str, Any]:
    dev = db.query(NetworkDevice).filter(NetworkDevice.id == device_id).first()
    if not dev:
        raise HTTPException(status_code=404, detail="Network device not found")
    name = dev.name
    db.query(NetworkMetric).filter(NetworkMetric.device_id == device_id).delete()
    db.query(NetworkInterface).filter(NetworkInterface.device_id == device_id).delete()
    db.query(ServerProblem).filter(ServerProblem.network_device_id == device_id).delete()
    db.delete(dev)
    _record_audit(db, user.username, "delete_network_device", f"{name} (#{device_id})")
    db.commit()
    return {"status": "ok"}


def update_interface_config(db: Session, user: User, device_id: int, iface_id: int, body: dict[str, Any]) -> dict[str, Any]:
    iface = (
        db.query(NetworkInterface)
        .filter(NetworkInterface.id == iface_id, NetworkInterface.device_id == device_id)
        .first()
    )
    if not iface:
        raise HTTPException(status_code=404, detail="Network interface not found")
    if "is_wan" in body:
        iface.is_wan = 1 if body["is_wan"] else 0
    if "is_monitored" in body:
        iface.is_monitored = 1 if body["is_monitored"] else 0
    if "isp_capacity_mbps" in body:
        val = body["isp_capacity_mbps"]
        iface.isp_capacity_mbps = float(val) if val not in (None, "", 0) else None
    _record_audit(
        db,
        user.username,
        "configure_network_interface",
        f"device#{device_id}:{iface.if_name} is_wan={iface.is_wan} cap={iface.isp_capacity_mbps}",
    )
    db.commit()
    return {"status": "ok", "interface": _serialize_interface(iface)}


async def poll_device_now_entry(db: Session, device_id: int, user: User | None = None) -> dict[str, Any]:
    dev = db.query(NetworkDevice).filter(NetworkDevice.id == device_id).first()
    if not dev:
        raise HTTPException(status_code=404, detail="Network device not found")
    await poll_single_network_device(SessionLocal, device_id)
    return get_device_detail_payload(db, device_id, user)


def get_device_metrics_payload(db: Session, device_id: int, interface_id: Optional[int] = None, hours: int = 6) -> dict[str, Any]:
    if not db.query(NetworkDevice.id).filter(NetworkDevice.id == device_id).first():
        raise HTTPException(status_code=404, detail="Network device not found")
    since = utcnow() - timedelta(hours=max(1, min(168, hours)))
    query = db.query(NetworkMetric).filter(
        NetworkMetric.device_id == device_id,
        NetworkMetric.recorded_at >= since,
    )
    if interface_id is not None:
        query = query.filter(NetworkMetric.interface_id == interface_id)
    else:
        query = query.filter(NetworkMetric.interface_id.is_(None))
    rows = list(reversed(query.order_by(NetworkMetric.recorded_at.desc(), NetworkMetric.id.desc()).limit(500).all()))
    return {
        "metrics": [
            {
                "recorded_at": r.recorded_at.isoformat() if r.recorded_at else None,
                "cpu_pct": r.cpu_pct,
                "mem_pct": r.mem_pct,
                "in_mbps": round((r.in_bps or 0) / 1_000_000.0, 2) if r.in_bps is not None else None,
                "out_mbps": round((r.out_bps or 0) / 1_000_000.0, 2) if r.out_bps is not None else None,
                "gateway_latency_ms": r.gateway_latency_ms,
            }
            for r in rows
        ]
    }
