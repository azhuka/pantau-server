"""Scheduled Maintenance Windows API router."""

from datetime import datetime
from core.time_utils import utcnow, naive_utc
import json
import logging
from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, status
from sqlalchemy import desc
from sqlalchemy.orm import Session

from core.database import get_db
from models.misc import MaintenanceWindow
from models.user import User
from routers.auth import get_current_user

logger = logging.getLogger("pantau.maintenance")
from services.maintenance_service import (
    create_maintenance_window_entry,
    evaluate_maintenance_windows,
    get_active_servers_map,
    get_window_by_id,
    list_active_windows,
    mutate_window_state,
)

router = APIRouter(tags=["Maintenance Windows"])


def _require_maint_perm(user: User) -> None:
    if not (user.is_master_admin or user.has_perm("can_manage_servers") or user.has_perm("can_server_control")):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Server management permission is required",
        )


def _window_server_ids(win: MaintenanceWindow) -> list[int]:
    if win.server_ids:
        try:
            return [int(x) for x in json.loads(win.server_ids)]
        except Exception:
            logger.debug("Invalid maintenance window server_ids JSON for id=%s", getattr(win, "id", None), exc_info=True)
            return []
    if win.server_id:
        return [win.server_id]
    return []


def _user_can_access_window(user: User, win: MaintenanceWindow) -> bool:
    if user.get_allowed_server_ids() is None:
        return True
    if win.scope_type in ("all", "group"):
        return False
    sids = _window_server_ids(win)
    return bool(sids) and all(user.can_access_server(sid) for sid in sids)


def _assert_window_access(user: User, win: MaintenanceWindow) -> None:
    if not _user_can_access_window(user, win):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied for this maintenance window",
        )


def _win_to_dict(w: MaintenanceWindow, servers_map: dict[int, str], mask_usernames: set[str] | None = None) -> dict:
    sids = _window_server_ids(w)

    target_label = "All Assets"
    if w.scope_type == "single" and w.server_id:
        target_label = servers_map.get(w.server_id, f"Host #{w.server_id}")
    elif w.scope_type == "group" and w.server_group:
        target_label = f"Group: {w.server_group}"
    elif w.scope_type == "multi" and sids:
        names = [servers_map.get(sid, f"#{sid}") for sid in sids[:3]]
        target_label = ", ".join(names) + (f" (+{len(sids) - 3})" if len(sids) > 3 else "")

    return {
        "id": w.id,
        "title": w.title,
        "description": w.description,
        "scope_type": w.scope_type,
        "server_id": w.server_id,
        "server_ids": sids,
        "server_group": w.server_group,
        "target_label": target_label,
        "schedule_type": w.schedule_type,
        "start_time": w.start_time.isoformat() if w.start_time else None,
        "end_time": w.end_time.isoformat() if w.end_time else None,
        "repeat_days": w.repeat_days,
        "repeat_time_start": w.repeat_time_start,
        "repeat_time_end": w.repeat_time_end,
        "status": w.status,
        "is_active": bool(w.is_active),
        "created_by": "System" if (mask_usernames and w.created_by and w.created_by.strip().lower() in mask_usernames) else w.created_by,
        "created_at": w.created_at.isoformat() if w.created_at else None,
    }


