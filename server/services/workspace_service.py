"""Domain service for server workspace telemetry, services, and performance history."""

import json
import logging
from datetime import datetime, timedelta
from core.time_utils import is_agent_online, mysql_utc_unix_ts, utc_timestamp, utcnow
from core.utils import get_masked_master_names, mask_master_actor
from sqlalchemy import func, desc
from sqlalchemy.orm import Session

from models.server import Server, ServerExtras, SystemSnapshot, SysSnapshotHour, Service, Metric

logger = logging.getLogger("pantau")


def _extract_disk_mounts(disks_raw) -> dict[str, float]:
    if not disks_raw:
        return {}
    try:
        items = json.loads(disks_raw) if isinstance(disks_raw, str) else disks_raw
        if not isinstance(items, list):
            return {}
        out: dict[str, float] = {}
        for d in items:
            if isinstance(d, dict):
                mount = str(d.get("mount") or d.get("mounted_on") or "").strip()
                val = d.get("used_percent") if d.get("used_percent") is not None else (d.get("percent") if d.get("percent") is not None else d.get("pct"))
                if mount and val is not None:
                    out[mount] = round(float(val), 1)
        return out
    except Exception:
        return {}


def _extract_max_disk_pct(disks_raw) -> float | None:
    mounts = _extract_disk_mounts(disks_raw)
    return round(max(mounts.values()), 1) if mounts else None


def _extract_net_ifaces(net_raw) -> dict[str, list[float]]:
    if not net_raw:
        return {}
    try:
        items = json.loads(net_raw) if isinstance(net_raw, str) else net_raw
        if not isinstance(items, list):
            return {}
        out: dict[str, list[float]] = {}
        for iface in items:
            if isinstance(iface, dict):
                name = str(iface.get("iface") or iface.get("name") or "").strip()
                if not name or name == "lo" or name.startswith(("veth", "br-", "docker")):
                    continue
                rx = round(float(iface.get("rx_rate") if iface.get("rx_rate") is not None else (iface.get("rx_bps") or iface.get("rx_bytes_sec") or 0.0)), 1)
                tx = round(float(iface.get("tx_rate") if iface.get("tx_rate") is not None else (iface.get("tx_bps") or iface.get("tx_bytes_sec") or 0.0)), 1)
                out[name] = [rx, tx]
        return out
    except Exception:
        return {}


def _extract_net_bps(net_raw) -> tuple[float, float]:
    ifaces = _extract_net_ifaces(net_raw)
    if not ifaces:
        return 0.0, 0.0
    rx = sum(v[0] for v in ifaces.values())
    tx = sum(v[1] for v in ifaces.values())
    return round(rx, 1), round(tx, 1)


