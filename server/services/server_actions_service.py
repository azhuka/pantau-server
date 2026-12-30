"""Domain service for per-host incidents, command action history, and RBAC-guarded action dispatch."""

import json
import logging
from datetime import datetime
from core.time_utils import utcnow, is_agent_online
from config import settings
from fastapi import HTTPException
from sqlalchemy.orm import Session
import security_auth
from core.security import verify_password
from models.command import Command
from models.misc import AuditLog
from models.problem import ServerProblem
from models.server import Server
from models.user import User

logger = logging.getLogger("pantau.server_actions")
from services.audit_service import query_audit_entries_with_meta


ACTION_PERMISSION_MAP = {
    "restart_service": "can_services",
    "stop_service": "can_services",
    "start_service": "can_services",
    "reload_service": "can_services",
    "enable_service": "can_services",
    "disable_service": "can_services",
    "purge_service_preview": "can_services",
    "purge_service": "can_services",
    "kill_process": "can_processes",
    "suspend_process": "can_processes",
    "resume_process": "can_processes",
    "reboot_host": "can_server_control",
    "poweroff_host": "can_server_control",
    "shutdown_host": "can_server_control",
    "terminate_session": "can_users_sys",
    "terminate_ssh_session": "can_users_sys",
    "lock_user": "can_users_sys",
    "unlock_user": "can_users_sys",
    "delete_user": "can_users_sys",
    "create_user": "can_users_sys",
    "user_lock": "can_users_sys",
    "user_unlock": "can_users_sys",
    "user_delete": "can_users_sys",
    "user_create": "can_users_sys",
    "block_ip": "can_firewall",
    "unblock_ip": "can_firewall",
    "firewall_port_rule": "can_firewall",
    "toggle_ufw": "can_firewall",
    "ufw_enable": "can_firewall",
    "ufw_disable": "can_firewall",
    "ufw_reload": "can_firewall",
    "firewall_enable": "can_firewall",
    "firewall_disable": "can_firewall",
    "firewall_reload": "can_firewall",
    "cron_run": "can_cron",
    "cron_run_now": "can_cron",
    "cron_add": "can_cron",
    "cron_toggle": "can_cron",
    "cron_delete": "can_cron",
    "apt_update": "can_apt",
    "apt_upgrade": "can_apt",
    "fim_scan": "can_audit",
    "security_scan": "can_audit",
    "web_security_scan": "can_audit",
    "web_file_preview": "can_audit",
    "web_file_quarantine": "can_audit",
    "web_file_restore": "can_audit",
    "web_file_delete": "can_audit",
    "webroot_add": "can_audit",
    "webroot_remove": "can_audit",
    "fim_rebaseline": "can_audit",
    "fim_path_add": "can_audit",
    "fim_path_update": "can_audit",
    "fim_path_remove": "can_audit",
    "ssl_path_add": "can_ssl",
    "ssl_path_remove": "can_ssl",
    "update_agent": "can_ota",
    "restart_agent": "can_ota",
}


def _derive_problem_action(key: str) -> tuple[str | None, str | None]:
    if key.startswith("ssh_active_session:"):
        return "terminate_session", "AUTH"
    if key.startswith("service_down:"):
        return "restart_service", key.split(":", 1)[1]
    if key == "failed_logins":
        return "block_ip", "AUTH"
    if key in ("apt_updates", "pkg_updates"):
        return "apt_update", None
    if key.startswith("fim_anomaly:"):
        return "fim_view", None
    if key == "agent_outdated":
        return "update_agent", None
    if key.startswith(("cpu_", "ram_", "swap_", "oom_kill:", "segfault:")):
        return "inspect_processes", None
    if key.startswith("disk_"):
        return "inspect_storage", None
    return None, None


