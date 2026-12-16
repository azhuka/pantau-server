"""Domain service for agent command dispatch, OTA auto-heal, and interactive log/APT task RPC."""

import hashlib
import json
import logging
import os
import re
from datetime import datetime, timedelta
from core.time_utils import utcnow, is_agent_online
from fastapi import HTTPException
from sqlalchemy import desc, text
from sqlalchemy.orm import Session
from models.command import Command, LogRequest
from models.misc import AuditLog
from models.problem import ServerProblem
from models.server import Server, ServerExtras

logger = logging.getLogger("pantau.agent_dispatch")
from models.user import User

VALID_UNIT_RE = re.compile(r"^[A-Za-z0-9_.:@-]{1,100}$")
_AGENT_FILE_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "agent", "agent_pantau.py"))
_APT_UNITS = {"APT_UPDATE", "APT_UPGRADE", "APT_UPGRADE_INTERACT", "APT_DIST_UPGRADE", "APT_FIX", "PKG_UPGRADE", "PKG_CLEAN"}
_SHELL_UNIT = "SHELL"
_INTERACTIVE_UNITS = _APT_UNITS | {_SHELL_UNIT}
_CLEAN_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def get_latest_agent_meta() -> tuple[str, str, str]:
    """Read local agent_pantau.py version, SHA-256 checksum, and source code."""
    if not os.path.isfile(_AGENT_FILE_PATH):
        return "", "", ""
    with open(_AGENT_FILE_PATH, "r", encoding="utf-8") as f:
        code = f.read()
    m = re.search(r'^AGENT_VERSION\s*=\s*"([^"]+)"', code, re.M)
    ver = m.group(1) if m else ""
    sha = hashlib.sha256(code.encode("utf-8")).hexdigest()
    return ver, sha, code


def _ver_tuple(v: str) -> tuple[int, ...]:
    try:
        return tuple(int(x) for x in str(v or "").strip().lstrip("v").split(".") if x.isdigit())
    except Exception:
        return (0,)


def _clean_stream_output(raw: str, max_chars: int = 120000, max_lines: int = 1500) -> str:
    lines = (raw or "").splitlines()
    if len(lines) > max_lines:
        lines = lines[-max_lines:]
    out = "\n".join(lines)
    return out[-max_chars:] if len(out) > max_chars else out


def get_pending_commands_payload(db: Session, server: Server) -> dict:
    """Auto-heal stale OTA tasks, queue OTA if needed, and return pending commands."""
    now = utcnow()
    stale_ota_cutoff = now - timedelta(minutes=2)
    needs_commit = False

    # Check with a lock-free SELECT first so normal polls avoid InnoDB gap locks on UPDATE.
    stale_ids = [
        r[0]
        for r in db.query(Command.id).filter(
            Command.server_id == server.id,
            Command.action == "update_agent",
            Command.status == "executing",
            Command.created_at < stale_ota_cutoff,
        ).all()
    ]
    if stale_ids:
        db.query(Command).filter(Command.id.in_(stale_ids)).update(
            {"status": "failed", "result": "OTA timeout (>2m)"},
            synchronize_session=False,
        )
        needs_commit = True

    latest_ver, sha256, _ = get_latest_agent_meta()
    if latest_ver and sha256:
        extras = db.query(ServerExtras).filter(ServerExtras.server_id == server.id).first()
        cur_ver = extras.agent_version if extras else None
        if cur_ver and _ver_tuple(cur_ver) < _ver_tuple(latest_ver):
            active_ota = db.query(Command.id).filter(
                Command.server_id == server.id,
                Command.action == "update_agent",
                Command.status.in_(["pending", "executing"]),
            ).first()
            if not active_ota:
                db.add(Command(
                    server_id=server.id,
                    action="update_agent",
                    params=json.dumps({"version": latest_ver, "sha256": sha256}),
                    status="pending",
                    issued_by="System",
                    created_at=now,
                ))
                needs_commit = True

    if needs_commit:
        try:
            db.commit()
        except Exception:
            db.rollback()

    pending = (
        db.query(Command)
        .filter(Command.server_id == server.id, Command.status == "pending")
        .order_by(Command.id.asc())
        .all()
    )
    result = []
    for c in pending:
        params_obj = None
        if c.params:
            try:
                params_obj = json.loads(c.params)
            except Exception:
                params_obj = c.params
        result.append({"id": c.id, "action": c.action, "params": params_obj, "issued_by": c.issued_by})
    return {"ok": True, "commands": result}


