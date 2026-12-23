"""Scheduled Maintenance Windows evaluation service."""

from datetime import datetime, timedelta
from core.time_utils import utcnow
import json
from typing import Optional
from sqlalchemy import desc
from sqlalchemy.orm import Session

from models.misc import AuditLog, MaintenanceWindow
from models.server import Server


def _window_matches_server(w: MaintenanceWindow, srv: Server) -> bool:
    if w.scope_type == "all":
        return True
    if w.scope_type == "single":
        return w.server_id == srv.id
    if w.scope_type == "group":
        return bool(w.server_group and srv.group_name == w.server_group)
    if w.scope_type == "multi" and w.server_ids:
        try:
            ids = json.loads(w.server_ids)
            return srv.id in [int(x) for x in ids]
        except Exception:
            return False
    return False


def evaluate_maintenance_windows(db: Session, now: Optional[datetime] = None) -> None:
    """Evaluate active/scheduled maintenance windows and update window statuses."""
    now = now or utcnow()
    weekday_str = now.strftime("%a").lower()[:3]
    curr_hm = now.strftime("%H:%M")

    windows = (
        db.query(MaintenanceWindow)
        .filter(
            MaintenanceWindow.is_active == 1,
            MaintenanceWindow.status.in_(["scheduled", "active"]),
        )
        .all()
    )

    active_windows: list[MaintenanceWindow] = []
    for w in windows:
        if w.schedule_type == "once":
            if now < w.start_time:
                w.status = "scheduled"
            elif w.start_time <= now < w.end_time:
                w.status = "active"
                active_windows.append(w)
            else:
                w.status = "completed"
        elif w.schedule_type in ("daily", "weekly"):
            if now < w.start_time:
                w.status = "scheduled"
            elif w.end_time and now >= w.end_time:
                w.status = "completed"
            else:
                day_match = True
                t_start = w.repeat_time_start or "00:00"
                t_end = w.repeat_time_end or "23:59"
                is_overnight = t_start > t_end
                if w.schedule_type == "weekly" and w.repeat_days:
                    days = [d.strip().lower()[:3] for d in w.repeat_days.split(",") if d.strip()]
                    if is_overnight:
                        prev_weekday_str = (now - timedelta(days=1)).strftime("%a").lower()[:3]
                        day_match = (curr_hm >= t_start and weekday_str in days) or (curr_hm < t_end and prev_weekday_str in days)
                    else:
                        day_match = weekday_str in days
                time_match = (t_start <= curr_hm < t_end) if not is_overnight else (curr_hm >= t_start or curr_hm < t_end)
                if day_match and time_match:
                    w.status = "active"
                    active_windows.append(w)
                else:
                    w.status = "scheduled"

    servers = db.query(Server).filter(Server.is_active == 1).all()
    for srv in servers:
        matching_ws = [w for w in active_windows if _window_matches_server(w, srv)]
        if matching_ws:
            max_end = max((w.end_time for w in matching_ws if w.end_time is not None), default=None)
            lead_w = matching_ws[0]
            if not srv.is_maintenance:
                srv.is_maintenance = 1
                srv.maintenance_reason = f"Scheduled: {lead_w.title}"
                srv.maintenance_until = max_end
            elif (srv.maintenance_reason or "").startswith("Scheduled: "):
                if max_end and (srv.maintenance_until is None or max_end > srv.maintenance_until):
                    srv.maintenance_until = max_end
        elif srv.is_maintenance and (srv.maintenance_reason or "").startswith("Scheduled: "):
            srv.is_maintenance = 0
            srv.maintenance_reason = None
            srv.maintenance_until = None

    db.commit()


def get_active_servers_map(db: Session) -> dict[int, str]:
    """Return mapping of active server IDs to hostnames."""
    return {s.id: s.hostname for s in db.query(Server.id, Server.hostname).filter(Server.is_active == 1).all()}


def list_active_windows(db: Session, status_filter: Optional[str] = None) -> list[MaintenanceWindow]:
    """Return active maintenance windows ordered newest first."""
    q = db.query(MaintenanceWindow).filter(MaintenanceWindow.is_active == 1).order_by(desc(MaintenanceWindow.start_time))
    if status_filter and status_filter != "all":
        q = q.filter(MaintenanceWindow.status == status_filter)
    return q.all()


def get_window_by_id(db: Session, wid: int) -> Optional[MaintenanceWindow]:
    """Fetch a single maintenance window by ID."""
    return db.query(MaintenanceWindow).filter(MaintenanceWindow.id == wid).first()


def mutate_window_state(db: Session, win: MaintenanceWindow, action: str, username: str) -> str:
    """Apply complete, cancel, or delete mutation to a maintenance window and record audit."""
    title = win.title
    if action == "complete":
        win.status = "completed"
        audit_action = "maintenance_complete"
        msg = f"Maintenance window '{title}' completed"
    elif action == "cancel":
        win.status = "cancelled"
        win.is_active = 0
        audit_action = "maintenance_cancel"
        msg = f"Maintenance window '{title}' cancelled"
    else:
        db.delete(win)
        audit_action = "maintenance_delete"
        msg = f"Maintenance window '{title}' deleted"
    db.add(AuditLog(
        server_id=win.server_id,
        username=username,
        action=audit_action,
        target=title,
        result="success",
        created_at=utcnow(),
    ))
    db.commit()
    return msg


def create_maintenance_window_entry(
    db: Session,
    *,
    title: str,
    description: Optional[str],
    scope_type: str,
    server_id: Optional[int],
    server_ids_json: Optional[str],
    server_group: Optional[str],
    schedule_type: str,
    start_dt: datetime,
    end_dt: datetime,
    repeat_days: Optional[str],
    repeat_time_start: Optional[str],
    repeat_time_end: Optional[str],
    username: str,
) -> MaintenanceWindow:
    """Persist a new maintenance window, write audit log, and evaluate immediate status."""
    now = utcnow()
    initial_status = "active" if (schedule_type == "once" and start_dt <= now < end_dt) else "scheduled"
    win = MaintenanceWindow(
        title=title,
        description=description,
        scope_type=scope_type,
        server_id=server_id,
        server_ids=server_ids_json,
        server_group=server_group,
        schedule_type=schedule_type,
        start_time=start_dt,
        end_time=end_dt,
        repeat_days=repeat_days,
        repeat_time_start=repeat_time_start,
        repeat_time_end=repeat_time_end,
        is_active=1,
        status=initial_status,
        created_by=username,
    )
    db.add(win)
    db.add(AuditLog(
        server_id=server_id,
        username=username,
        action="maintenance_create",
        target=title,
        result="success",
        created_at=now,
    ))
    db.commit()
    evaluate_maintenance_windows(db, now)
    db.refresh(win)
    return win
