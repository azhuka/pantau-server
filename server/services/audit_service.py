"""Domain service for audit log filtering, command audit merging, and RBAC masking."""

from datetime import datetime
from typing import Any, Optional

from sqlalchemy import desc, func, or_
from sqlalchemy.orm import Session

from models.command import Command
from models.misc import AuditLog
from models.server import Server, Service
from models.user import User
from services.audit_formatters import (
    AUDIT_ACTION_LABELS,
    AUDIT_CATEGORIES,
    _ACTION_ALIASES,
    _compute_time_window,
    _normalize_status,
    _extract_command_target,
    _format_audit_action_and_target,
    _translate_legacy_result,
    _resolve_action_keys,
    _mask_master_admin,
)

def query_audit_entries_with_meta(
    db: Session,
    user_actor: User,
    q: str = "",
    action: str = "",
    user_filter: str = "",
    period: str = "24h",
    start_date: str = "",
    end_date: str = "",
    server_id: Optional[int] = None,
    status_filter: str = "",
    limit: int = 200,
) -> tuple[list[dict[str, Any]], int, bool]:
    """Query AuditLog + Command history with SQL push-down, RBAC isolation, and count metadata."""
    allowed_sids = user_actor.get_allowed_server_ids()
    if allowed_sids is not None and server_id is not None and server_id not in allowed_sids:
        return [], 0, False

    master_names: set[str] = set()
    if not user_actor.is_master_admin:
        master_names = {
            u.username for u in db.query(User).filter(User.role.in_(["master_admin", "master-admin"])).all()
        }
        if user_filter.strip().lower() in {m.lower() for m in master_names}:
            return [], 0, False

    cutoff_start, cutoff_end = _compute_time_window(period, start_date, end_date)
    server_map = {sid_val: hname for sid_val, hname in db.query(Server.id, Server.hostname).all()}
    svc_map = {svc_id: sname for svc_id, sname in db.query(Service.id, Service.service_name).all()}

    kw = q.strip().lower()
    matching_sids = [sid for sid, hname in server_map.items() if kw and kw in (hname or "").lower()]
    matches_action_label = bool(kw and any(kw in lbl.lower() for lbl in AUDIT_ACTION_LABELS.values()))
    push_kw_sql = bool(
        kw
        and kw not in ("system", "sistem")
        and not matches_action_label
        and (user_actor.is_master_admin or not any(kw in m.lower() for m in master_names))
    )

    # 1. AuditLog rows (exclude passive incident lifecycle events; those belong in Incidents, not Audit Trail)
    _EXCLUDED_INCIDENT_ACTIONS = (
        "incident_detected", "incident_resolved", "incident_escalated",
        "masalah_terdeteksi", "masalah_selesai", "masalah_pulih", "eskalasi_insiden",
    )
    log_q = db.query(AuditLog).filter(~AuditLog.action.in_(_EXCLUDED_INCIDENT_ACTIONS))
    if cutoff_start:
        log_q = log_q.filter(AuditLog.created_at >= cutoff_start)
    if cutoff_end:
        log_q = log_q.filter(AuditLog.created_at <= cutoff_end)
    if allowed_sids is not None:
        log_q = log_q.filter(AuditLog.server_id.in_(allowed_sids))
    if server_id is not None:
        log_q = log_q.filter(AuditLog.server_id == server_id)
    if user_filter.strip() and user_filter.strip().lower() not in ("system", "sistem"):
        log_q = log_q.filter(func.lower(AuditLog.username) == user_filter.strip().lower())
    if action.strip():
        matched_keys = _resolve_action_keys(action)
        plain_keys = [k.removeprefix("cmd:") for k in matched_keys]
        log_q = log_q.filter(AuditLog.action.in_(matched_keys | set(plain_keys)))
    if push_kw_sql:
        like_pat = f"%{kw}%"
        log_conds = [
            AuditLog.username.ilike(like_pat),
            AuditLog.action.ilike(like_pat),
            AuditLog.target.ilike(like_pat),
            AuditLog.result.ilike(like_pat),
            AuditLog.meta.ilike(like_pat),
        ]
        if matching_sids:
            log_conds.append(AuditLog.server_id.in_(matching_sids))
        log_q = log_q.filter(or_(*log_conds))

    fetch_cap = min(max(limit * 3, 400), 2000)
    audit_records = log_q.order_by(desc(AuditLog.created_at)).limit(fetch_cap).all()

    rows: list[dict[str, Any]] = []
    for r in audit_records:
        if (r.result or "").strip().lower() == "queued":
            continue
        srv_name = server_map.get(r.server_id) or ("Pantau Server" if not r.server_id else f"#{r.server_id}")
        raw_user = (r.username or "-").strip()
        norm_user = "System" if raw_user.lower() in ("sistem", "system") else raw_user
        act_label, clean_target = _format_audit_action_and_target(r.action, r.target, r.meta)
        rows.append({
            "id": f"log-{r.id}",
            "_ts": r.created_at or datetime.min,
            "created_at": r.created_at.strftime("%Y-%m-%d %H:%M:%S") if r.created_at else "-",
            "username": norm_user,
            "server_id": r.server_id,
            "server_name": srv_name,
            "action": r.action or "-",
            "action_label": act_label,
            "target": clean_target,
            "result": _normalize_status(r.result, action=r.action),
            "result_detail": _translate_legacy_result(r.result),
            "kind": "log",
            "meta": r.meta,
        })

    # 2. Remote Command execution rows
    cmd_q = db.query(Command)
    if cutoff_start:
        cmd_q = cmd_q.filter(Command.created_at >= cutoff_start)
    if cutoff_end:
        cmd_q = cmd_q.filter(Command.created_at <= cutoff_end)
    if allowed_sids is not None:
        cmd_q = cmd_q.filter(Command.server_id.in_(allowed_sids))
    if server_id is not None:
        cmd_q = cmd_q.filter(Command.server_id == server_id)
    if user_filter.strip() and user_filter.strip().lower() not in ("system", "sistem"):
        cmd_q = cmd_q.filter(func.lower(Command.issued_by) == user_filter.strip().lower())
    if action.strip():
        matched_keys = _resolve_action_keys(action)
        plain_keys = [k.removeprefix("cmd:") for k in matched_keys]
        cmd_q = cmd_q.filter(Command.action.in_(matched_keys | set(plain_keys)))
    if status_filter.strip():
        st_up = status_filter.strip().upper()
        cmd_status_map = {
            "SUCCESS": ("executed", "success"),
            "FAILED": ("failed", "canceled", "cancelled", "error"),
            "EXECUTING": ("executing",),
            "PENDING": ("pending", "queued"),
        }
        if st_up in cmd_status_map:
            cmd_q = cmd_q.filter(func.lower(Command.status).in_(cmd_status_map[st_up]))
    if push_kw_sql:
        like_pat = f"%{kw}%"
        cmd_conds = [
            Command.issued_by.ilike(like_pat),
            Command.action.ilike(like_pat),
            Command.params.ilike(like_pat),
            Command.result.ilike(like_pat),
        ]
        if matching_sids:
            cmd_conds.append(Command.server_id.in_(matching_sids))
        cmd_q = cmd_q.filter(or_(*cmd_conds))

    cmd_records = cmd_q.order_by(desc(Command.created_at)).limit(fetch_cap).all()
    for c in cmd_records:
        key = f"cmd:{c.action}"
        srv_name = server_map.get(c.server_id) or f"#{c.server_id}"
        res_text = _translate_legacy_result(c.result) if (c.result or "").strip() else ""
        if len(res_text) > 160:
            res_text = res_text[:160] + "..."
        raw_user = (c.issued_by or "-").strip()
        norm_user = "System" if raw_user.lower() in ("sistem", "system") else raw_user
        rows.append({
            "id": f"cmd-{c.id}",
            "_ts": c.created_at or datetime.min,
            "created_at": c.created_at.strftime("%Y-%m-%d %H:%M:%S") if c.created_at else "-",
            "username": norm_user,
            "server_id": c.server_id,
            "server_name": srv_name,
            "action": key,
            "action_label": AUDIT_ACTION_LABELS.get(key, AUDIT_ACTION_LABELS.get(c.action, c.action or "-")),
            "target": _extract_command_target(c, svc_map),
            "result": _normalize_status(c.result, c.status),
            "result_detail": res_text or (c.status or "SUCCESS").upper(),
            "kind": "cmd",
            "meta": None,
        })

    if not user_actor.is_master_admin and master_names:
        _mask_master_admin(rows, master_names)

    if user_filter.strip():
        u_low = user_filter.strip().lower()
        rows = [r for r in rows if r["username"].lower() == u_low]

    if action.strip():
        matched_keys = _resolve_action_keys(action)
        rows = [
            r for r in rows
            if r["action"] in matched_keys or r["action"].removeprefix("cmd:") in matched_keys
        ]

    if status_filter.strip():
        st_up = status_filter.strip().upper()
        rows = [r for r in rows if r["result"] == st_up]

    if kw:
        rows = [
            r for r in rows
            if kw in f"{r['username']} {r['server_name']} {r['action']} {r['action_label']} {r['target']} {r['result_detail']} {r['meta'] or ''}".lower()
        ]

    rows.sort(key=lambda x: x["_ts"], reverse=True)
    for r in rows:
        r.pop("_ts", None)

    total_count = len(rows)
    truncated = total_count > limit or len(audit_records) >= fetch_cap or len(cmd_records) >= fetch_cap
    return rows[:limit], total_count, truncated