def update_command_status_entry(db: Session, server: Server, cmd_id: int, raw_status: str) -> dict:
    cmd = db.query(Command).filter(Command.id == cmd_id, Command.server_id == server.id).first()
    if not cmd:
        raise HTTPException(status_code=404, detail="Command not found")
    st = str(raw_status or "executing").strip().lower()
    cmd.status = "success" if st == "executed" else (st if st in ("pending", "executing", "success", "failed") else "executing")
    db.commit()
    return {"ok": True}


def save_command_result_entry(db: Session, server: Server, cmd_id: int, body: dict) -> dict:
    cmd = db.query(Command).filter(Command.id == cmd_id, Command.server_id == server.id).first()
    if not cmd:
        raise HTTPException(status_code=404, detail="Command not found")
    cmd.status = "success" if body.get("status") in ("success", "executed") else "failed"
    cmd.result = json.dumps(body.get("result", "")) if isinstance(body.get("result"), (dict, list)) else str(body.get("result", ""))
    cmd.executed_at = utcnow()
    if isinstance(body.get("firewall"), dict):
        extras = db.query(ServerExtras).filter(ServerExtras.server_id == server.id).first()
        if extras:
            extras.firewall = json.dumps(body["firewall"], ensure_ascii=False)
            extras.updated_at = cmd.executed_at
    db.commit()
    return {"ok": True}


def get_pending_logs_payload(db: Session, server: Server) -> dict:
    pending = (
        db.query(LogRequest)
        .filter(LogRequest.server_id == server.id, LogRequest.status == "pending")
        .order_by(LogRequest.id.asc())
        .all()
    )
    return {
        "ok": True,
        "requests": [{"id": req.id, "unit": req.unit, "lines": req.lines, "detail": req.detail} for req in pending],
    }


