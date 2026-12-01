"""Domain service for generating executive SLA, asset health, and incident summary reports."""

import json
from datetime import datetime, timedelta
from typing import Optional
from sqlalchemy import func, case, text, and_, desc
from sqlalchemy.orm import Session

from models.server import Server, ServerExtras, SystemSnapshot, SysSnapshotHour, Service, Metric
from models.problem import ServerProblem
from models.probe import ProbeTarget
from models.fim import FIMPath, FIMEvent


def _parse_range(range_key: str) -> tuple[datetime, datetime]:
    now = datetime.utcnow()
    if range_key == "today":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        return start, now
    days_map = {"24h": 1, "7d": 7, "30d": 30, "90d": 90}
    days = days_map.get(range_key)
    if not days:
        raise ValueError("Unsupported range parameter")
    return now - timedelta(days=days), now


def _collect_snap_stats(db: Session, srv_ids: list[int], range_key: str, start: datetime, now: datetime) -> dict[int, dict]:
    if not srv_ids:
        return {}
    stats: dict[int, dict] = {}
    rows = (
        db.query(
            SysSnapshotHour.server_id,
            func.avg(SysSnapshotHour.cpu_avg),
            func.max(SysSnapshotHour.cpu_max),
            func.max(SysSnapshotHour.mem_total),
            func.avg(SysSnapshotHour.mem_used_avg),
            func.max(SysSnapshotHour.mem_used_avg),
            func.max(SysSnapshotHour.disk_max_pct),
        )
        .filter(
            SysSnapshotHour.server_id.in_(srv_ids),
            SysSnapshotHour.bucket >= start,
            SysSnapshotHour.bucket <= now,
        )
        .group_by(SysSnapshotHour.server_id)
        .all()
    )
    for sid, cpu_avg, cpu_max, mem_tot, mem_avg, mem_max, disk_pct in rows:
        stats[sid] = {
            "cpu_avg": round(float(cpu_avg), 1) if cpu_avg is not None else None,
            "cpu_max": round(float(cpu_max), 1) if cpu_max is not None else None,
            "ram_avg": round((float(mem_avg) / float(mem_tot)) * 100.0, 1) if mem_tot and mem_avg is not None else None,
            "ram_max": round((float(mem_max) / float(mem_tot)) * 100.0, 1) if mem_tot and mem_max is not None else None,
            "disk_pct": round(float(disk_pct), 1) if disk_pct is not None else None,
        }
    return stats


def _collect_incident_stats(db: Session, srv_ids: list[int], server_id: Optional[int], start: datetime) -> tuple[dict, dict[int, dict]]:
    is_active_expr = case((and_(ServerProblem.is_active == 1, ServerProblem.resolved_at.is_(None)), 1), else_=0)
    is_resolved_expr = case((ServerProblem.resolved_at.is_not(None), 1), else_=0)
    mttr_sec_expr = case(
        (ServerProblem.resolved_at.is_not(None), func.timestampdiff(text("SECOND"), ServerProblem.started_at, ServerProblem.resolved_at)),
        else_=None,
    )

    base_filter = [ServerProblem.started_at >= start]
    if srv_ids:
        base_filter.append(ServerProblem.server_id.in_(srv_ids))
    elif server_id is not None:
        base_filter.append(ServerProblem.server_id == server_id)

    sev_rows = (
        db.query(
            ServerProblem.severity,
            func.count(ServerProblem.id),
            func.sum(is_active_expr),
            func.sum(is_resolved_expr),
            func.avg(mttr_sec_expr),
        )
        .filter(*base_filter)
        .group_by(ServerProblem.severity)
        .all()
    )

    sev_totals = {"danger": 0, "critical": 0, "warning": 0, "info": 0}
    total_inc = 0
    active_count = 0
    resolved_count = 0
    weighted_mttr = 0.0
    for sev_raw, cnt, act, res_n, avg_sec in sev_rows:
        c = int(cnt or 0)
        r = int(res_n or 0)
        total_inc += c
        active_count += int(act or 0)
        resolved_count += r
        if avg_sec is not None and r > 0:
            weighted_mttr += max(0.0, float(avg_sec)) * r
        sev = (sev_raw or "info").lower()
        if sev == "average":
            sev = "critical"
        if sev not in sev_totals:
            sev = "info"
        sev_totals[sev] += c

    avg_mttr = round((weighted_mttr / resolved_count) / 60.0, 1) if resolved_count > 0 else None

    is_severe_expr = case((ServerProblem.severity.in_(["danger", "critical", "average"]), 1), else_=0)
    srv_rows = (
        db.query(
            ServerProblem.server_id,
            func.count(ServerProblem.id),
            func.sum(is_active_expr),
            func.sum(is_severe_expr),
        )
        .filter(*base_filter, ServerProblem.server_id.is_not(None))
        .group_by(ServerProblem.server_id)
        .all()
    )
    inc_by_srv = {
        sid: {"total": int(cnt or 0), "active": int(act or 0), "severe": int(sev_n or 0)}
        for sid, cnt, act, sev_n in srv_rows
    }

    return {
        "total_incidents": total_inc,
        "active_incidents": active_count,
        "resolved_incidents": resolved_count,
        "mttr_minutes": avg_mttr,
        "severity": sev_totals,
    }, inc_by_srv