@router.get("/api/maintenance-windows")
def list_maintenance_windows(
    status_filter: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    evaluate_maintenance_windows(db)
    windows = [w for w in list_active_windows(db, status_filter) if _user_can_access_window(user, w)]
    servers_map = get_active_servers_map(db)
    mask_names: set[str] | None = None
    if not user.is_master_admin:
        from models.user import User as UserModel
        masters = db.query(UserModel.username).filter(UserModel.role.in_(["master_admin", "master-admin"])).all()
        mask_names = {m[0].strip().lower() for m in masters if m[0]}
    return {
        "windows": [_win_to_dict(w, servers_map, mask_usernames=mask_names) for w in windows],
        "summary": {
            "active": sum(1 for w in windows if w.status == "active"),
            "scheduled": sum(1 for w in windows if w.status == "scheduled"),
            "completed": sum(1 for w in windows if w.status == "completed"),
        },
    }


@router.post("/api/maintenance-windows")
def create_maintenance_window(
    body: dict = Body(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_maint_perm(user)
    title = str(body.get("title") or "").strip()[:150]
    if not title:
        raise HTTPException(status_code=400, detail="Maintenance window title is required")

    try:
        start_dt = naive_utc(datetime.fromisoformat(str(body.get("start_time") or "").replace("Z", "+00:00")))
        end_dt = naive_utc(datetime.fromisoformat(str(body.get("end_time") or "").replace("Z", "+00:00")))
    except Exception:
        raise HTTPException(status_code=400, detail="Valid start_time and end_time (ISO-8601) are required")

    if end_dt <= start_dt:
        raise HTTPException(status_code=400, detail="End time must be after start time")

    scope_type = str(body.get("scope_type") or "single").lower()
    if scope_type not in ("single", "multi", "group", "all"):
        raise HTTPException(status_code=400, detail="Invalid scope_type")

    schedule_type = str(body.get("schedule_type") or "once").lower()
    if schedule_type not in ("once", "daily", "weekly"):
        raise HTTPException(status_code=400, detail="Invalid schedule_type")

    try:
        sid = int(body["server_id"]) if scope_type == "single" and body.get("server_id") else None
        sids_list = [int(x) for x in (body.get("server_ids") or [])] if scope_type == "multi" else []
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="server_id and server_ids must be valid integers")
    sids_json = json.dumps(sids_list) if scope_type == "multi" else None
    sgroup = str(body.get("server_group") or "").strip()[:64] if scope_type == "group" else None

    if user.get_allowed_server_ids() is not None:
        if scope_type in ("all", "group"):
            raise HTTPException(status_code=403, detail="Scoped operators cannot create global or group maintenance windows")
        if scope_type == "single" and (not sid or not user.can_access_server(sid)):
            raise HTTPException(status_code=403, detail="Access denied for selected asset")
        if scope_type == "multi" and (not sids_list or not all(user.can_access_server(x) for x in sids_list)):
            raise HTTPException(status_code=403, detail="Access denied for one or more selected assets")

    win = create_maintenance_window_entry(
        db,
        title=title,
        description=str(body.get("description") or "").strip() or None,
        scope_type=scope_type,
        server_id=sid,
        server_ids_json=sids_json,
        server_group=sgroup,
        schedule_type=schedule_type,
        start_dt=start_dt,
        end_dt=end_dt,
        repeat_days=str(body.get("repeat_days") or "").strip()[:50] or None,
        repeat_time_start=str(body.get("repeat_time_start") or "").strip()[:10] or None,
        repeat_time_end=str(body.get("repeat_time_end") or "").strip()[:10] or None,
        username=user.username,
    )
    servers_map = get_active_servers_map(db)
    return {"ok": True, "window": _win_to_dict(win, servers_map), "message": f"Maintenance window '{title}' created"}


def _apply_window_action(db: Session, wid: int, action: str, user: User) -> dict:
    _require_maint_perm(user)
    win = get_window_by_id(db, wid)
    if not win:
        raise HTTPException(status_code=404, detail="Maintenance window not found")
    _assert_window_access(user, win)
    return {"ok": True, "message": mutate_window_state(db, win, action, user.username)}


@router.post("/api/maintenance-windows/{wid}/complete")
def complete_maintenance_window(wid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _apply_window_action(db, wid, "complete", user)


@router.post("/api/maintenance-windows/{wid}/cancel")
def cancel_maintenance_window(wid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _apply_window_action(db, wid, "cancel", user)


@router.delete("/api/maintenance-windows/{wid}")
def delete_maintenance_window(wid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _apply_window_action(db, wid, "delete", user)
