"""Domain service for querying NOC incidents, MTTR statistics, and incident triage actions."""

import json
import logging
from datetime import datetime, timedelta
from core.time_utils import is_agent_online, utcnow
from fastapi import HTTPException
from sqlalchemy import desc
from sqlalchemy.orm import Session
from models.command import Command
from models.misc import AuditLog
from models.problem import EarlyWarningDismissal, OperatorMessage, ServerProblem
from models.probe import ProbeTarget
from models.network_device import NetworkDevice
from models.server import Server, ServerExtras, SystemSnapshot
from models.user import User
from services.problem_helpers import _was_pantau_self_action_window, get_server_thresholds

logger = logging.getLogger("pantau.problem_query")


def _classify_resolution_type(prob: ServerProblem) -> str:
    note = (prob.resolved_note or "").strip().lower()
    if prob.acknowledged_by or note == "manual" or "operator" in note:
        return "manual"
    if "server_online" in note:
        return "online"
    if "service_up" in note:
        return "service_up"
    if "server_offline" in note or "stale" in note:
        return "stale_closed"
    if "session_closed" in note or "ssh_closed" in note:
        return "session_closed"
    if "packages_updated" in note:
        return "packages_updated"
    if "duplicate" in note or "dedup" in note:
        return "dedup"
    return "auto"


def _classify_component(key: str) -> str:
    k = (key or "").lower()
    if k.startswith(("probe_failed", "probe_degraded")):
        return "Endpoint"
    if k.startswith("nd_"):
        return "Network"
    if k.startswith("cpu") or "load" in k:
        return "CPU"
    if k.startswith(("mem", "ram", "swap")):
        return "Memory"
    if k.startswith("disk") or "inode" in k:
        return "Storage"
    if k.startswith(("service_down", "service_flapping")):
        return "Services"
    if k.startswith("ssh_") or "firewall" in k or "fim" in k:
        return "Security"
    if k == "agent_stale" or "offline" in k or "host_down" in k:
        return "Connectivity"
    if k.startswith("apt") or "pkg" in k:
        return "Packages"
    return "System"