def get_server_problems_payload(db: Session, sid: int, user: User, include_resolved: bool = True) -> dict:
    """Return active and optionally resolved incidents for a host with master-admin actor masking."""
    srv = db.query(Server).filter(Server.id == sid).first()
    hostname = srv.hostname if srv else f"Server #{sid}"

    sev_rank = {"high": 0, "average": 1, "warning": 2, "info": 3}
    open_probs = (
        db.query(ServerProblem)
        .filter(ServerProblem.server_id == sid, ServerProblem.resolved_at.is_(None))
        .order_by(ServerProblem.id.desc())
        .all()
    )
    open_probs.sort(key=lambda p: (sev_rank.get((p.severity or "info").lower(), 4), -(p.id or 0)))

    if include_resolved:
        hist_probs = (
            db.query(ServerProblem)
            .filter(ServerProblem.server_id == sid, ServerProblem.resolved_at.is_not(None))
            .order_by(ServerProblem.resolved_at.desc())
            .limit(30)
            .all()
        )
        problems = open_probs + hist_probs
    else:
        problems = open_probs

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
    now = utcnow()
    dirty = False
    for prob in problems:
        is_ign = bool(prob.is_ignored)
        if is_ign and prob.ignored_until and prob.ignored_until < now:
            prob.is_ignored = 0
            prob.ignored_until = None
            prob.ignored_reason = None
            prob.ignore_mode = None
            is_ign = False
            dirty = True

        ctx_obj = None
        if prob.context:
            try:
                ctx_obj = json.loads(prob.context) if isinstance(prob.context, str) else prob.context
            except Exception:
                ctx_obj = prob.context

        action, log_unit = _derive_problem_action(prob.key or "")
        duration_sec = None
        if prob.started_at:
            end_t = prob.resolved_at or now
            duration_sec = max(0, int((end_t - prob.started_at).total_seconds()))

        result.append({
            "id": prob.id,
            "server_id": prob.server_id,
            "hostname": hostname,
            "key": prob.key,
            "severity": prob.severity,
            "message": prob.message,
            "tip": prob.tip,
            "context": ctx_obj,
            "started_at": prob.started_at.isoformat() if prob.started_at else None,
            "resolved_at": prob.resolved_at.isoformat() if prob.resolved_at else None,
            "resolved_note": prob.resolved_note,
            "duration_sec": duration_sec,
            "is_active": prob.is_active if prob.resolved_at is None else 0,
            "acknowledged_by": _mask_actor(prob.acknowledged_by),
            "acknowledged_at": prob.acknowledged_at.isoformat() if prob.acknowledged_at else None,
            "is_ignored": is_ign,
            "ignored_until": prob.ignored_until.isoformat() if prob.ignored_until else None,
            "ignored_by": _mask_actor(prob.ignored_by),
            "ignored_reason": prob.ignored_reason,
            "ignore_mode": prob.ignore_mode,
            "action": action,
            "log_unit": log_unit,
        })
    if dirty:
        try:
            db.commit()
        except Exception:
            logger.warning("Failed to commit auto-expired problem state for server_id=%s", sid, exc_info=True)
            db.rollback()
    return {"ok": True, "problems": result}


def get_server_action_history_payload(db: Session, sid: int, user: User, limit: int = 100) -> dict:
    """Return recent operator-dispatched commands and actions executed on a host."""
    rows, _, _ = query_audit_entries_with_meta(
        db=db,
        user_actor=user,
        period="30d",
        server_id=sid,
        limit=200,
    )
    excluded_actions = {
        "ssh_command", "shell_command", "pantau-shell", "terminal_cmd", "ssh_login",
        "incident_detected", "incident_resolved", "incident_escalated",
        "masalah_danger", "masalah_critical", "masalah_average", "masalah_warning",
        "masalah_info", "masalah_selesai", "eskalasi_insiden",
    }
    filtered = []
    for r in rows:
        act = (r.get("action") or "").lower()
        if act in excluded_actions:
            continue
        if r.get("kind") == "log" and (r.get("result") or "").upper() == "PENDING" and (r.get("result_detail") or "").lower() == "queued":
            continue
        filtered.append({
            "id": r.get("id"),
            "time": r.get("created_at"),
            "user": r.get("username") or "System",
            "action": r.get("action"),
            "action_label": r.get("action_label") or r.get("action"),
            "target": r.get("target") or "-",
            "status": r.get("result") or "SUCCESS",
            "result": r.get("meta") or r.get("result_detail") or "-",
        })
    max_n = min(max(1, limit), 200)
    return {"ok": True, "actions": filtered[:max_n], "total": len(filtered)}