def build_sla_report_payload(
    db: Session,
    range_key: str = "30d",
    server_id: Optional[int] = None,
    group_name: Optional[str] = None,
    generated_by: str = "Operator",
) -> dict:
    """Aggregate fleet/asset health, resource averages, incident counts, MTTR, and endpoint status."""
    start, now = _parse_range(range_key)

    srv_q = db.query(Server).filter(Server.is_active == 1)
    if server_id is not None:
        srv_q = srv_q.filter(Server.id == server_id)
    if group_name:
        if group_name == "__none__":
            srv_q = srv_q.filter((Server.group_name == None) | (Server.group_name == ""))  # noqa: E711
        else:
            srv_q = srv_q.filter(Server.group_name == group_name)
    servers = srv_q.order_by(Server.id.asc()).all()
    srv_ids = [s.id for s in servers]

    extras_map = {
        ex.server_id: ex
        for ex in (db.query(ServerExtras).filter(ServerExtras.server_id.in_(srv_ids)).all() if srv_ids else [])
    }
    snap_stats = _collect_snap_stats(db, srv_ids, range_key, start, now)
    inc_summary, inc_by_srv = _collect_incident_stats(db, srv_ids, server_id, start)

    online_cutoff = now - timedelta(seconds=90)
    asset_rows = []
    online_count = 0
    for s in servers:
        ex = extras_map.get(s.id)
        st = snap_stats.get(s.id, {})
        ib = inc_by_srv.get(s.id, {"total": 0, "active": 0, "severe": 0})
        is_online = bool(s.last_seen and s.last_seen >= online_cutoff)
        if is_online:
            online_count += 1
        asset_rows.append({
            "id": s.id,
            "hostname": s.hostname,
            "ip_address": s.ip_address,
            "group_name": s.group_name or "Ungrouped",
            "os_label": (ex.os_label if ex else None) or "Linux",
            "agent_version": (ex.agent_version if ex else None) or "-",
            "apt_upgradable": int(ex.apt_upgradable or 0) if ex else 0,
            "is_online": is_online,
            "cpu_avg": st.get("cpu_avg"),
            "cpu_max": st.get("cpu_max"),
            "ram_avg": st.get("ram_avg"),
            "ram_max": st.get("ram_max"),
            "disk_pct": st.get("disk_pct"),
            "incidents_total": ib["total"],
            "incidents_active": ib["active"],
            "incidents_severe": ib["severe"],
        })

    probes = db.query(ProbeTarget).filter(ProbeTarget.is_active == 1).order_by(ProbeTarget.name.asc()).all()
    probe_rows = [
        {
            "id": pr.id,
            "name": pr.name,
            "type": (pr.probe_type or "http").upper(),
            "target": pr.target,
            "status": (pr.status or "unknown").upper(),
            "latency_ms": round(float(pr.last_latency_ms), 1) if pr.last_latency_ms is not None else None,
        }
        for pr in probes
    ]

    avail_pct = round((online_count / len(servers)) * 100.0, 1) if servers else 100.0
    return {
        "ok": True,
        "range": range_key,
        "period_start": start.isoformat() + "Z",
        "period_end": now.isoformat() + "Z",
        "generated_at": now.isoformat() + "Z",
        "generated_by": generated_by,
        "summary": {
            "total_assets": len(servers),
            "online_assets": online_count,
            "offline_assets": len(servers) - online_count,
            "availability_pct": avail_pct,
            **inc_summary,
        },
        "assets": asset_rows,
        "endpoints": probe_rows,
    }