def list_problems_payload(
    db: Session,
    user: User,
    active_only: bool = True,
    server_id: int | None = None,
    group_name: str | None = None,
    severity: str | None = None,
    res_type: str | None = None,
    period: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int = 150,
) -> dict:
    """Query active or resolved incidents with RBAC scoping and master-admin actor masking."""
    query = (
        db.query(ServerProblem, Server.hostname, Server.group_name, ProbeTarget.name, NetworkDevice.name)
        .outerjoin(Server, Server.id == ServerProblem.server_id)
        .outerjoin(ProbeTarget, ProbeTarget.id == ServerProblem.probe_id)
        .outerjoin(NetworkDevice, NetworkDevice.id == ServerProblem.network_device_id)
    )

    now = utcnow()
    if active_only:
        query = query.filter(ServerProblem.resolved_at.is_(None))
    else:
        query = query.filter(ServerProblem.resolved_at.is_not(None))
        if period == "today":
            query = query.filter(ServerProblem.resolved_at >= now.replace(hour=0, minute=0, second=0, microsecond=0))
        elif period == "24h":
            query = query.filter(ServerProblem.resolved_at >= now - timedelta(hours=24))
        elif period == "7d":
            query = query.filter(ServerProblem.resolved_at >= now - timedelta(days=7))
        elif period == "30d":
            query = query.filter(ServerProblem.resolved_at >= now - timedelta(days=30))
        elif period == "custom" or start_date or end_date:
            try:
                if start_date:
                    query = query.filter(ServerProblem.resolved_at >= datetime.fromisoformat(start_date[:10]))
                if end_date:
                    e_dt = datetime.fromisoformat(end_date[:10]).replace(hour=23, minute=59, second=59)
                    query = query.filter(ServerProblem.resolved_at <= e_dt)
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid date format; expected YYYY-MM-DD")

    if server_id:
        query = query.filter(ServerProblem.server_id == server_id)
    if group_name:
        if group_name == "__none__":
            query = query.filter((Server.group_name.is_(None)) | (Server.group_name == ""))
        else:
            query = query.filter(Server.group_name == group_name)
    if severity and severity != "all":
        query = query.filter(ServerProblem.severity == severity)

    allowed_ids = user.get_allowed_server_ids()
    if allowed_ids is not None:
        if allowed_ids:
            query = query.filter(ServerProblem.server_id.in_(allowed_ids))
        else:
            query = query.filter(ServerProblem.id == -1)
    problems = query.order_by(ServerProblem.id.desc()).limit(limit).all()
    master_names: set[str] = set()
    if not user.is_master_admin:
        master_names = {
            u.username.lower()
            for u in db.query(User).filter(User.role.in_(["master_admin", "master-admin"])).all()
            if u.username
        }

    def _mask_actor(name: str | None) -> str | None:
        if not name:
            return name
        if not user.is_master_admin and name.strip().lower() in master_names:
            return "System"
        return name

    result = []
    for prob, hostname, s_group_name, probe_name, nd_name in problems:
        if not user.can_access_server(prob.server_id):
            continue
        if not hostname and probe_name:
            hostname = f"[Endpoint] {probe_name}"
            s_group_name = s_group_name or "Endpoint"
        elif not hostname and nd_name:
            hostname = f"[Network] {nd_name}"
            s_group_name = s_group_name or "Network"
        elif not hostname:
            hostname = "Standalone Asset"

        derived_res_type = _classify_resolution_type(prob) if prob.resolved_at else None
        if res_type and res_type != "all" and derived_res_type != res_type:
            continue

        is_ign = bool(prob.is_ignored)
        if is_ign and prob.ignored_until and prob.ignored_until < now:
            prob.is_ignored = 0
            prob.ignored_until = None
            prob.ignored_reason = None
            prob.ignore_mode = None
            is_ign = False
            try:
                db.commit()
            except Exception:
                db.rollback()

        context_obj = None
        if prob.context:
            try:
                context_obj = json.loads(prob.context)
            except Exception:
                context_obj = prob.context

        af_meta_obj = None
        if getattr(prob, "auto_fix_meta", None):
            try:
                af_meta_obj = json.loads(prob.auto_fix_meta)
                if isinstance(af_meta_obj, dict) and af_meta_obj.get("triggered_by"):
                    af_meta_obj["triggered_by"] = _mask_actor(af_meta_obj.get("triggered_by"))
            except Exception:
                af_meta_obj = None

        ai_analysis_obj = None
        if getattr(prob, "ai_analysis", None):
            try:
                ai_analysis_obj = json.loads(prob.ai_analysis)
            except Exception:
                ai_analysis_obj = None

        action = None
        if prob.key.startswith("ssh_active_session:"):
            action = "terminate_session"
        elif prob.key.startswith("service_down:"):
            action = "restart_service"

        duration_sec = None
        if prob.started_at:
            end_t = prob.resolved_at or now
            duration_sec = max(0, int((end_t - prob.started_at).total_seconds()))

        result.append({
            "id": prob.id,
            "server_id": prob.server_id,
            "probe_id": prob.probe_id,
            "network_device_id": prob.network_device_id,
            "probe_name": probe_name,
            "hostname": hostname,
            "group_name": s_group_name or "",
            "component": _classify_component(prob.key),
            "key": prob.key,
            "severity": prob.severity,
            "message": prob.message,
            "tip": prob.tip,
            "started_at": prob.started_at.isoformat() if prob.started_at else None,
            "resolved_at": prob.resolved_at.isoformat() if prob.resolved_at else None,
            "resolved_note": prob.resolved_note,
            "res_type": derived_res_type,
            "duration_sec": duration_sec,
            "is_active": prob.is_active,
            "acknowledged_by": _mask_actor(prob.acknowledged_by),
            "acknowledged_at": prob.acknowledged_at.isoformat() if prob.acknowledged_at else None,
            "is_ignored": is_ign,
            "ignored_until": prob.ignored_until.isoformat() if prob.ignored_until else None,
            "auto_fix_status": getattr(prob, "auto_fix_status", None),
            "auto_fix_meta": af_meta_obj,
            "ai_status": getattr(prob, "ai_status", None),
            "ai_error": getattr(prob, "ai_error", None),
            "ai_analyzed_at": prob.ai_analyzed_at.isoformat() if getattr(prob, "ai_analyzed_at", None) else None,
            "ai_analysis": ai_analysis_obj,
            "ignored_by": _mask_actor(prob.ignored_by),
            "ignored_reason": prob.ignored_reason,
            "ignore_mode": prob.ignore_mode,
            "action": action,
            "context": context_obj,
        })

    return {"ok": True, "problems": result}


