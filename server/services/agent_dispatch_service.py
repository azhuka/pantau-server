"""Domain service for agent command dispatch, OTA auto-heal, and interactive log/APT task RPC."""

import asyncio
import base64
import hashlib
import json
import logging
import os
import re
import time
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
_GO_AGENT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "agent-go"))
_GO_CONFIG_FILE = os.path.join(_GO_AGENT_DIR, "internal", "config", "config.go")
_GO_BINARY_CACHE: dict[str, tuple[float, int, str, str]] = {}
_APT_UNITS = {"APT_UPDATE", "APT_UPGRADE", "APT_UPGRADE_INTERACT", "APT_DIST_UPGRADE", "APT_FIX", "PKG_UPGRADE", "PKG_CLEAN"}
_SHELL_UNIT = "SHELL"
_INTERACTIVE_UNITS = _APT_UNITS | {_SHELL_UNIT}
_CLEAN_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_V056_RESCUE_COOLDOWN: dict[int, float] = {}
_V056_AGENT_BIN = "/opt/pantau/agent/pantau-agent"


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


def _in_per_host_ota_cooldown(db: Session, server_id: int, target_sha256: str, now: datetime) -> bool:
    """Prevent per-host OTA storms for the same binary hash without blocking other hosts or new releases."""
    last_ota = (
        db.query(Command)
        .filter(
            Command.server_id == server_id,
            Command.action == "update_agent",
            Command.status.in_(["success", "failed"]),
        )
        .order_by(Command.id.desc())
        .first()
    )
    if not last_ota:
        return False
    try:
        last_sha = json.loads(last_ota.params or "{}").get("binary_sha256")
    except Exception:
        return False
    if not last_sha or last_sha != target_sha256:
        return False
    ref_time = last_ota.executed_at or last_ota.created_at
    if not ref_time:
        return False
    wait_seconds = 60 if last_ota.status == "success" else 300
    return (now - ref_time).total_seconds() < wait_seconds


def _should_rescue_v056(server_id: int) -> bool:
    """Return True if host is on v0.5.6 and its latest OTA failed with rename target-exists."""
    from core.database import SessionLocal
    db = SessionLocal()
    try:
        extras = db.query(ServerExtras).filter(ServerExtras.server_id == server_id).first()
        if not extras or (extras.agent_version or "").strip().lstrip("v") != "0.5.6":
            return False
        last_ota = (
            db.query(Command)
            .filter(Command.server_id == server_id, Command.action == "update_agent")
            .order_by(Command.id.desc())
            .first()
        )
        return bool(last_ota and last_ota.status == "failed" and "already exists" in (last_ota.result or ""))
    finally:
        db.close()


async def _rescue_v056_via_filemgr(server_id: int) -> None:
    """Swap pantau-agent binary via filemgr wrapper and queue restart_agent for v0.5.6 hosts."""
    from core.database import SessionLocal
    from services.file_manager_service import file_dispatcher

    bin_path, latest_ver, _ = get_go_agent_binary_meta("amd64")
    if not bin_path or not os.path.isfile(bin_path):
        return
    with open(bin_path, "rb") as fh:
        b64 = base64.b64encode(fh.read()).decode("ascii")

    new_path = f"{_V056_AGENT_BIN}.new"
    bak_path = f"{_V056_AGENT_BIN}.bak.{int(time.time())}"
    steps = [
        ("write_binary", {"path": new_path, "data_b64": b64}, 60.0),
        ("chmod", {"path": new_path, "mode": "0755"}, 15.0),
        ("rename", {"old_path": _V056_AGENT_BIN, "new_path": bak_path}, 15.0),
        ("rename", {"old_path": new_path, "new_path": _V056_AGENT_BIN}, 15.0),
    ]
    moved_aside = False
    for idx, (action, params, timeout) in enumerate(steps):
        res = await file_dispatcher.dispatch(server_id, action, params, timeout=timeout)
        if not res or not res.get("ok"):
            logger.warning("v0.5.6 OTA rescue failed on server %s step=%s: %s", server_id, action, res)
            if moved_aside:
                await file_dispatcher.dispatch(server_id, "rename", {"old_path": bak_path, "new_path": _V056_AGENT_BIN}, timeout=15.0)
            return
        if idx == 2:
            moved_aside = True

    await file_dispatcher.dispatch(server_id, "delete", {"path": bak_path}, timeout=15.0)
    db = SessionLocal()
    try:
        db.add(Command(
            server_id=server_id,
            action="restart_agent",
            params="{}",
            status="pending",
            issued_by="System",
            created_at=utcnow(),
        ))
        db.commit()
        logger.info("v0.5.6 OTA rescue staged v%s on server %s; restart_agent queued.", latest_ver, server_id)
    except Exception:
        db.rollback()
    finally:
        db.close()