def _safe_json(raw, default):
    if not raw:
        return default
    if isinstance(raw, (dict, list)):
        return raw
    try:
        return json.loads(raw)
    except Exception:
        return default


def build_server_full_report_payload(
    db: Session,
    sid: int,
    range_key: str = "30d",
    generated_by: str = "Operator",
) -> dict | None:
    """Build comprehensive per-server report: identity, hardware, SLA, storage, network, services, security, incidents."""
    start, now = _parse_range(range_key)
    srv = db.query(Server).filter(Server.id == sid, Server.is_active == 1).first()
    if not srv:
        return None

    ex = db.query(ServerExtras).filter(ServerExtras.server_id == sid).first()
    hw = _safe_json(ex.hardware_specs if ex else None, {})
    ports = _safe_json(ex.listening_ports if ex else None, [])
    ssl_list = _safe_json(ex.ssl_certs if ex else None, [])

    max_snap_id = db.query(func.max(SystemSnapshot.id)).filter(SystemSnapshot.server_id == sid).scalar()
    latest_snap = db.query(SystemSnapshot).filter(SystemSnapshot.id == max_snap_id).first() if max_snap_id else None
    disks_raw = _safe_json(latest_snap.disks if latest_snap else None, [])
    net_raw = _safe_json(latest_snap.net if latest_snap else None, [])

    snap_stats = _collect_snap_stats(db, [sid], range_key, start, now).get(sid, {})
    load_row = (
        db.query(func.avg(SysSnapshotHour.load1_avg), func.max(SysSnapshotHour.load1_avg))
        .filter(SysSnapshotHour.server_id == sid, SysSnapshotHour.bucket >= start, SysSnapshotHour.bucket <= now)
        .first()
    )

    inc_summary, _ = _collect_incident_stats(db, [sid], sid, start)
    recent_probs = (
        db.query(ServerProblem)
        .filter(ServerProblem.server_id == sid, ServerProblem.started_at >= start)
        .order_by(desc(ServerProblem.started_at))
        .limit(50)
        .all()
    )

    svc_rows = [
        s for s in db.query(Service).filter(Service.server_id == sid).order_by(Service.service_name.asc()).all()
        if not (s.service_name or "").startswith("(")
    ]
    services_out = []
    if svc_rows:
        svc_ids = [s.id for s in svc_rows]
        svc_uptime_from = max(start, now - timedelta(hours=24))
        tot_map = dict(
            db.query(Metric.service_id, func.count(Metric.id))
            .filter(Metric.service_id.in_(svc_ids), Metric.timestamp >= svc_uptime_from)
            .group_by(Metric.service_id)
            .all()
        )
        up_map = dict(
            db.query(Metric.service_id, func.count(Metric.id))
            .filter(Metric.service_id.in_(svc_ids), Metric.status == "up", Metric.timestamp >= svc_uptime_from)
            .group_by(Metric.service_id)
            .all()
        )
        max_m_ids = [
            mid for _, mid in (
                db.query(Metric.service_id, func.max(Metric.id))
                .filter(Metric.service_id.in_(svc_ids))
                .group_by(Metric.service_id)
                .all()
            ) if mid is not None
        ]
        latest_m_map = {
            m.service_id: m
            for m in (db.query(Metric).filter(Metric.id.in_(max_m_ids)).all() if max_m_ids else [])
        }
        for s in svc_rows:
            latest_m = latest_m_map.get(s.id)
            tot_n = int(tot_map.get(s.id, 0) or 0)
            up_n = int(up_map.get(s.id, 0) or 0)
            services_out.append({
                "service_name": s.service_name,
                "port": s.port,
                "status": (latest_m.status if latest_m else "unknown").upper(),
                "connections": int(latest_m.active_connections or 0) if latest_m else 0,
                "response_time_ms": latest_m.response_time_ms if latest_m else None,
                "uptime_pct": round((up_n / tot_n) * 100.0, 2) if tot_n else None,
            })

    fim_paths = db.query(func.count(FIMPath.id)).filter(FIMPath.server_id == sid).scalar() or 0
    fim_unacked = (
        db.query(func.count(FIMEvent.id))
        .filter(FIMEvent.server_id == sid, FIMEvent.acknowledged == 0)
        .scalar()
        or 0
    )

    is_online = bool(srv.last_seen and srv.last_seen >= now - timedelta(seconds=90))
    cpu_info = hw.get("cpu") if isinstance(hw.get("cpu"), dict) else {}
    plat_info = hw.get("platform") if isinstance(hw.get("platform"), dict) else {}

    return {
        "ok": True,
        "range": range_key,
        "period_start": start.isoformat() + "Z",
        "period_end": now.isoformat() + "Z",
        "generated_at": now.isoformat() + "Z",
        "generated_by": generated_by,
        "host": {
            "id": srv.id,
            "hostname": srv.hostname,
            "ip_address": srv.ip_address,
            "group_name": srv.group_name or "Ungrouped",
            "os_label": (ex.os_label if ex else None) or "Linux",
            "kernel": (ex.kernel if ex else None) or "-",
            "arch": (ex.arch if ex else None) or "-",
            "agent_version": (ex.agent_version if ex else None) or "-",
            "is_online": is_online,
            "is_maintenance": bool(srv.is_maintenance),
            "is_proxmox_ha": bool(srv.is_proxmox_ha),
            "uptime_secs": int(latest_snap.uptime_secs or 0) if latest_snap else 0,
            "procs": int(latest_snap.procs or 0) if latest_snap else 0,
            "cpu_model": cpu_info.get("model") or "-",
            "cpu_cores": cpu_info.get("cores") or None,
            "ram_total_bytes": int(latest_snap.mem_total or 0) if latest_snap else 0,
            "swap_total_bytes": int(latest_snap.swap_total or 0) if latest_snap else 0,
            "platform": plat_info.get("virt") or "Host",
            "notes": srv.notes or "",
        },
        "performance": {
            **snap_stats,
            "load1_avg": round(float(load_row[0]), 2) if load_row and load_row[0] is not None else None,
            "load1_max": round(float(load_row[1]), 2) if load_row and load_row[1] is not None else None,
            "live_cpu": round(float(latest_snap.cpu or 0.0), 1) if latest_snap else None,
            "live_ram_pct": round((latest_snap.mem_used / latest_snap.mem_total) * 100.0, 1) if latest_snap and latest_snap.mem_total else None,
        },
        "storage": [
            {
                "mount": d.get("mount") or d.get("mounted_on") or "/",
                "fs": d.get("type") or d.get("filesystem") or d.get("device") or "-",
                "total_bytes": int(d.get("total_bytes") or d.get("total") or 0),
                "used_bytes": int(d.get("used_bytes") or d.get("used") or 0),
                "used_pct": round(float(d.get("used_percent") or d.get("percent") or d.get("pct") or 0), 1),
            }
            for d in disks_raw if isinstance(d, dict)
        ],
        "network": [
            {
                "iface": n.get("iface") or n.get("name") or "-",
                "is_up": bool(n.get("is_up", 1)),
                "speed": n.get("speed") or "-",
                "rx_rate": float(n.get("rx_rate") or 0),
                "tx_rate": float(n.get("tx_rate") or 0),
                "rx_total": int(n.get("rx") or 0),
                "tx_total": int(n.get("tx") or 0),
            }
            for n in net_raw if isinstance(n, dict) and (n.get("iface") or n.get("name")) != "lo"
        ],
        "services": services_out,
        "security": {
            "apt_upgradable": int(ex.apt_upgradable or 0) if ex else 0,
            "listening_ports": len(ports) if isinstance(ports, list) else 0,
            "ssl_certs": len(ssl_list) if isinstance(ssl_list, list) else 0,
            "fim_paths": int(fim_paths),
            "fim_unacked": int(fim_unacked),
        },
        "incident_summary": inc_summary,
        "incidents": [
            {
                "id": p.id,
                "status": "CLOSED" if p.resolved_at else "ACTIVE",
                "severity": ("CRITICAL" if (p.severity or "").lower() == "average" else (p.severity or "info")).upper(),
                "message": p.message,
                "started_at": p.started_at.isoformat() + "Z" if p.started_at else "",
                "resolved_at": p.resolved_at.isoformat() + "Z" if p.resolved_at else "",
                "acknowledged_by": p.acknowledged_by or "",
                "is_ignored": bool(p.is_ignored),
            }
            for p in recent_probs
        ],
    }