def get_incident_stats_payload(db: Session, user: User) -> dict:
    """Compute active incident severity breakdown (high/average/warning), Notice count (info), and 30-day MTTR statistics."""
    active_probs = db.query(ServerProblem).filter(ServerProblem.resolved_at.is_(None)).all()
    counts = {"high": 0, "average": 0, "warning": 0, "info": 0, "ignored": 0, "active_total": 0}
    for p in active_probs:
        if not user.can_access_server(p.server_id):
            continue
        sev = (p.severity or "").lower()
        if sev == "danger":
            sev = "high"
        elif sev == "critical":
            sev = "average"
        if sev == "info":
            counts["info"] += 1
            continue
        if p.is_ignored:
            counts["ignored"] += 1
        else:
            counts["active_total"] += 1
            if sev in counts:
                counts[sev] += 1

    since_30d = utcnow() - timedelta(days=30)
    resolved_probs = db.query(ServerProblem).filter(
        ServerProblem.resolved_at.is_not(None),
        ServerProblem.resolved_at >= since_30d,
    ).all()

    total_resolved = 0
    auto_count = 0
    manual_count = 0
    total_duration_sec = 0.0
    for p in resolved_probs:
        if not user.can_access_server(p.server_id):
            continue
        if (p.severity or "").lower() == "info":
            continue
        total_resolved += 1
        if p.started_at and p.resolved_at:
            dur = (p.resolved_at - p.started_at).total_seconds()
            if dur > 0:
                total_duration_sec += dur
        if p.acknowledged_by or p.resolved_note == "manual":
            manual_count += 1
        else:
            auto_count += 1

    avg_mttr_sec = (total_duration_sec / total_resolved) if total_resolved > 0 else 0
    if avg_mttr_sec < 60:
        mttr_str = f"{int(avg_mttr_sec)}s"
    elif avg_mttr_sec < 3600:
        mttr_str = f"{int(avg_mttr_sec // 60)}m {int(avg_mttr_sec % 60)}s"
    else:
        mttr_str = f"{int(avg_mttr_sec // 3600)}h {int((avg_mttr_sec % 3600) // 60)}m"

    return {
        "ok": True,
        "active": counts,
        "resolved": {
            "total": total_resolved,
            "auto_count": auto_count,
            "manual_count": manual_count,
            "avg_mttr_seconds": avg_mttr_sec,
            "avg_mttr_formatted": mttr_str if total_resolved > 0 else "-",
        },
    }


def _get_scoped_active_problem(db: Session, user: User, pid: int) -> ServerProblem:
    prob = db.query(ServerProblem).filter(ServerProblem.id == pid, ServerProblem.resolved_at.is_(None)).first()
    if not prob:
        raise HTTPException(status_code=404, detail="Active incident not found")
    if prob.server_id is None:
        if user.get_allowed_server_ids() is not None:
            raise HTTPException(status_code=403, detail="Access denied: Standalone probe incidents require global scope")
    elif not user.can_access_server(prob.server_id):
        raise HTTPException(status_code=403, detail="Access denied: You do not have permission for this server")
    return prob