def get_server_services_payload(db: Session, sid: int, user=None) -> dict:
    """Return normalized systemd units and monitored services with 24h covering-index uptime."""
    masked_names = get_masked_master_names(db, user)
    server = db.query(Server).filter(Server.id == sid).first()
    extras = db.query(ServerExtras).filter(ServerExtras.server_id == sid).first()

    normalized_units = []
    raw_units_json = (extras.units if extras and extras.units else None) or (
        extras.systemd_units if extras and extras.systemd_units else None
    )
    if raw_units_json:
        try:
            data = json.loads(raw_units_json)
            if isinstance(data, list):
                for s in data:
                    if isinstance(s, dict):
                        name = s.get("name") or s.get("unit") or s.get("service_name") or "service"
                        is_up = (s.get("status") == "up") or (s.get("active") == "active") or (s.get("sub") == "running")
                        active = "active" if is_up else (s.get("active") or "inactive")
                        sub = s.get("sub") or ("running" if is_up else "stopped")
                        desc_val = s.get("description") or (f"Port {s.get('port')}" if s.get("port") else "-")
                        normalized_units.append({
                            "name": name,
                            "active": active,
                            "sub": sub,
                            "status": s.get("status") or sub,
                            "boot": s.get("boot") or "unknown",
                            "memory": s.get("memory"),
                            "description": desc_val,
                            "port": s.get("port"),
                        })
                    elif isinstance(s, str):
                        normalized_units.append({
                            "name": s,
                            "active": "active",
                            "sub": "running",
                            "status": "running",
                            "boot": "unknown",
                            "memory": None,
                            "description": "System service unit",
                            "port": None,
                        })
        except Exception:
            logger.warning("Corrupt systemd units JSON for server_id=%s", sid)

    monitored_rows = [
        s for s in db.query(Service).filter(Service.server_id == sid).order_by(Service.service_name.asc()).all()
        if not (s.service_name or "").startswith("(")
    ]
    monitored_list = []
    if monitored_rows:
        svc_ids = [s.id for s in monitored_rows]
        cutoff_24h = utcnow() - timedelta(hours=24)
        tot_rows = (
            db.query(Metric.service_id, func.count(Metric.id))
            .filter(Metric.service_id.in_(svc_ids), Metric.timestamp >= cutoff_24h)
            .group_by(Metric.service_id)
            .all()
        )
        up_rows = (
            db.query(Metric.service_id, func.count(Metric.id))
            .filter(Metric.service_id.in_(svc_ids), Metric.status == "up", Metric.timestamp >= cutoff_24h)
            .group_by(Metric.service_id)
            .all()
        )
        up_count_map = {u_sid: int(up_n or 0) for u_sid, up_n in up_rows}
        uptime_map = {}
        for u_sid, total_n in tot_rows:
            if total_n:
                uptime_map[u_sid] = round((up_count_map.get(u_sid, 0) / int(total_n)) * 100, 2)

        latest_map = {}
        for sv_id in svc_ids:
            m_row = (
                db.query(Metric)
                .filter(Metric.service_id == sv_id)
                .order_by(desc(Metric.timestamp), desc(Metric.id))
                .first()
            )
            if m_row:
                latest_map[sv_id] = m_row

        active_ports: set[int] = set()
        for s in monitored_rows:
            latest = latest_map.get(s.id)
            if not latest:
                continue
            is_fresh = not (
                server
                and server.last_seen
                and latest.timestamp
                and latest.timestamp < server.last_seen - timedelta(seconds=60)
            )
            if is_fresh and latest.status == "up" and s.port is not None:
                active_ports.add(s.port)

        for s in monitored_rows:
            latest = latest_map.get(s.id)
            sname = s.service_name or ""
            if sname.startswith("port-") or sname == "systemd":
                continue
            is_stale_up = bool(
                latest
                and latest.status == "up"
                and server
                and server.last_seen
                and latest.timestamp
                and latest.timestamp < server.last_seen - timedelta(seconds=60)
            )
            if s.port is not None and s.port in active_ports and (is_stale_up or (latest and latest.status == "down")):
                continue
            now_ts = utcnow()
            host_online = bool(server and is_agent_online(server.last_seen, now_ts))
            if not host_online:
                svc_status = "offline"
                svc_conns = 0
                svc_rt = None
                svc_msg = f"Host offline (last: {latest.status})" if latest else "Host offline"
            elif is_stale_up:
                svc_status = "down"
                svc_conns = 0
                svc_rt = None
                svc_msg = "Not listening / stale report"
            else:
                svc_status = latest.status if latest else "unknown"
                svc_conns = latest.active_connections if latest else 0
                svc_rt = latest.response_time_ms if latest else None
                svc_msg = latest.health_message if latest else None
            stale_cutoff = (server.last_seen - timedelta(minutes=15)) if (server and server.last_seen) else None
            is_stale_entry = bool(
                host_online and (
                    latest is None
                    or (latest.timestamp is not None and stale_cutoff is not None and latest.timestamp < stale_cutoff)
                )
            )
            monitored_list.append({
                "id": s.id,
                "service_name": s.service_name,
                "port": s.port,
                "process_name": s.process_name,
                "is_core": bool(s.is_core),
                "is_ignored": bool(s.is_ignored),
                "ignored_until": s.ignored_until.isoformat() if s.ignored_until else None,
                "ignored_by": mask_master_actor(s.ignored_by, masked_names),
                "ignored_reason": s.ignored_reason,
                "status": svc_status,
                "connections": svc_conns,
                "response_time_ms": svc_rt,
                "health_message": svc_msg,
                "uptime_24h": uptime_map.get(s.id),
                "last_metric_at": latest.timestamp.isoformat() if (latest and latest.timestamp) else None,
                "is_stale": is_stale_entry,
            })

    return {"ok": True, "services": normalized_units, "monitored_services": monitored_list}