async def maybe_schedule_v056_ota_rescue(server_id: int) -> None:
    """Schedule non-blocking filemgr binary swap once per 120s for hosts stuck on v0.5.6."""
    now_mono = time.monotonic()
    if now_mono - _V056_RESCUE_COOLDOWN.get(server_id, 0.0) < 120.0:
        return
    _V056_RESCUE_COOLDOWN[server_id] = now_mono
    if await asyncio.to_thread(_should_rescue_v056, server_id):
        asyncio.create_task(_rescue_v056_via_filemgr(server_id))


def get_pending_commands_payload(db: Session, server: Server, is_go_agent: bool = False) -> dict:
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

    if is_go_agent:
        _, latest_ver, sha256 = get_go_agent_binary_meta("amd64")
        ota_params = {"version": latest_ver, "mode": "binary", "binary_sha256": sha256}
    else:
        latest_ver, sha256 = "", ""
        ota_params = {}

    if latest_ver and sha256:
        extras = db.query(ServerExtras).filter(ServerExtras.server_id == server.id).first()
        cur_ver = extras.agent_version if extras else None
        if cur_ver and _ver_tuple(cur_ver) < _ver_tuple(latest_ver):
            active_ota = db.query(Command.id).filter(
                Command.server_id == server.id,
                Command.action == "update_agent",
                Command.status.in_(["pending", "executing"]),
            ).first()
            if not active_ota and not _in_per_host_ota_cooldown(db, server.id, sha256, now):
                db.add(Command(
                    server_id=server.id,
                    action="update_agent",
                    params=json.dumps(ota_params),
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


def _read_go_agent_version() -> str:
    if os.path.isfile(_GO_CONFIG_FILE):
        try:
            with open(_GO_CONFIG_FILE, "r", encoding="utf-8") as f:
                m = re.search(r'AgentVersion\s*=\s*"([^"]+)"', f.read())
                if m:
                    return m.group(1)
        except OSError:
            pass
    return "0.4.46"


def get_go_agent_binary_meta(arch: str = "amd64") -> tuple[str, str, str]:
    """Return (binary_path, version, sha256) for compiled Go pantau-agent."""
    norm_arch = "arm64" if arch in ("arm64", "aarch64") else "amd64"
    candidates = [
        os.path.join(_GO_AGENT_DIR, f"pantau-agent-{norm_arch}"),
        os.path.join(_GO_AGENT_DIR, "pantau-agent") if norm_arch == "amd64" else "",
    ]
    bin_path = next((p for p in candidates if p and os.path.isfile(p)), "")
    if not bin_path:
        return "", "", ""

    st = os.stat(bin_path)
    cached = _GO_BINARY_CACHE.get(bin_path)
    if cached and cached[0] == st.st_mtime and cached[1] == st.st_size:
        return bin_path, cached[2], cached[3]

    h = hashlib.sha256()
    with open(bin_path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    sha = h.hexdigest()
    ver = _read_go_agent_version()
    _GO_BINARY_CACHE[bin_path] = (st.st_mtime, st.st_size, ver, sha)
    return bin_path, ver, sha


def render_go_install_script(server_url: str) -> str:
    """Render one-line curl | sudo bash installer script for pantau-agent (Go)."""
    clean_url = (server_url or "").strip().rstrip("/")
    return f'''#!/usr/bin/env bash
set -euo pipefail

SERVER_URL="{clean_url}"
API_KEY="${{MONITOR_API_KEY:-}}"
INSTALL_DIR="/opt/pantau/agent"
CONFIG_DIR="/etc/pantau"
BIN_PATH="${{INSTALL_DIR}}/pantau-agent"
CONFIG_PATH="${{CONFIG_DIR}}/config.json"
SERVICE_PATH="/etc/systemd/system/agent_pantau.service"
SUDOERS_PATH="/etc/sudoers.d/pantau-agent"

info()  {{ printf '\\033[1;36m[pantau]\\033[0m %s\\n' "$*"; }}
ok()    {{ printf '\\033[1;32m[OK]\\033[0m %s\\n' "$*"; }}
fail()  {{ printf '\\033[1;31m[ERROR]\\033[0m %s\\n' "$*" >&2; exit 1; }}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --key|-k)
            [ "$#" -ge 2 ] || fail "Missing value for $1"
            API_KEY="$2"
            shift 2
            ;;
        --url|-u)
            [ "$#" -ge 2 ] || fail "Missing value for $1"
            SERVER_URL="${{2%/}}"
            shift 2
            ;;
        --help|-h)
            echo "Usage: curl -fsSL ${{SERVER_URL}}/install | sudo bash -s -- --key <API_KEY>"
            exit 0
            ;;
        *)
            fail "Unknown argument: $1"
            ;;
    esac
done

[ "$(id -u)" -eq 0 ] || fail "Root privileges required. Run with: curl -fsSL ${{SERVER_URL}}/install | sudo bash -s -- --key <API_KEY>"
[ "$(uname -s)" = "Linux" ] || fail "Unsupported OS: $(uname -s) (Linux required)"
command -v systemctl >/dev/null 2>&1 || fail "systemd is required on this host"

RAW_ARCH="$(uname -m)"
case "$RAW_ARCH" in
    x86_64|amd64) ARCH="amd64" ;;
    aarch64|arm64) ARCH="arm64" ;;
    *) fail "Unsupported CPU architecture: $RAW_ARCH" ;;
esac

if [ -z "$API_KEY" ] && [ -f "$SERVICE_PATH" ]; then
    API_KEY="$(sed -n 's/.*MONITOR_API_KEY=\\([^"[:space:]]*\\).*/\\1/p' "$SERVICE_PATH" | head -n1 || true)"
fi

if [ -z "$API_KEY" ] && [ -f "/etc/pantau/agent.conf" ]; then
    API_KEY="$(sed -n 's/^[[:space:]]*API_KEY[[:space:]]*=[[:space:]]*//p' /etc/pantau/agent.conf | head -n1 | tr -d "'" | tr -d '"' | tr -d '[:space:]' || true)"
fi

if [ -z "$API_KEY" ] && [ -f "$CONFIG_PATH" ]; then
    API_KEY="$(sed -n 's/.*"api_key"[[:space:]]*:[[:space:]]*"\\([^"]*\\)".*/\\1/p' "$CONFIG_PATH" | head -n1 || true)"
fi

if [ -z "$API_KEY" ]; then
    if [ -r /dev/tty ]; then
        printf 'Enter Agent API Key: ' > /dev/tty
        IFS= read -r API_KEY < /dev/tty || true
    fi
fi

API_KEY="$(printf '%s' "$API_KEY" | tr -d '[:space:]')"
[ -n "$API_KEY" ] || fail "API Key is required. Pass --key <API_KEY> or set MONITOR_API_KEY."
[ -n "$SERVER_URL" ] || fail "Server URL is required."

if command -v curl >/dev/null 2>&1; then
    KEY_CODE="$(curl -sS -o /dev/null -w '%{{http_code}}' --connect-timeout 5 -H "X-Api-Key: $API_KEY" "${{SERVER_URL}}/api/commands" || echo "000")"
    if [ "$KEY_CODE" = "401" ]; then
        if [ -r /dev/tty ]; then
            printf '\\033[1;33m[WARN]\\033[0m Existing/provided API Key rejected (401 Unauthorized).\\n' > /dev/tty
            printf 'Enter new Agent API Key: ' > /dev/tty
            IFS= read -r API_KEY < /dev/tty || true
            API_KEY="$(printf '%s' "$API_KEY" | tr -d '[:space:]')"
            [ -n "$API_KEY" ] || fail "API Key is required."
            KEY_CODE="$(curl -sS -o /dev/null -w '%{{http_code}}' --connect-timeout 5 -H "X-Api-Key: $API_KEY" "${{SERVER_URL}}/api/commands" || echo "000")"
        fi
        [ "$KEY_CODE" != "401" ] || fail "API Key rejected by server (401 Unauthorized). Pass --key <NEW_API_KEY>."
    fi
fi

fetch_file() {{
    local url="$1" dest="$2"
    if command -v curl >/dev/null 2>&1; then
        curl -fsSL --retry 3 --connect-timeout 10 "$url" -o "$dest"
    elif command -v wget >/dev/null 2>&1; then
        wget -qO "$dest" "$url"
    else
        fail "Neither curl nor wget is installed"
    fi
}}

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

info "Downloading pantau-agent (${{ARCH}}) from ${{SERVER_URL}}..."
fetch_file "${{SERVER_URL}}/api/agent/binary?arch=${{ARCH}}" "${{TMP_DIR}}/pantau-agent"
fetch_file "${{SERVER_URL}}/api/agent/binary/sha256?arch=${{ARCH}}" "${{TMP_DIR}}/pantau-agent.sha256"

EXPECTED_SHA="$(awk '{{print $1}}' "${{TMP_DIR}}/pantau-agent.sha256")"
ACTUAL_SHA="$(sha256sum "${{TMP_DIR}}/pantau-agent" | awk '{{print $1}}')"
[ -n "$EXPECTED_SHA" ] && [ "$EXPECTED_SHA" = "$ACTUAL_SHA" ] || fail "SHA-256 verification failed (expected=${{EXPECTED_SHA}}, actual=${{ACTUAL_SHA}})"
ok "Binary checksum verified (${{ACTUAL_SHA:0:12}}...)"

SVC_USER="root"
SVC_GROUP="root"
if command -v sudo >/dev/null 2>&1 && [ -x /usr/local/sbin/pantau-restart ] && [ -x /usr/local/sbin/pantau-apt ]; then
    SVC_USER="pantau"
    SVC_GROUP="pantau"
    if ! id -u pantau >/dev/null 2>&1; then
        info "Creating system user 'pantau'..."
        useradd --system --no-create-home --shell /usr/sbin/nologin pantau
    fi
    for grp in adm systemd-journal; do
        if getent group "$grp" >/dev/null 2>&1; then
            usermod -aG "$grp" pantau >/dev/null 2>&1 || true
        fi
    done
else
    info "Running service as root (sudo or pantau-* wrappers not present)"
fi

mkdir -p "$INSTALL_DIR" "$CONFIG_DIR"
chown "root:${{SVC_GROUP}}" "$INSTALL_DIR" "$CONFIG_DIR"
chmod 0750 "$INSTALL_DIR" "$CONFIG_DIR"

install -m 0755 -o root -g "$SVC_GROUP" "${{TMP_DIR}}/pantau-agent" "${{BIN_PATH}}.new"
mv -f "${{BIN_PATH}}.new" "$BIN_PATH"

ESC_URL="${{SERVER_URL//\\"/\\\\\\"}}"
ESC_KEY="${{API_KEY//\\"/\\\\\\"}}"
printf '{{\n  "server_url": "%s",\n  "api_key": "%s",\n  "interval_seconds": 5,\n  "exclude_ports": []\n}}\n' "$ESC_URL" "$ESC_KEY" > "${{TMP_DIR}}/config.json"
install -m 0640 -o root -g "$SVC_GROUP" "${{TMP_DIR}}/config.json" "$CONFIG_PATH"

if [ "$SVC_USER" = "pantau" ]; then
cat <<'SUDOEOF' > "${{TMP_DIR}}/pantau-agent.sudoers"
Defaults:pantau !requiretty, !syslog, !pam_session
pantau ALL=(root) NOPASSWD:/usr/bin/ss
pantau ALL=(root) NOPASSWD:/usr/local/sbin/pantau-restart
pantau ALL=(root) NOPASSWD:/usr/local/sbin/pantau-history
pantau ALL=(root) NOPASSWD:/usr/local/sbin/pantau-apt
pantau ALL=(root) NOPASSWD:/usr/local/sbin/pantau-firewall
pantau ALL=(root) NOPASSWD:/usr/local/sbin/pantau-host
pantau ALL=(root) NOPASSWD:/usr/local/sbin/pantau-shell
pantau ALL=(root) NOPASSWD:/usr/local/sbin/pantau-file
pantau ALL=(root) NOPASSWD:/usr/local/sbin/pantau-user
pantau ALL=(root) NOPASSWD:/usr/local/sbin/pantau-cron
pantau ALL=(root) NOPASSWD:/usr/local/sbin/pantau-ssl
pantau ALL=(root) NOPASSWD:/usr/sbin/smartctl, /usr/bin/smartctl
pantau ALL=(root) NOPASSWD:/usr/sbin/nvme, /usr/bin/nvme
pantau ALL=(root) NOPASSWD:/usr/bin/systemd-detect-virt, /bin/systemd-detect-virt
SUDOEOF
if command -v visudo >/dev/null 2>&1; then
    if visudo -cf "${{TMP_DIR}}/pantau-agent.sudoers" >/dev/null 2>&1; then
        install -m 0440 -o root -g root "${{TMP_DIR}}/pantau-agent.sudoers" "$SUDOERS_PATH"
    fi
else
    install -m 0440 -o root -g root "${{TMP_DIR}}/pantau-agent.sudoers" "$SUDOERS_PATH"
fi
fi

cat <<SVCEOF > "$SERVICE_PATH"
[Unit]
Description=Pantau Monitoring Agent (agent_pantau)
Wants=network-online.target
After=network-online.target
StartLimitIntervalSec=0

[Service]
Type=simple
User=${{SVC_USER}}
Group=${{SVC_GROUP}}
ExecStart=/opt/pantau/agent/pantau-agent
Restart=always
RestartSec=5
Nice=5
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
SVCEOF

systemctl daemon-reload
systemctl enable agent_pantau.service >/dev/null 2>&1
systemctl restart --no-block agent_pantau.service

for _ in $(seq 1 10); do
    if systemctl is-active --quiet agent_pantau.service; then
        ok "pantau-agent installed and running (agent_pantau.service active)"
        exit 0
    fi
    sleep 1
done
fail "agent_pantau.service failed to start. Check: journalctl -u agent_pantau -n 30 --no-pager"
'''