def acknowledge_problem_entry(db: Session, user: User, pid: int) -> dict:
    """Acknowledge an active incident."""
    prob = _get_scoped_active_problem(db, user, pid)
    now = utcnow()
    prob.acknowledged_by = user.username
    prob.acknowledged_at = now
    prob.updated_at = now
    db.add(AuditLog(
        server_id=prob.server_id,
        username=user.username,
        action="problem_ack",
        target=prob.message[:100],
        result="success",
        meta=f"Incident acknowledged by {user.username}",
        created_at=now,
    ))
    db.commit()
    return {
        "ok": True,
        "id": pid,
        "acknowledged_by": user.username,
        "acknowledged_at": now.isoformat(),
        "message": f"Incident acknowledged by {user.username}",
    }


def unacknowledge_problem_entry(db: Session, user: User, pid: int) -> dict:
    """Clear acknowledgment from an active incident."""
    prob = _get_scoped_active_problem(db, user, pid)
    now = utcnow()
    old_ack = prob.acknowledged_by
    prob.acknowledged_by = None
    prob.acknowledged_at = None
    prob.updated_at = now
    db.add(AuditLog(
        server_id=prob.server_id,
        username=user.username,
        action="problem_unack",
        target=prob.message[:100],
        result="success",
        meta=f"Incident acknowledgement cleared by {user.username} (previous: {old_ack})",
        created_at=now,
    ))
    db.commit()
    return {
        "ok": True,
        "id": pid,
        "acknowledged_by": None,
        "acknowledged_at": None,
        "message": f"Incident acknowledgement cleared by {user.username}",
    }


def ignore_problem_entry(db: Session, user: User, pid: int, body: dict) -> dict:
    """Suppress/ignore an active incident for a duration or permanently."""
    prob = _get_scoped_active_problem(db, user, pid)
    duration = str(body.get("duration", "24h")).lower().strip()
    reason = str(body.get("reason", "")).strip()[:255] or None
    now = utcnow()

    dur_map = {"2h": timedelta(hours=2), "24h": timedelta(hours=24), "7d": timedelta(days=7), "30d": timedelta(days=30)}
    if duration in dur_map:
        until = now + dur_map[duration]
        ignore_mode = "duration"
    elif duration in ("0", "perm", "permanent", "forever"):
        until = None
        ignore_mode = "permanent"
    elif duration == "incident":
        until = None
        ignore_mode = "incident"
    else:
        until = now + timedelta(hours=24)
        ignore_mode = "duration"

    prob.is_ignored = 1
    prob.ignored_until = until
    prob.ignored_by = user.username
    prob.ignored_reason = reason
    prob.ignore_mode = ignore_mode
    prob.updated_at = now
    if not prob.acknowledged_at:
        prob.acknowledged_at = now
        prob.acknowledged_by = user.username

    db.add(AuditLog(
        server_id=prob.server_id,
        username=user.username,
        action="problem_ignore",
        target=prob.message[:100],
        result="success",
        meta=f"Ignored ({duration}) by {user.username}: {reason or 'no reason provided'}",
        created_at=now,
    ))
    db.commit()
    return {
        "ok": True,
        "id": pid,
        "is_ignored": True,
        "ignored_until": until.isoformat() if until else None,
        "ignore_mode": ignore_mode,
        "ignored_by": user.username,
        "ignored_reason": reason,
        "acknowledged_by": prob.acknowledged_by,
        "acknowledged_at": prob.acknowledged_at.isoformat() if prob.acknowledged_at else None,
        "message": f"Incident ignored ({duration})",
    }


