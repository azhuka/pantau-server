"""Domain service for generating executive SLA, asset health, and incident summary reports."""

import json
from datetime import datetime, timedelta
from core.time_utils import utcnow, is_agent_online
from typing import Optional
from sqlalchemy import func, case, text, and_, desc
from sqlalchemy.orm import Session

from models.server import Server, ServerExtras, SystemSnapshot, SysSnapshotHour, Service, Metric
from models.problem import ServerProblem
from models.probe import ProbeTarget
from models.fim import FIMPath, FIMEvent
from models.user import User
from services.server_actions_service import get_server_action_history_payload


def _parse_range(range_key: str) -> tuple[datetime, datetime]:
    now = utcnow()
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
    mem_pct_expr = case(
        (SysSnapshotHour.mem_total > 0, (SysSnapshotHour.mem_used_avg * 100.0) / SysSnapshotHour.mem_total),
        else_=None,
    )
    rows = (
        db.query(
            SysSnapshotHour.server_id,
            func.avg(SysSnapshotHour.cpu_avg),
            func.max(SysSnapshotHour.cpu_max),
            func.avg(mem_pct_expr),
            func.max(mem_pct_expr),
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
    for sid, cpu_avg, cpu_max, ram_avg, ram_max, disk_pct in rows:
        stats[sid] = {
            "cpu_avg": round(float(cpu_avg), 1) if cpu_avg is not None else None,
            "cpu_max": round(float(cpu_max), 1) if cpu_max is not None else None,
            "ram_avg": round(float(ram_avg), 1) if ram_avg is not None else None,
            "ram_max": round(float(ram_max), 1) if ram_max is not None else None,
            "disk_pct": round(float(disk_pct), 1) if disk_pct is not None else None,
        }

    # Bound raw sys_snapshots fallback strictly to the recent 2h window so large historical ranges stay fast.
    missing_ids = [sid for sid in srv_ids if sid not in stats]
    if missing_ids:
        raw_start = max(start, now - timedelta(hours=2))
        raw_mem_pct = case(
            (SystemSnapshot.mem_total > 0, (SystemSnapshot.mem_used * 100.0) / SystemSnapshot.mem_total),
            else_=None,
        )
        raw_rows = (
            db.query(
                SystemSnapshot.server_id,
                func.avg(SystemSnapshot.cpu),
                func.max(SystemSnapshot.cpu),
                func.avg(raw_mem_pct),
                func.max(raw_mem_pct),
                func.max(SystemSnapshot.id),
            )
            .filter(
                SystemSnapshot.server_id.in_(missing_ids),
                SystemSnapshot.timestamp >= raw_start,
                SystemSnapshot.timestamp <= now,
            )
            .group_by(SystemSnapshot.server_id)
            .all()
        )
        latest_ids = [r[5] for r in raw_rows if r[5] is not None]
        disk_by_id: dict[int, float | None] = {}
        if latest_ids:
            for snap_id, disks_raw in db.query(SystemSnapshot.id, SystemSnapshot.disks).filter(SystemSnapshot.id.in_(latest_ids)).all():
                disks = _safe_json(disks_raw, [])
                pcts = []
                if isinstance(disks, list):
                    for d in disks:
                        if isinstance(d, dict) and d.get("pct") is not None:
                            try:
                                pcts.append(float(d["pct"]))
                            except (TypeError, ValueError):
                                pass
                disk_by_id[snap_id] = max(pcts) if pcts else None
        for sid, cpu_avg, cpu_max, ram_avg, ram_max, latest_id in raw_rows:
            disk_pct = disk_by_id.get(latest_id) if latest_id is not None else None
            stats[sid] = {
                "cpu_avg": round(float(cpu_avg), 1) if cpu_avg is not None else None,
                "cpu_max": round(float(cpu_max), 1) if cpu_max is not None else None,
                "ram_avg": round(float(ram_avg), 1) if ram_avg is not None else None,
                "ram_max": round(float(ram_max), 1) if ram_max is not None else None,
                "disk_pct": round(float(disk_pct), 1) if disk_pct is not None else None,
            }
    return stats


def _collect_incident_stats(db: Session, srv_ids: list[int], server_id: Optional[int], start: datetime) -> tuple[dict, dict[int, dict]]:
    if not srv_ids:
        return {
            "total_incidents": 0,
            "active_incidents": 0,
            "resolved_incidents": 0,
            "mttr_minutes": None,
            "severity": {"high": 0, "average": 0, "warning": 0, "info": 0},
        }, {}
    is_active_expr = case((ServerProblem.resolved_at.is_(None), 1), else_=0)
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

    sev_totals = {"high": 0, "average": 0, "warning": 0, "info": 0}
    total_inc = 0
    active_count = 0
    resolved_count = 0
    weighted_mttr = 0.0
    for sev_raw, cnt, act, res_n, avg_sec in sev_rows:
        c = int(cnt or 0)
        r = int(res_n or 0)
        sev = (sev_raw or "info").lower()
        if sev == "danger":
            sev = "high"
        elif sev == "critical":
            sev = "average"
        if sev not in sev_totals:
            sev = "info"
        sev_totals[sev] += c
        if sev == "info":
            continue
        total_inc += c
        active_count += int(act or 0)
        resolved_count += r
        if avg_sec is not None and r > 0:
            weighted_mttr += max(0.0, float(avg_sec)) * r

    avg_mttr = round((weighted_mttr / resolved_count) / 60.0, 1) if resolved_count > 0 else None

    is_severe_expr = case((ServerProblem.severity.in_(["high", "average"]), 1), else_=0)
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
    allowed_server_ids: Optional[list[int]] = None,
) -> dict:
    """Aggregate asset health, resource averages, incident counts, MTTR, and endpoint status."""
    start, now = _parse_range(range_key)

    srv_q = db.query(Server).filter(Server.is_active == 1)
    if allowed_server_ids is not None:
        srv_q = srv_q.filter(Server.id.in_(allowed_server_ids))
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

    asset_rows = []
    online_count = 0
    for s in servers:
        ex = extras_map.get(s.id)
        st = snap_stats.get(s.id, {})
        ib = inc_by_srv.get(s.id, {"total": 0, "active": 0, "severe": 0})
        is_online = is_agent_online(s.last_seen, now)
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

    probe_q = db.query(ProbeTarget).filter(ProbeTarget.is_active == 1)
    if allowed_server_ids is not None:
        probe_q = probe_q.filter(ProbeTarget.server_id.in_(allowed_server_ids)) if allowed_server_ids else probe_q.filter(ProbeTarget.id == -1)
    probes = probe_q.order_by(ProbeTarget.name.asc()).all()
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

    total_window_sec = max(1.0, (now - start).total_seconds())
    downtime_by_srv: dict[int, float] = {sid: 0.0 for sid in srv_ids}
    if srv_ids:
        stale_rows = (
            db.query(ServerProblem.server_id, ServerProblem.started_at, ServerProblem.resolved_at)
            .filter(
                ServerProblem.server_id.in_(srv_ids),
                ServerProblem.key == "agent_stale",
                ServerProblem.started_at <= now,
                (ServerProblem.resolved_at.is_(None)) | (ServerProblem.resolved_at >= start),
            )
            .all()
        )
        for p_sid, p_start, p_end in stale_rows:
            if p_sid not in downtime_by_srv or not p_start:
                continue
            ov_start = max(start, p_start)
            ov_end = min(now, p_end or now)
            if ov_end > ov_start:
                downtime_by_srv[p_sid] += (ov_end - ov_start).total_seconds()
    if servers:
        total_possible = total_window_sec * len(servers)
        total_down = sum(min(total_window_sec, dt) for dt in downtime_by_srv.values())
        avail_pct = round(max(0.0, min(100.0, ((total_possible - total_down) / total_possible) * 100.0)), 1)
    else:
        avail_pct = 100.0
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
    user_actor: Optional[User] = None,
) -> dict | None:
    """Build comprehensive per-server report: identity, hardware, SLA, storage, network, services, security, incidents."""
    start, now = _parse_range(range_key)
    srv = db.query(Server).filter(Server.id == sid, Server.is_active == 1).first()
    if not srv:
        return None

    ex = db.query(ServerExtras).filter(ServerExtras.server_id == sid).first()
    hw = _safe_json(ex.hardware_specs if ex else None, {})
    ports = _safe_json(ex.listening_ports if ex else None, [])
    fw_raw = _safe_json(ex.firewall if ex else None, {})
    accts_raw = _safe_json(ex.accounts if ex else None, [])
    cron_raw = _safe_json(ex.cron_jobs if ex else None, {})
    apt_pkgs = _safe_json(ex.apt_packages if ex else None, [])
    ssl_list = _safe_json(ex.ssl_certs if ex else None, [])
    procs_raw = _safe_json(ex.top_procs if ex else None, {})

    latest_snap = (
        db.query(SystemSnapshot)
        .filter(SystemSnapshot.server_id == sid)
        .order_by(desc(SystemSnapshot.timestamp), desc(SystemSnapshot.id))
        .first()
    )
    disks_raw = _safe_json(latest_snap.disks if latest_snap else None, [])
    net_raw = _safe_json(latest_snap.net if latest_snap else None, [])

    snap_stats = _collect_snap_stats(db, [sid], range_key, start, now).get(sid, {})
    load_row = (
        db.query(func.avg(SysSnapshotHour.load1_avg), func.max(SysSnapshotHour.load1_avg))
        .filter(SysSnapshotHour.server_id == sid, SysSnapshotHour.bucket >= start, SysSnapshotHour.bucket <= now)
        .first()
    )
    if not load_row or (load_row[0] is None and load_row[1] is None):
        raw_load_start = max(start, now - timedelta(hours=2))
        load_row = (
            db.query(func.avg(SystemSnapshot.load1), func.max(SystemSnapshot.load1))
            .filter(SystemSnapshot.server_id == sid, SystemSnapshot.timestamp >= raw_load_start, SystemSnapshot.timestamp <= now)
            .first()
        )

    inc_summary, _ = _collect_incident_stats(db, [sid], sid, start)
    recent_probs = (
        db.query(ServerProblem)
        .filter(ServerProblem.server_id == sid, ServerProblem.started_at >= start)
        .order_by(desc(ServerProblem.started_at))
        .limit(2000)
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
        latest_m_map = {}
        for sv_id in svc_ids:
            m_row = (
                db.query(Metric)
                .filter(Metric.service_id == sv_id)
                .order_by(desc(Metric.timestamp), desc(Metric.id))
                .first()
            )
            if m_row:
                latest_m_map[sv_id] = m_row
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

    fim_path_rows = db.query(FIMPath).filter(FIMPath.server_id == sid).order_by(FIMPath.path.asc()).all()
    fim_event_rows = (
        db.query(FIMEvent)
        .filter(FIMEvent.server_id == sid, FIMEvent.detected_at >= start)
        .order_by(desc(FIMEvent.detected_at))
        .limit(100)
        .all()
    )
    fim_unacked = sum(1 for e in fim_event_rows if not e.acknowledged)

    is_online = is_agent_online(srv.last_seen, now)
    cpu_info = hw.get("cpu") if isinstance(hw.get("cpu"), dict) else {}
    plat_info = hw.get("platform") if isinstance(hw.get("platform"), dict) else {}
    hw_disks = hw.get("disks") if isinstance(hw.get("disks"), list) else []
    fw_rules = fw_raw.get("rules") if isinstance(fw_raw, dict) and isinstance(fw_raw.get("rules"), list) else []
    fw_blocked = fw_raw.get("blocked_ips") if isinstance(fw_raw, dict) and isinstance(fw_raw.get("blocked_ips"), list) else []
    cron_jobs = cron_raw.get("jobs") if isinstance(cron_raw, dict) and isinstance(cron_raw.get("jobs"), list) else []
    cron_timers = cron_raw.get("timers") if isinstance(cron_raw, dict) and isinstance(cron_raw.get("timers"), list) else []
    top_cpu = procs_raw.get("cpu") if isinstance(procs_raw, dict) and isinstance(procs_raw.get("cpu"), list) else []
    top_mem = procs_raw.get("mem") if isinstance(procs_raw, dict) and isinstance(procs_raw.get("mem"), list) else []

    actor_obj = user_actor or User(id=0, username=generated_by, role="operator")
    is_master = bool(actor_obj.is_master_admin)
    is_viewer = bool(getattr(actor_obj, "is_viewer", False))
    can_ports = is_master or is_viewer or actor_obj.has_perm("can_services") or actor_obj.has_perm("can_processes") or actor_obj.has_perm("can_firewall")
    can_fw = is_master or actor_obj.has_perm("can_firewall")
    can_accts = is_master or is_viewer or actor_obj.has_perm("can_users_sys")
    can_cron = is_master or is_viewer or actor_obj.has_perm("can_cron")
    can_apt = is_master or is_viewer or actor_obj.has_perm("can_apt")
    can_ssl = is_master or is_viewer or actor_obj.has_perm("can_ssl")
    can_procs = is_master or actor_obj.has_perm("can_processes")
    can_audit = is_master or is_viewer or actor_obj.has_perm("can_audit")

    action_history_rows = get_server_action_history_payload(db, sid, actor_obj, limit=100).get("actions", []) if can_audit else []
    master_names: set[str] = set()
    if not is_master:
        master_names = {
            u[0].lower()
            for u in db.query(User.username).filter(User.role.in_(["master_admin", "master-admin"])).all()
            if u[0]
        }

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
            "cpu_mhz": cpu_info.get("mhz") or None,
            "ram_total_bytes": int(latest_snap.mem_total or 0) if latest_snap else 0,
            "ram_used_bytes": int(latest_snap.mem_used or 0) if latest_snap else 0,
            "swap_total_bytes": int(latest_snap.swap_total or 0) if latest_snap else 0,
            "swap_used_bytes": int(latest_snap.swap_used or 0) if latest_snap else 0,
            "platform": plat_info.get("virt") or "Host",
            "vendor": plat_info.get("vendor") or "-",
            "model": plat_info.get("model") or "-",
            "notes": srv.notes or "",
        },
        "performance": {
            **snap_stats,
            "load1_avg": round(float(load_row[0]), 2) if load_row and load_row[0] is not None else None,
            "load1_max": round(float(load_row[1]), 2) if load_row and load_row[1] is not None else None,
            "live_cpu": round(float(latest_snap.cpu or 0.0), 1) if latest_snap else None,
            "live_ram_pct": round((latest_snap.mem_used / latest_snap.mem_total) * 100.0, 1) if latest_snap and latest_snap.mem_total else None,
            "live_load": [round(float(latest_snap.load1 or 0), 2), round(float(latest_snap.load5 or 0), 2), round(float(latest_snap.load15 or 0), 2)] if latest_snap else [],
        },
        "hardware_disks": [
            {
                "device": dk.get("device") or dk.get("name") or "-",
                "type": dk.get("type") or "-",
                "model": dk.get("model") or "-",
                "size_bytes": int(dk.get("size_bytes") or 0),
                "smart_health": (dk.get("smart") or {}).get("status_label") or (dk.get("smart") or {}).get("health") or "-",
                "temp_c": (dk.get("smart") or {}).get("temp_c"),
                "wearout_pct": (dk.get("smart") or {}).get("wearout_remaining") if (dk.get("smart") or {}).get("wearout_remaining") is not None else (dk.get("smart") or {}).get("wearout_pct"),
            }
            for dk in hw_disks if isinstance(dk, dict)
        ],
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
                "mac": n.get("mac") or "-",
                "ip_addrs": n.get("ip_addrs") or [],
                "rx_rate": float(n.get("rx_rate") or 0),
                "tx_rate": float(n.get("tx_rate") or 0),
                "rx_total": int(n.get("rx") or 0),
                "tx_total": int(n.get("tx") or 0),
            }
            for n in net_raw if isinstance(n, dict) and (n.get("iface") or n.get("name")) != "lo"
        ],
        "services": services_out,
        "listening_ports": ([
            {
                "proto": (pt.get("proto") or "tcp").upper(),
                "ip": pt.get("ip") or "*",
                "port": pt.get("port"),
                "process": pt.get("pname") or pt.get("proc") or "-",
                "pid": pt.get("pid"),
                "scope": "PUBLIC" if pt.get("is_public") else ("LOOPBACK" if pt.get("is_loopback") else "INTERNAL"),
            }
            for pt in (ports if isinstance(ports, list) else []) if isinstance(pt, dict)
        ] if can_ports else []),
        "firewall": ({
            "backend": fw_raw.get("backend") or "-",
            "status": fw_raw.get("status") or "unknown",
            "rules_count": len(fw_rules),
            "blocked_ips": fw_blocked[:50],
            "rules": fw_rules[:60],
        } if can_fw else {"backend": "-", "status": "restricted", "rules_count": 0, "blocked_ips": [], "rules": []}),
        "accounts": ([
            {
                "user": a.get("user") or "-",
                "uid": a.get("uid"),
                "shell": a.get("shell") or "-",
                "is_sudo": bool(a.get("is_sudo")),
                "is_locked": bool(a.get("is_locked")),
                "active_sessions": len(a.get("sessions") or []),
            }
            for a in (accts_raw if isinstance(accts_raw, list) else [])
            if isinstance(a, dict) and (not a.get("is_system") or a.get("is_sudo") or len(a.get("sessions") or []) > 0)
        ] if can_accts else []),
        "cron": ({"jobs_count": len(cron_jobs), "timers_count": len(cron_timers), "jobs": cron_jobs[:50], "timers": cron_timers[:50]} if can_cron else {"jobs_count": 0, "timers_count": 0, "jobs": [], "timers": []}),
        "pending_packages": ([
            {"name": pk.get("name") or "-", "version": pk.get("version") or "-"}
            for pk in (apt_pkgs if isinstance(apt_pkgs, list) else [])[:100] if isinstance(pk, dict)
        ] if can_apt else []),
        "ssl_certs": ([
            {
                "path": c.get("path") or "-",
                "domains": ", ".join(c.get("domains") or []) or c.get("subject") or "-",
                "not_after": c.get("not_after") or "-",
                "days_left": c.get("days_left"),
                "status": "EXPIRED" if c.get("is_expired") else ("CRITICAL" if c.get("is_critical") else ("WARNING" if c.get("is_warning") else "VALID")),
            }
            for c in (ssl_list if isinstance(ssl_list, list) else []) if isinstance(c, dict)
        ] if can_ssl else []),
        "fim": ({
            "paths": [
                {"path": fp.path, "status": fp.status or "ok", "sha256": (fp.sha256_hash or "-")[:16], "last_checked": fp.last_checked_at.isoformat() + "Z" if fp.last_checked_at else "-"}
                for fp in fim_path_rows
            ],
            "events": [
                {"path": ev.path, "event_type": ev.event_type or "modified", "acknowledged": bool(ev.acknowledged), "detected_at": ev.detected_at.isoformat() + "Z" if ev.detected_at else "-"}
                for ev in fim_event_rows
            ],
        } if can_audit else {"paths": [], "events": []}),
        "top_processes": (top_cpu[:15] if can_procs else []),
        "top_mem_processes": (top_mem[:15] if can_procs else []),
        "action_history": action_history_rows,
        "security": {
            "apt_upgradable": int(ex.apt_upgradable or 0) if (ex and can_apt) else 0,
            "listening_ports": len(ports) if (isinstance(ports, list) and can_ports) else 0,
            "ssl_certs": len(ssl_list) if (isinstance(ssl_list, list) and can_ssl) else 0,
            "fim_paths": len(fim_path_rows) if can_audit else 0,
            "fim_unacked": int(fim_unacked) if can_audit else 0,
        },
        "incident_summary": inc_summary,
        "incidents": [
            {
                "id": p.id,
                "server_id": p.server_id,
                "hostname": srv.hostname,
                "key": p.key or "",
                "status": "CLOSED" if p.resolved_at else "ACTIVE",
                "severity": ("HIGH" if (p.severity or "").lower() == "danger" else ("AVERAGE" if (p.severity or "").lower() == "critical" else (p.severity or "info"))).upper(),
                "message": p.message,
                "tip": p.tip or "",
                "context": p.context,
                "started_at": p.started_at.isoformat() + "Z" if p.started_at else "",
                "resolved_at": p.resolved_at.isoformat() + "Z" if p.resolved_at else "",
                "resolved_note": p.resolved_note or "",
                "acknowledged_by": ("System" if (p.acknowledged_by or "").lower() in master_names else p.acknowledged_by) if p.acknowledged_by else "",
                "is_ignored": bool(p.is_ignored),
            }
            for p in recent_probs
        ],
    }