def get_server_perf_history_payload(db: Session, sid: int, range_key: str) -> dict | None:
    """Return downsampled performance telemetry history (hourly rollups + raw snapshots)."""
    server = db.query(Server).filter(Server.id == sid, Server.is_active == 1).first()
    if not server:
        return None

    now = utcnow()
    if range_key == "today":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        span = max(now - start, timedelta(minutes=5))
    else:
        span = {
            "1h": timedelta(hours=1),
            "6h": timedelta(hours=6),
            "24h": timedelta(hours=24),
            "7d": timedelta(days=7),
            "30d": timedelta(days=30),
        }.get(range_key)
        if not span:
            raise ValueError("Unsupported range parameter")
        start = now - span

    points: list[dict] = []
    if span <= timedelta(hours=24):
        raw_from = start
    else:
        cutoff_raw = now - timedelta(hours=24)
        hour_rows = (
            db.query(SysSnapshotHour)
            .filter(
                SysSnapshotHour.server_id == sid,
                SysSnapshotHour.bucket >= start,
                SysSnapshotHour.bucket < cutoff_raw,
            )
            .order_by(SysSnapshotHour.bucket.asc())
            .all()
        )
        for h in hour_rows:
            mem_pct = round((h.mem_used_avg / h.mem_total) * 100.0, 1) if h.mem_total and h.mem_used_avg is not None else None
            points.append({
                "t": int(utc_timestamp(h.bucket)),
                "cpu": round(h.cpu_avg, 1) if h.cpu_avg is not None else None,
                "mem_pct": mem_pct,
                "disk": round(h.disk_max_pct, 1) if h.disk_max_pct is not None else None,
                "load1": round(h.load1_avg, 2) if h.load1_avg is not None else None,
                "net_rx": 0.0,
                "net_tx": 0.0,
            })
        raw_from = cutoff_raw

    step_secs = max(int(span.total_seconds() / 120), 30)
    raw_rows = (
        db.query(
            (func.floor(mysql_utc_unix_ts(SystemSnapshot.timestamp) / step_secs) * step_secs).label("tb"),
            func.avg(SystemSnapshot.cpu),
            func.avg(SystemSnapshot.load1),
            func.avg(SystemSnapshot.load5),
            func.avg(SystemSnapshot.load15),
            func.max(SystemSnapshot.mem_total),
            func.avg(SystemSnapshot.mem_used),
            func.max(SystemSnapshot.id),
        )
        .filter(
            SystemSnapshot.server_id == sid,
            SystemSnapshot.timestamp >= raw_from,
            SystemSnapshot.timestamp <= now,
        )
        .group_by("tb")
        .order_by("tb")
        .all()
    )

    rep_ids = [r[7] for r in raw_rows if r[7] is not None]
    rep_map = {
        snap_id: (disks_raw, net_raw)
        for snap_id, disks_raw, net_raw in (
            db.query(SystemSnapshot.id, SystemSnapshot.disks, SystemSnapshot.net)
            .filter(SystemSnapshot.id.in_(rep_ids))
            .all()
            if rep_ids
            else []
        )
    }

    seen_mounts: set[str] = set()
    seen_ifaces: set[str] = set()
    for tb_stamp, cpu_avg, load1_avg, load5_avg, load15_avg, mem_total, mem_used, rep_id in raw_rows:
        disks_raw, net_raw = rep_map.get(rep_id, (None, None))
        mem_pct = round((float(mem_used) / float(mem_total)) * 100.0, 1) if mem_total and mem_used is not None else None
        disks_map = _extract_disk_mounts(disks_raw)
        ifaces_map = _extract_net_ifaces(net_raw)
        seen_mounts.update(disks_map.keys())
        seen_ifaces.update(ifaces_map.keys())
        rx_bps, tx_bps = _extract_net_bps(net_raw)
        points.append({
            "t": int(tb_stamp),
            "cpu": round(float(cpu_avg), 1) if cpu_avg is not None else None,
            "mem_pct": mem_pct,
            "disk": round(max(disks_map.values()), 1) if disks_map else None,
            "disks": disks_map,
            "load1": round(float(load1_avg), 2) if load1_avg is not None else None,
            "load5": round(float(load5_avg), 2) if load5_avg is not None else None,
            "load15": round(float(load15_avg), 2) if load15_avg is not None else None,
            "net_rx": rx_bps,
            "net_tx": tx_bps,
            "net_ifaces": ifaces_map,
        })

    return {
        "ok": True,
        "range": range_key,
        "points": points,
        "disk_mounts": sorted(seen_mounts),
        "net_ifaces": sorted(seen_ifaces),
    }