def unignore_problem_entry(db: Session, user: User, pid: int) -> dict:
    """Resume active monitoring on a previously ignored incident."""
    prob = _get_scoped_active_problem(db, user, pid)
    now = utcnow()
    db.query(ServerProblem).filter(
        ServerProblem.server_id == prob.server_id,
        ServerProblem.key == prob.key,
    ).update({
        ServerProblem.is_ignored: 0,
        ServerProblem.ignored_until: None,
        ServerProblem.ignored_reason: None,
        ServerProblem.ignore_mode: None,
        ServerProblem.updated_at: now,
    }, synchronize_session=False)
    db.add(AuditLog(
        server_id=prob.server_id,
        username=user.username,
        action="problem_unignore",
        target=prob.message[:100],
        result="success",
        meta=f"Monitoring resumed by {user.username}",
        created_at=now,
    ))
    db.commit()
    return {"ok": True, "id": pid, "is_ignored": False, "message": "Incident monitoring resumed"}


def terminate_ssh_session_entry(db: Session, user: User, pid: int) -> dict:
    """Queue an agent terminate_session command from an active ssh_active_session incident."""
    prob = db.query(ServerProblem).filter(ServerProblem.id == pid).first()
    if not prob or not prob.is_active:
        raise HTTPException(status_code=404, detail="Active problem not found")
    if prob.server_id and not user.can_access_server(prob.server_id):
        raise HTTPException(status_code=403, detail="Access denied: You do not have permission for this server")
    if not user.is_master_admin and not user.has_perm("can_users_sys"):
        raise HTTPException(status_code=403, detail="Access denied: System Users permission (can_users_sys) is required to terminate SSH sessions")
    if not prob.key.startswith("ssh_active_session:"):
        raise HTTPException(status_code=400, detail="Target incident is not an active SSH session")

    parts = prob.key.split(":")
    if len(parts) < 3:
        raise HTTPException(status_code=400, detail="Invalid incident key format")

    user_name = parts[1]
    tty_name = parts[2].replace("_", "/")
    now = utcnow()
    db.add(Command(
        server_id=prob.server_id,
        action="terminate_session",
        params=json.dumps({"user": user_name, "tty": tty_name}),
        issued_by=user.username,
        status="pending",
        created_at=now,
    ))
    db.add(AuditLog(
        server_id=prob.server_id,
        username=user.username,
        action="terminate_ssh_session",
        target=f"{user_name}@{tty_name}",
        result="queued",
        meta=f"Operator {user.username} terminated SSH session {user_name} on {tty_name}",
        created_at=now,
    ))
    db.commit()
    return {"ok": True, "message": f"SSH session termination queued for {user_name} ({tty_name})"}