def dispatch_server_action_entry(db: Session, sid: int, body: dict, user: User) -> dict:
    """Validate RBAC and safety guardrails, then queue an agent command."""
    action = str(body.get("action") or "").strip()
    params = body.get("params") or {}
    now = utcnow()

    req_perm = ACTION_PERMISSION_MAP.get(action)
    if not req_perm:
        raise HTTPException(status_code=400, detail=f"Unknown action: '{action}'")
    if not (user.is_master_admin or user.has_perm(req_perm)):
        raise HTTPException(status_code=403, detail=f"Access denied: Permission '{req_perm}' is required")

    action_aliases = {
        "terminate_ssh_session": "terminate_session",
        "create_user": "user_create",
        "lock_user": "user_lock",
        "unlock_user": "user_unlock",
        "delete_user": "user_delete",
        "cron_run": "cron_run_now",
    }
    if action in action_aliases:
        db_action = action_aliases[action]
    elif action.startswith("ufw_"):
        db_action = action.replace("ufw_", "firewall_")
    else:
        db_action = action

    if db_action in ("user_lock", "user_delete"):
        target_uname = str(params.get("username") or "").strip().lower()
        protected_users = {"root", "pantau", "pantau-agent", "daemon", "bin", "sys", "sync", "nobody", "www-data", "sshd", "messagebus"}
        if not target_uname or target_uname in protected_users or target_uname.startswith("systemd-"):
            raise HTTPException(status_code=400, detail=f"System account '{target_uname}' is protected and cannot be modified.")

    if db_action == "update_agent":
        from models.server import ServerExtras
        from services.agent_dispatch_service import get_go_agent_binary_meta
        extras = db.query(ServerExtras).filter(ServerExtras.server_id == sid).first()
        raw_arch = ((extras.arch if extras else "") or "").strip().lower()
        target_arch = "arm64" if raw_arch in ("arm64", "aarch64") else "amd64"
        _, latest_ver, sha256 = get_go_agent_binary_meta(target_arch)
        if not sha256:
            raise HTTPException(status_code=404, detail="Agent binary not found for OTA push")
        params = {"version": latest_ver, "mode": "binary", "binary_sha256": sha256}

    if action in ("kill_process", "suspend_process"):
        try:
            pid = int(params.get("pid", 0))
        except (ValueError, TypeError):
            pid = 0
        pname = str(params.get("pname", "")).strip()
        critical_procs = ("sshd", "ssh", "agent_pantau", "agent-pantau", "pantau-server", "systemd", "init")
        if pid <= 1 or any(cp in pname.lower() for cp in critical_procs):
            raise HTTPException(status_code=400, detail=f"Protected system process '{pname or 'PID ' + str(pid)}' cannot be killed or suspended.")

    if action in ("stop_service", "disable_service", "purge_service_preview", "purge_service"):
        service_candidates = [
            str(params.get(k) or "").strip().lower().removesuffix(".service")
            for k in ("name", "unit", "service_name", "process_name")
        ]
        critical_services = (
            "agent_pantau", "agent-pantau", "pantau-agent", "pantau-server",
            "sshd", "ssh", "systemd", "dbus", "networkmanager", "networking",
            "udev", "journald", "polkit", "getty", "logind",
            "cloudflared", "ufw", "firewalld",
        )
        for sname in service_candidates:
            if sname and any(cs in sname for cs in critical_services):
                raise HTTPException(status_code=400, detail=f"Protected service '{sname}' cannot be stopped, disabled, or purged.")

    if action == "purge_service":
        if not (user.is_master_admin or (user.has_perm("can_services") and user.has_perm("can_apt"))):
            raise HTTPException(status_code=403, detail="Access denied: Both can_services and can_apt permissions are required to purge a service.")
        target_srv = db.query(Server).filter(Server.id == sid, Server.is_active == 1).first()
        if not target_srv:
            raise HTTPException(status_code=404, detail="Server not found")
        if not is_agent_online(target_srv.last_seen, now):
            raise HTTPException(status_code=409, detail="Host is offline; service purge is unavailable.")
        unit_name = str(params.get("unit") or params.get("service_name") or params.get("name") or "").strip().removesuffix(".service")
        confirm_name = str(params.get("confirm_name") or "").strip().removesuffix(".service")
        if not unit_name:
            raise HTTPException(status_code=400, detail="Service unit name is required.")
        if confirm_name != unit_name:
            raise HTTPException(status_code=400, detail=f"Confirmation name must exactly match '{unit_name}'.")
        params["unit"] = unit_name

    if action == "firewall_port_rule":
        port_spec = str(params.get("port") or "").strip()
        raw_rule = params.get("rule") or params.get("mode") or "deny"
        rule_type = str(raw_rule).strip().lower()
        params["rule"] = rule_type
        params["mode"] = rule_type
        port_part = port_spec.split("/")[0].strip()
        protected_ports = {22, int(settings.SERVER_PORT)}
        if rule_type in ("deny", "block", "reject", "deny-port"):
            def _port_hits_protected(spec: str) -> bool:
                if ":" in spec or "-" in spec:
                    sep = ":" if ":" in spec else "-"
                    parts = spec.split(sep, 1)
                    try:
                        lo, hi = int(parts[0].strip()), int(parts[1].strip())
                        return any(lo <= pp <= hi for pp in protected_ports)
                    except ValueError:
                        return True
                try:
                    return int(spec) in protected_ports
                except ValueError:
                    return False

            if _port_hits_protected(port_part):
                raise HTTPException(status_code=400, detail=f"Management port ({port_part}) cannot be blocked.")

    if action in ("poweroff_host", "shutdown_host", "reboot_host"):
        target_srv = db.query(Server).filter(Server.id == sid, Server.is_active == 1).first()
        if not target_srv:
            raise HTTPException(status_code=404, detail="Server not found")
        if not is_agent_online(target_srv.last_seen, now):
            raise HTTPException(status_code=409, detail="Host is offline; power commands are unavailable.")

        if action in ("poweroff_host", "shutdown_host") and getattr(target_srv, "is_proxmox_ha", 0) == 1:
            db.add(AuditLog(
                server_id=sid, username=user.username, action="poweroff_host",
                target=f"{target_srv.hostname} ({target_srv.ip_address})",
                result="rejected", meta="Blocked: Host is protected by Proxmox HA", created_at=now,
            ))
            db.commit()
            raise HTTPException(
                status_code=400,
                detail="Host is Proxmox HA-protected. Power it off from the Proxmox VE UI.",
            )

        op_password = str(params.get("password") or "").strip()
        op_totp = str(params.get("totp") or "").strip()
        if not op_password:
            raise HTTPException(status_code=400, detail="Password required for power control.")
        if not verify_password(op_password, user.password_hash):
            db.add(AuditLog(
                server_id=sid, username=user.username, action=db_action,
                target=f"{target_srv.hostname} ({target_srv.ip_address})",
                result="failed", meta="Invalid operator password during power control guardrail", created_at=now,
            ))
            db.commit()
            raise HTTPException(status_code=401, detail="Incorrect password; power command rejected.")
        if user.totp_enabled and user.totp_secret:
            if not op_totp or not security_auth.verify_totp(user.totp_secret, op_totp):
                db.add(AuditLog(
                    server_id=sid, username=user.username, action=db_action,
                    target=f"{target_srv.hostname} ({target_srv.ip_address})",
                    result="failed", meta="Invalid 2FA/TOTP code during power control guardrail", created_at=now,
                ))
                db.commit()
                raise HTTPException(status_code=401, detail="Invalid or expired 2FA / TOTP code.")

        pending_power = db.query(Command).filter(
            Command.server_id == sid,
            Command.action.in_(["poweroff_host", "reboot_host"]),
            Command.status == "pending",
        ).first()
        if pending_power:
            raise HTTPException(status_code=409, detail="A power control command is already queued for this host.")

        params = {}

    cmd = Command(
        server_id=sid,
        action=db_action,
        params=json.dumps(params, ensure_ascii=False),
        issued_by=user.username,
        status="pending",
        created_at=now,
    )
    db.add(cmd)
    db.commit()

    return {"ok": True, "command_id": cmd.id, "message": f"Command '{db_action}' queued successfully"}