def query_audit_entries(
    db: Session,
    user_actor: User,
    q: str = "",
    action: str = "",
    user_filter: str = "",
    period: str = "24h",
    start_date: str = "",
    end_date: str = "",
    server_id: Optional[int] = None,
    status_filter: str = "",
    limit: int = 200,
) -> list[dict[str, Any]]:
    """Backward-compatible list wrapper returning audit rows."""
    rows, _, _ = query_audit_entries_with_meta(
        db=db,
        user_actor=user_actor,
        q=q,
        action=action,
        user_filter=user_filter,
        period=period,
        start_date=start_date,
        end_date=end_date,
        server_id=server_id,
        status_filter=status_filter,
        limit=limit,
    )
    return rows


def get_audit_metadata(db: Session, user_actor: User) -> dict[str, Any]:
    """Return available users (Zero-Knowledge safe), accessible servers, and action categories."""
    if user_actor.is_master_admin:
        users = [u.username for u in db.query(User).order_by(User.username.asc()).all()]
    else:
        users = [
            u.username
            for u in db.query(User).filter(~User.role.in_(["master_admin", "master-admin"])).order_by(User.username.asc()).all()
        ]
    if "System" not in users:
        users.append("System")

    allowed_sids = user_actor.get_allowed_server_ids()
    srv_q = db.query(Server).filter(Server.is_active == 1).order_by(Server.hostname.asc())
    if allowed_sids is not None:
        srv_q = srv_q.filter(Server.id.in_(allowed_sids))
    servers = [{"id": s.id, "hostname": s.hostname, "group_name": s.group_name or ""} for s in srv_q.all()]

    categories = [
        {
            "id": cat["id"],
            "name": cat["name"],
            "actions": [{"key": k, "label": lbl} for k, lbl in cat["actions"]],
        }
        for cat in AUDIT_CATEGORIES
    ]
    return {"users": users, "servers": servers, "categories": categories}