def get_potential_risks_payload(db: Session, user: User | None = None) -> dict:
    """Detect early-warning operational risks from measured telemetry, SSL certs, and 24h stability."""
    now = utcnow()
    cutoff_24h = now - timedelta(hours=24)

    servers = [
        s for s in db.query(Server).filter(Server.is_active == 1, Server.is_maintenance == 0).order_by(Server.hostname.asc()).all()
        if user is None or user.can_access_server(s.id)
    ]
    if not servers:
        return {"ok": True, "risks": [], "total": 0}

    sids = [s.id for s in servers]
    extras_map = {e.server_id: e for e in db.query(ServerExtras).filter(ServerExtras.server_id.in_(sids)).all()}

    dismissed_keys: set[tuple[int, str]] = {
        (d.server_id, d.risk_key)
        for d in db.query(EarlyWarningDismissal)
        .filter(
            EarlyWarningDismissal.server_id.in_(sids),
            EarlyWarningDismissal.expires_at > now,
        )
        .all()
    }

    active_keys_by_srv: dict[int, set[str]] = {}
    for p in db.query(ServerProblem).filter(ServerProblem.server_id.in_(sids), ServerProblem.resolved_at.is_(None)).all():
        active_keys_by_srv.setdefault(p.server_id, set()).add(p.key or "")

    _excluded_flap_notes = {
        "suppressed_self_action",
        "dedup",
        "maintenance",
        "operator_reboot",
        "operator_poweroff",
        "auto_fixed",
    }
    flapping_counts: dict[int, int] = {}
    flapping_breakdown: dict[int, dict[str, int]] = {}
    flap_candidates = [
        p for p in db.query(ServerProblem).filter(
            ServerProblem.server_id.in_(sids),
            ServerProblem.resolved_at.isnot(None),
            ServerProblem.resolved_at >= cutoff_24h,
        ).all()
        if (p.key == "agent_stale" or (p.key or "").startswith("service_down:"))
        and p.is_ignored != 1
        and (p.resolved_note or "").strip().lower() not in _excluded_flap_notes
    ]
    stale_candidates = [p for p in flap_candidates if p.key == "agent_stale" and p.started_at]
    for p in flap_candidates:
        k = p.key or ""
        if k == "agent_stale":
            if p.started_at and p.resolved_at and (p.resolved_at - p.started_at).total_seconds() < 15:
                continue
            if p.started_at:
                simultaneous_srvs = {
                    q.server_id for q in stale_candidates
                    if q.started_at and abs((q.started_at - p.started_at).total_seconds()) <= 30
                }
                if len(simultaneous_srvs) >= 2:
                    continue
        if k == "agent_stale":
            if _was_pantau_self_action_window(
                db, p.server_id, p.started_at, p.resolved_at,
                ("update_agent", "restart_agent", "reboot_host", "poweroff_host"),
            ):
                continue
        else:
            svc_target = k.split(":", 1)[1].replace(".service", "").strip().lower() if ":" in k else None
            if _was_pantau_self_action_window(
                db,
                p.server_id,
                p.started_at,
                p.resolved_at,
                ("restart_service", "start_service", "reload_service", "restart", "reboot_host", "poweroff_host"),
                target_service=svc_target,
                near_start_only=True,
            ):
                continue
        flapping_counts[p.server_id] = flapping_counts.get(p.server_id, 0) + 1
        label = "disconnect" if k == "agent_stale" else k.split(":", 1)[1]
        srv_bd = flapping_breakdown.setdefault(p.server_id, {})
        srv_bd[label] = srv_bd.get(label, 0) + 1

    risks: list[dict] = []

    def _append_risk(item: dict) -> None:
        if (item["server_id"], item["risk_key"]) not in dismissed_keys:
            risks.append(item)

    for s in servers:
        active_keys = active_keys_by_srv.get(s.id, set())
        if is_agent_online(s.last_seen, now):
            th = get_server_thresholds(s, db)
            snap = (
                db.query(SystemSnapshot)
                .filter(SystemSnapshot.server_id == s.id)
                .order_by(desc(SystemSnapshot.timestamp))
                .first()
            )
            if snap:
                cpu_warn = float(th.get("cpu_warn", 85.0))
                if snap.cpu is not None and "cpu_usage" not in active_keys:
                    cpu_val = float(snap.cpu)
                    if max(0.0, cpu_warn - 10.0) <= cpu_val < cpu_warn:
                        _append_risk({
                            "risk_key": "resource_headroom:cpu",
                            "risk_type": "resource_headroom",
                            "workspace_tab": "processes",
                            "severity": "warning",
                            "server_id": s.id,
                            "hostname": s.hostname,
                            "title": f"CPU approaching warning threshold ({cpu_val:.1f}% / {cpu_warn:.0f}%)",
                            "detail": "Sustained CPU growth may soon trigger a CPU incident.",
                            "recommendation": "Inspect top CPU consumers in Host Workspace before saturation.",
                        })

                ram_warn = float(th.get("ram_warn", 85.0))
                if snap.mem_total and snap.mem_total > 0 and snap.mem_used is not None and "ram_usage" not in active_keys:
                    ram_val = (float(snap.mem_used) / float(snap.mem_total)) * 100.0
                    if max(0.0, ram_warn - 10.0) <= ram_val < ram_warn:
                        _append_risk({
                            "risk_key": "resource_headroom:ram",
                            "risk_type": "resource_headroom",
                            "workspace_tab": "processes",
                            "severity": "warning",
                            "server_id": s.id,
                            "hostname": s.hostname,
                            "title": f"Memory approaching warning threshold ({ram_val:.1f}% / {ram_warn:.0f}%)",
                            "detail": "Low memory headroom increases risk of swap thrashing or OOM kills.",
                            "recommendation": "Review memory-heavy services in Host Workspace.",
                        })

                swap_warn = float(th.get("swap_warn", 80.0))
                if snap.swap_total and snap.swap_total > 0 and snap.swap_used is not None and "swap_usage" not in active_keys:
                    swap_val = (float(snap.swap_used) / float(snap.swap_total)) * 100.0
                    if max(0.0, swap_warn - 10.0) <= swap_val < swap_warn:
                        _append_risk({
                            "risk_key": "resource_headroom:swap",
                            "risk_type": "resource_headroom",
                            "workspace_tab": "processes",
                            "severity": "info",
                            "server_id": s.id,
                            "hostname": s.hostname,
                            "title": f"Swap usage rising ({swap_val:.1f}% / {swap_warn:.0f}%)",
                            "detail": "Host is actively paging memory to swap.",
                            "recommendation": "Check whether RAM capacity or application leaks need attention.",
                        })

                disk_warn = float(th.get("disk_warn", 90.0))
                if snap.disks:
                    try:
                        disks = json.loads(snap.disks)
                        if isinstance(disks, list):
                            for d in disks:
                                if not isinstance(d, dict):
                                    continue
                                mount = d.get("mount") or d.get("mounted_on") or "/"
                                pct = float(d.get("pct") or d.get("used_percent") or d.get("percent") or 0.0)
                                if f"disk_usage:{mount}" not in active_keys and max(0.0, disk_warn - 10.0) <= pct < disk_warn:
                                    _append_risk({
                                        "risk_key": f"resource_headroom:disk:{mount}"[:160],
                                        "risk_type": "resource_headroom",
                                        "workspace_tab": "overview",
                                        "severity": "warning",
                                        "server_id": s.id,
                                        "hostname": s.hostname,
                                        "title": f"Disk {mount} approaching warning threshold ({pct:.1f}% / {disk_warn:.0f}%)",
                                        "detail": "Continuing log or data growth could fill the partition.",
                                        "recommendation": "Open Storage Analysis in Host Workspace to reclaim space early.",
                                    })
                    except Exception:
                        logger.debug("Failed to parse disks JSON for potential risks on server %s", s.id, exc_info=True)

        flap_n = flapping_counts.get(s.id, 0)
        if flap_n >= 2:
            bd = flapping_breakdown.get(s.id, {})
            has_svc = any(lbl != "disconnect" for lbl in bd)
            if len(bd) == 1:
                only_lbl, only_cnt = next(iter(bd.items()))
                if only_lbl == "disconnect":
                    flap_title = f"Repeated disconnects ({only_cnt}x in 24h)"
                    flap_detail = f"Host disconnected and recovered {only_cnt} times in the last 24 hours."
                else:
                    flap_title = f"Service flapping: {only_lbl} ({only_cnt}x in 24h)"
                    flap_detail = f"Service {only_lbl} went down and recovered {only_cnt} times in the last 24 hours."
            else:
                bd_parts = [f"{lbl} ({cnt}x)" for lbl, cnt in sorted(bd.items(), key=lambda x: (-x[1], x[0]))]
                flap_title = f"Repeated instability ({flap_n}x in 24h): {', '.join(bd_parts)}"
                flap_detail = f"Host recovered from {flap_n} unexpected disconnect/service-down events in the last 24 hours."
            _append_risk({
                "risk_key": "flapping_instability",
                "risk_type": "flapping_instability",
                "workspace_tab": "services" if has_svc else "logs",
                "severity": "warning",
                "server_id": s.id,
                "hostname": s.hostname,
                "title": flap_title,
                "detail": flap_detail,
                "recommendation": "Inspect services or system logs in Host Workspace.",
            })

        ext = extras_map.get(s.id)
        if ext and ext.ssl_certs and not any(k.startswith("ssl_") for k in active_keys):
            try:
                certs = json.loads(ext.ssl_certs)
                if isinstance(certs, list):
                    for c in certs:
                        if not isinstance(c, dict):
                            continue
                        days = c.get("days_remaining") if c.get("days_remaining") is not None else c.get("days_left")
                        if days is not None and float(days) <= 14:
                            domain = c.get("domain") or c.get("cn") or c.get("path") or "SSL certificate"
                            d_int = int(float(days))
                            is_expired = d_int < 0
                            _append_risk({
                                "risk_key": f"ssl_expiring_soon:{domain}"[:160],
                                "risk_type": "ssl_expired" if is_expired else "ssl_expiring_soon",
                                "workspace_tab": "ssl",
                                "severity": "warning" if (is_expired or float(days) <= 7) else "info",
                                "server_id": s.id,
                                "hostname": s.hostname,
                                "title": f"SSL certificate expired: {domain} ({abs(d_int)}d ago)" if is_expired else f"SSL certificate expiring soon: {domain} ({d_int}d left)",
                                "detail": "Expired SSL certificates break HTTPS clients immediately." if is_expired else "Certificate expiration will break HTTPS clients if not renewed.",
                                "recommendation": "Renew certificate (e.g., certbot renew) immediately." if is_expired else "Renew certificate (e.g., certbot renew) before expiration.",
                            })
            except Exception:
                logger.debug("Failed to parse ssl_certs JSON for potential risks on server %s", s.id, exc_info=True)

    sev_rank = {"warning": 0, "info": 1}
    risks.sort(key=lambda r: (sev_rank.get(r["severity"], 9), (r["hostname"] or "").lower()))
    return {"ok": True, "risks": risks, "total": len(risks)}


