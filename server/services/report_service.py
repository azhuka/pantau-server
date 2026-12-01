"""Domain service for generating executive SLA, asset health, and incident summary reports."""

from datetime import datetime, timedelta
from typing import Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from models.server import Server, ServerExtras, SystemSnapshot
from models.problem import ServerProblem
from models.probe import ProbeTarget
from services.workspace_service import _extract_max_disk_pct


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

    extras_map = {}
    if srv_ids:
        for ex in db.query(ServerExtras).filter(ServerExtras.server_id.in_(srv_ids)).all():
            extras_map[ex.server_id] = ex

    snap_stats = {}
    if srv_ids:
        rows = (
            db.query(
                SystemSnapshot.server_id,
                func.avg(SystemSnapshot.cpu),
                func.max(SystemSnapshot.cpu),
                func.max(SystemSnapshot.mem_total),
                func.avg(SystemSnapshot.mem_used),
                func.max(SystemSnapshot.mem_used),
                func.count(SystemSnapshot.id),
            )
            .filter(
                SystemSnapshot.server_id.in_(srv_ids),
                SystemSnapshot.timestamp >= start,
                SystemSnapshot.timestamp <= now,
            )
            .group_by(SystemSnapshot.server_id)
            .all()
        )
        for sid, cpu_avg, cpu_max, mem_tot, mem_avg, mem_max, cnt in rows:
            ram_avg_pct = round((float(mem_avg) / float(mem_tot)) * 100.0, 1) if mem_tot and mem_avg is not None else None
            ram_max_pct = round((float(mem_max) / float(mem_tot)) * 100.0, 1) if mem_tot and mem_max is not None else None
            latest_snap = (
                db.query(SystemSnapshot.disks)
                .filter(SystemSnapshot.server_id == sid)
                .order_by(SystemSnapshot.id.desc())
                .first()
            )
            disk_pct = _extract_max_disk_pct(latest_snap[0]) if latest_snap else None
            snap_stats[sid] = {
                "cpu_avg": round(float(cpu_avg), 1) if cpu_avg is not None else None,
                "cpu_max": round(float(cpu_max), 1) if cpu_max is not None else None,
                "ram_avg": ram_avg_pct,
                "ram_max": ram_max_pct,
                "disk_pct": disk_pct,
                "samples": int(cnt or 0),
            }

    prob_q = db.query(ServerProblem).filter(ServerProblem.started_at >= start)
    if srv_ids:
        prob_q = prob_q.filter(ServerProblem.server_id.in_(srv_ids))
    elif server_id is not None:
        prob_q = prob_q.filter(ServerProblem.server_id == server_id)
    problems = prob_q.all()

    inc_by_srv: dict[int, dict] = {}
    sev_totals = {"danger": 0, "critical": 0, "warning": 0, "info": 0}
    active_count = 0
    resolved_count = 0
    mttr_mins: list[float] = []

    for p in problems:
        sev = (p.severity or "info").lower()
        if sev == "average":
            sev = "critical"
        if sev not in sev_totals:
            sev = "info"
        sev_totals[sev] += 1
        if p.is_active and not p.resolved_at:
            active_count += 1
        elif p.resolved_at:
            resolved_count += 1
            if p.started_at:
                mttr_mins.append(max(0.0, (p.resolved_at - p.started_at).total_seconds() / 60.0))

        if p.server_id:
            bucket = inc_by_srv.setdefault(p.server_id, {"total": 0, "active": 0, "danger": 0, "critical": 0})
            bucket["total"] += 1
            if p.is_active and not p.resolved_at:
                bucket["active"] += 1
            if sev in ("danger", "critical"):
                bucket[sev] += 1

    online_cutoff = now - timedelta(seconds=90)
    asset_rows = []
    online_count = 0
    for s in servers:
        ex = extras_map.get(s.id)
        st = snap_stats.get(s.id, {})
        ib = inc_by_srv.get(s.id, {"total": 0, "active": 0, "danger": 0, "critical": 0})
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
            "incidents_severe": ib["danger"] + ib["critical"],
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

    avg_mttr = round(sum(mttr_mins) / len(mttr_mins), 1) if mttr_mins else None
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
            "total_incidents": len(problems),
            "active_incidents": active_count,
            "resolved_incidents": resolved_count,
            "mttr_minutes": avg_mttr,
            "severity": sev_totals,
        },
        "assets": asset_rows,
        "endpoints": probe_rows,
    }