def update_log_status_entry(db: Session, server: Server, req_id: int, status_val: str) -> dict:
    req = db.query(LogRequest).filter(LogRequest.id == req_id, LogRequest.server_id == server.id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Log request not found")
    req.status = status_val
    db.commit()
    return {"ok": True}


def append_log_progress_entry(db: Session, server: Server, req_id: int, body: dict) -> dict:
    chunk = body.get("chunk")
    if chunk is None:
        raise HTTPException(status_code=400, detail="chunk is required")
    req = db.query(LogRequest).filter(LogRequest.id == req_id, LogRequest.server_id == server.id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Log request not found")
    if req.status != "executing":
        return {"ok": True, "ignored": True}

    new_result = str(chunk) if body.get("replace") else (req.result or "") + str(chunk)
    req.result = _clean_stream_output(new_result)
    req.updated_at = utcnow()
    db.commit()
    return {"ok": True}


def send_log_input_entry(db: Session, user: User, req_id: int, body: dict) -> dict:
    req = db.query(LogRequest).filter(LogRequest.id == req_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Log request not found")
    if not user.can_access_server(req.server_id):
        raise HTTPException(status_code=403, detail="Access denied for this server")
    if req.unit == _SHELL_UNIT:
        if not (user.is_master_admin or user.has_perm("can_terminal")):
            raise HTTPException(status_code=403, detail="Access denied: terminal permission required")
        srv = db.query(Server).filter(Server.id == req.server_id, Server.is_active == 1).first()
        if not srv or getattr(srv, "allow_web_terminal", 1) == 0:
            raise HTTPException(status_code=403, detail="Web Terminal is disabled for this server")
        from core.security import is_terminal_unlocked
        if not is_terminal_unlocked(user.id, req.server_id):
            raise HTTPException(status_code=423, detail="Web Terminal is locked. Unlock with your password to continue.")
    if req.unit in _APT_UNITS and not (user.is_master_admin or user.has_perm("can_apt")):
        raise HTTPException(status_code=403, detail="Access denied: APT permission required")
    if req.status != "executing" or req.unit not in _INTERACTIVE_UNITS:
        raise HTTPException(status_code=409, detail="Process is not currently executing")

    raw = body.get("data")
    if not isinstance(raw, str):
        raise HTTPException(status_code=400, detail="data must be a string")

    if req.unit == _SHELL_UNIT:
        raw = "".join(ch for ch in raw if ch != "\x00" and not "\x80" <= ch <= "\x9f")[-4096:]
        if not raw:
            return {"ok": True}
        res = db.execute(
            text(
                "UPDATE log_requests SET input_queue = CONCAT(COALESCE(input_queue, ''), :chunk) "
                "WHERE id = :rid AND CHAR_LENGTH(COALESCE(input_queue, '')) + CHAR_LENGTH(:chunk) <= 4096"
            ),
            {"chunk": raw, "rid": req_id},
        )
        if res.rowcount == 0:
            raise HTTPException(status_code=429, detail="Terminal input buffer full")
    else:
        cleaned = _CLEAN_CTRL_RE.sub("", raw.replace("\r", "")).replace("\n", "").replace("\t", " ")[:200].strip()
        req.input_data = (cleaned + "\n") if cleaned else "\n"
    req.input_at = utcnow()
    req.updated_at = req.input_at
    db.commit()
    return {"ok": True}


def pop_log_input_payload(db: Session, server: Server, req_id: int) -> dict:
    req = db.query(LogRequest).filter(LogRequest.id == req_id, LogRequest.server_id == server.id).first()
    if not req or req.status != "executing":
        return {"data": None}

    if req.unit == _SHELL_UNIT:
        row = db.execute(text("SELECT input_queue FROM log_requests WHERE id=:rid FOR UPDATE"), {"rid": req_id}).first()
        data = row[0] if row and row[0] else None
        if data:
            db.execute(text("UPDATE log_requests SET input_queue=NULL, input_at=NULL WHERE id=:rid"), {"rid": req_id})
            db.commit()
        return {"data": data}

    if not req.input_data:
        return {"data": None}
    data = req.input_data
    req.input_data = None
    req.input_at = None
    db.commit()
    return {"data": data}


def _sync_apt_state_from_result(db: Session, server: Server, raw_result: str) -> None:
    if not raw_result or not isinstance(raw_result, str) or not raw_result.lstrip().startswith("{"):
        return
    try:
        parsed = json.loads(raw_result)
    except Exception:
        logger.debug("Failed to parse APT JSON result for server_id=%s", server.id, exc_info=True)
        return
    apt_data = parsed.get("apt")
    if not isinstance(apt_data, dict):
        return

    now = utcnow()
    extras = db.query(ServerExtras).filter(ServerExtras.server_id == server.id).first()
    if not extras:
        extras = ServerExtras(server_id=server.id)
        db.add(extras)
    upg_cnt = int(apt_data.get("upgradable") or 0)
    extras.apt_upgradable = upg_cnt
    if "packages" in apt_data:
        extras.apt_packages = json.dumps(apt_data["packages"])
    extras.apt_last_update = now

    active_probs = (
        db.query(ServerProblem)
        .filter(
            ServerProblem.server_id == server.id,
            ServerProblem.key.in_(["pkg_updates", "apt_updates"]),
            ServerProblem.resolved_at.is_(None),
        )
        .all()
    )
    if upg_cnt <= 0:
        for p in active_probs:
            p.resolved_at = now
            p.updated_at = now
    elif getattr(server, "is_isolated_net", 0) != 1:
        msg = f"{upg_cnt} OS package(s) available for upgrade"
        if active_probs:
            for p in active_probs:
                p.message = msg
                p.updated_at = now
                p.last_active_at = now
        else:
            db.add(ServerProblem(
                server_id=server.id,
                key="pkg_updates",
                severity="info",
                message=msg,
                started_at=now,
                updated_at=now,
                last_active_at=now,
            ))


def save_log_result_entry(db: Session, server: Server, req_id: int, body: dict) -> dict:
    req = db.query(LogRequest).filter(LogRequest.id == req_id, LogRequest.server_id == server.id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Log request not found")

    req.status = "success" if body.get("status") == "success" else "failed"
    req.result = body.get("result", "")
    req.updated_at = utcnow()
    if req.unit in _APT_UNITS and req.status == "success":
        _sync_apt_state_from_result(db, server, req.result)
        if req.unit in ("APT_UPGRADE", "APT_UPGRADE_INTERACT", "APT_DIST_UPGRADE", "PKG_UPGRADE"):
            recent_pkg_req = (
                db.query(LogRequest)
                .filter(LogRequest.server_id == server.id, LogRequest.unit == "PKG_LIST", LogRequest.status == "pending")
                .first()
            )
            if not recent_pkg_req:
                db.add(LogRequest(server_id=server.id, unit="PKG_LIST", status="pending"))
    elif req.unit == "PKG_LIST" and req.status == "success":
        raw_res = (req.result or "").strip()
        if raw_res.startswith("[") and raw_res.endswith("]"):
            extras = db.query(ServerExtras).filter(ServerExtras.server_id == server.id).first()
            if not extras:
                extras = ServerExtras(server_id=server.id)
                db.add(extras)
            extras.installed_packages = raw_res
    db.commit()
    return {"ok": True}


def create_log_request_entry(db: Session, user: User, body: dict) -> dict:
    try:
        sid = int(body.get("server_id"))
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Invalid server_id")

    unit = str(body.get("unit") or "").strip()[:100]
    detail = str(body.get("detail") or "").strip()[:128] or None
    try:
        lines = max(10, min(int(body.get("lines") or 200), 2000))
    except (TypeError, ValueError):
        lines = 200

    if not VALID_UNIT_RE.match(unit):
        raise HTTPException(status_code=400, detail="Invalid unit name")
    if detail and not VALID_UNIT_RE.match(detail):
        raise HTTPException(status_code=400, detail="Invalid detail parameter")
    if not user.can_access_server(sid):
        raise HTTPException(status_code=403, detail="Access denied for this asset")

    is_apt = unit in _APT_UNITS
    is_shell = unit.upper() == _SHELL_UNIT
    if is_shell:
        if not (user.is_master_admin or user.has_perm("can_terminal")):
            raise HTTPException(status_code=403, detail="Permission can_terminal is required for interactive shell")
    elif is_apt or unit == "PKG_CLEAR_CACHE":
        if not (user.is_master_admin or user.has_perm("can_apt")):
            raise HTTPException(status_code=403, detail="Permission can_apt is required for OS package operations")
    elif unit in ("PKG_LIST", "PKG_LOGS"):
        if not (user.is_master_admin or user.is_viewer or user.has_perm("can_apt") or user.has_perm("can_audit") or user.has_perm("can_services")):
            raise HTTPException(status_code=403, detail="Permission can_apt, can_audit, or can_services is required")
    elif not (user.is_master_admin or user.is_viewer or user.has_perm("can_audit") or user.has_perm("can_services")):
        raise HTTPException(status_code=403, detail="Permission can_audit or can_services is required")

    server = db.query(Server).filter(Server.id == sid, Server.is_active == 1).first()
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")
    if is_shell:
        if getattr(server, "allow_web_terminal", 1) == 0:
            raise HTTPException(status_code=403, detail="Web Terminal is disabled for this server")
        from core.security import is_terminal_unlocked
        if not is_terminal_unlocked(user.id, sid):
            raise HTTPException(status_code=423, detail="Web Terminal is locked. Unlock with your password to continue.")

    now = utcnow()
    if not is_agent_online(server.last_seen, now):
        raise HTTPException(status_code=409, detail="Host is offline; cannot run task")

    db.query(LogRequest).filter(
        LogRequest.server_id == sid, LogRequest.status == "pending", LogRequest.created_at < now - timedelta(minutes=2),
    ).update({"status": "failed", "result": "[timeout]"}, synchronize_session=False)
    db.query(LogRequest).filter(
        LogRequest.server_id == sid, LogRequest.status == "executing", ~LogRequest.unit.in_(list(_APT_UNITS)), LogRequest.created_at < now - timedelta(minutes=2),
    ).update({"status": "failed", "result": "[timeout]"}, synchronize_session=False)
    db.query(LogRequest).filter(
        LogRequest.server_id == sid, LogRequest.status == "executing", LogRequest.unit.in_(list(_APT_UNITS)), LogRequest.created_at < now - timedelta(minutes=25),
    ).update({"status": "failed", "result": "[timeout]"}, synchronize_session=False)

    if is_apt:
        busy = (
            db.query(LogRequest)
            .filter(LogRequest.server_id == sid, LogRequest.unit.in_(list(_APT_UNITS)), LogRequest.status.in_(["pending", "executing"]))
            .first()
        )
        if busy:
            raise HTTPException(status_code=409, detail="Another package operation is already running on this host")

    logreq = LogRequest(server_id=sid, unit=unit, lines=lines, detail=detail, status="pending")
    db.add(logreq)

    if is_shell:
        db.add(AuditLog(
            server_id=sid,
            username=user.username,
            action="terminal_shell_request",
            target=server.hostname,
            details="Interactive shell request queued",
        ))
    elif is_apt or unit == "PKG_CLEAR_CACHE":
        action_map = {
            "APT_UPDATE": "apt_update",
            "APT_UPGRADE": "apt_upgrade",
            "APT_UPGRADE_INTERACT": "apt_upgrade_interact",
            "APT_DIST_UPGRADE": "apt_upgrade",
            "PKG_UPGRADE": "apt_pkg_upgrade",
            "APT_FIX": "apt_upgrade",
            "PKG_CLEAN": "apt_update",
            "PKG_CLEAR_CACHE": "apt_clean",
        }
        db.add(AuditLog(
            server_id=sid,
            username=user.username,
            action=action_map.get(unit, "apt_update"),
            target=detail or server.hostname,
            result="success",
            meta=f"Triggered {unit}" + (f" ({detail})" if detail else ""),
            created_at=now,
        ))

    db.flush()

    old_done = (
        db.query(LogRequest)
        .filter(LogRequest.server_id == sid, LogRequest.status.in_(["success", "failed"]))
        .order_by(desc(LogRequest.id))
        .offset(100)
        .all()
    )
    for row in old_done:
        db.delete(row)
    db.commit()
    db.refresh(logreq)

    return {"ok": True, "id": logreq.id, "unit": logreq.unit, "detail": logreq.detail}


def get_active_apt_task_payload(db: Session, user: User, sid: int) -> dict:
    if not user.can_access_server(sid):
        raise HTTPException(status_code=403, detail="Access denied for this asset")
    if not (user.is_master_admin or user.has_perm("can_apt")):
        raise HTTPException(status_code=403, detail="Permission can_apt is required")
    active = (
        db.query(LogRequest)
        .filter(LogRequest.server_id == sid, LogRequest.unit.in_(list(_APT_UNITS)), LogRequest.status.in_(["pending", "executing"]))
        .order_by(desc(LogRequest.id))
        .first()
    )
    if not active:
        return {"active": None}
    return {
        "active": {
            "id": active.id,
            "unit": active.unit,
            "detail": active.detail,
            "status": active.status,
            "created_at": active.created_at.isoformat() if active.created_at else None,
        }
    }


def poll_log_request_payload(db: Session, user: User, rid: int) -> dict:
    logreq = db.query(LogRequest).filter(LogRequest.id == rid).first()
    if not logreq:
        raise HTTPException(status_code=404, detail="Log request not found")
    if not user.can_access_server(logreq.server_id):
        raise HTTPException(status_code=403, detail="Access denied for this asset")
    if logreq.unit == _SHELL_UNIT:
        has_perm = user.is_master_admin or user.has_perm("can_terminal")
    else:
        has_perm = (
            user.is_master_admin
            or (logreq.unit in _APT_UNITS and user.has_perm("can_apt"))
            or (logreq.unit not in _APT_UNITS and user.is_viewer)
            or user.has_perm("can_audit")
            or user.has_perm("can_services")
        )
    if not has_perm:
        raise HTTPException(status_code=403, detail="Permission required")
    return {
        "ok": True,
        "id": logreq.id,
        "unit": logreq.unit,
        "detail": logreq.detail,
        "status": logreq.status,
        "result": logreq.result,
        "created_at": logreq.created_at.isoformat() if logreq.created_at else None,
        "updated_at": logreq.updated_at.isoformat() if logreq.updated_at else None,
    }