def dismiss_early_warning_entry(
    db: Session,
    user: User,
    server_id: int,
    risk_key: str,
    hours: int = 24,
    reason: str | None = None,
) -> dict:
    """Snooze/dismiss an early warning for a specific server and risk key."""
    if not user.can_access_server(server_id):
        raise HTTPException(status_code=403, detail="Access denied for this server")
    srv = db.query(Server).filter(Server.id == server_id, Server.is_active == 1).first()
    if not srv:
        raise HTTPException(status_code=404, detail="Server not found")

    clean_key = (risk_key or "").strip()[:160]
    if not clean_key:
        raise HTTPException(status_code=400, detail="risk_key is required")

    ttl_hours = max(1, min(int(hours or 24), 168))
    now = utcnow()
    expires_at = now + timedelta(hours=ttl_hours)
    clean_reason = (reason or "").strip()[:255] or None

    existing = (
        db.query(EarlyWarningDismissal)
        .filter(
            EarlyWarningDismissal.server_id == server_id,
            EarlyWarningDismissal.risk_key == clean_key,
        )
        .first()
    )
    if existing:
        existing.dismissed_by = user.username
        existing.reason = clean_reason
        existing.dismissed_at = now
        existing.expires_at = expires_at
    else:
        db.add(EarlyWarningDismissal(
            server_id=server_id,
            risk_key=clean_key,
            dismissed_by=user.username,
            reason=clean_reason,
            dismissed_at=now,
            expires_at=expires_at,
        ))

    db.add(AuditLog(
        server_id=server_id,
        username=user.username,
        action="dismiss_early_warning",
        target=clean_key,
        result="success",
        meta=f"{srv.hostname}: early warning '{clean_key}' snoozed for {ttl_hours}h by {user.username}",
        created_at=now,
    ))
    db.query(OperatorMessage).filter(
        OperatorMessage.dedup_key == f"ew:{server_id}:{clean_key}"[:200],
        OperatorMessage.status != "resolved",
    ).update({"status": "dismissed"}, synchronize_session=False)
    db.commit()
    return {
        "ok": True,
        "message": f"Early warning snoozed for {ttl_hours}h",
        "expires_at": expires_at.isoformat() + "Z",
    }
