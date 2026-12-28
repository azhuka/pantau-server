"""Deterministic Smart Auto-Fix Engine for incident root-cause classification and bounded remediation."""

import ipaddress
import json
import logging
from copy import deepcopy
from datetime import datetime, timedelta
from typing import Any, Optional

from fastapi import HTTPException
from sqlalchemy import desc
from sqlalchemy.orm import Session

from core.time_utils import utcnow, naive_utc, is_agent_online
from models.command import Command
from models.misc import AuditLog, SystemSetting
from models.problem import ServerProblem
from models.server import Server
from models.user import User

logger = logging.getLogger("pantau.auto_fix")

DEFAULT_AUTO_FIX_POLICY: dict[str, Any] = {
    "enabled": True,
    "modes": {
        "service_down": "auto",       # off | suggest | auto
        "failed_logins": "suggest",   # off | suggest | auto
        "disk_usage": "suggest",      # off | suggest | auto
        "agent_outdated": "auto",     # off | suggest | auto
    },
    "ip_whitelist": [],
    "service_max_attempts": 2,
    "service_window_minutes": 15,
    "service_cooldown_seconds": 120,
    "ssh_block_threshold": 10,
    "ssh_max_ips_per_cycle": 5,
    "disk_cooldown_hours": 6,
    "agent_ota_max_attempts_24h": 2,
}

_VALID_MODES = frozenset({"off", "suggest", "auto"})

_NON_FIXABLE_DB_SERVICES = frozenset({
    "mysql", "mysqld", "mariadb", "postgresql", "postgres", "mongod", "mongodb",
})

_NON_FIXABLE_CORE_SERVICES = frozenset({
    "sshd", "ssh", "dbus", "networking", "networkmanager",
    "pantau-server", "agent_pantau", "pantau-agent",
    "systemd-journald", "systemd-udevd", "systemd-logind", "systemd-networkd",
})

_CONFIG_ERROR_TOKENS = (
    "syntax error",
    "configuration file",
    "test failed",
    "invalid directive",
    "unknown directive",
    "emerg]",
    "cannot load",
    "permission denied",
)

_PORT_CONFLICT_TOKENS = (
    "address already in use",
    "bind() to",
    "port is already in use",
    "failed to bind",
)


# (use naive_utc from core.time_utils)


def _is_server_online(srv: Server, now: datetime) -> bool:
    return is_agent_online(getattr(srv, "last_seen", None), now)


def get_auto_fix_policy(db: Session) -> dict[str, Any]:
    """Load global Auto-Fix policy merged safely with factory defaults."""
    policy = deepcopy(DEFAULT_AUTO_FIX_POLICY)
    row = db.query(SystemSetting).filter(SystemSetting.key == "auto_fix_policy").first()
    if row and row.value:
        try:
            saved = json.loads(row.value)
            if isinstance(saved, dict):
                if "enabled" in saved:
                    policy["enabled"] = bool(saved["enabled"])
                if isinstance(saved.get("modes"), dict):
                    for cat in policy["modes"]:
                        m = str(saved["modes"].get(cat, policy["modes"][cat])).strip().lower()
                        if m in _VALID_MODES:
                            policy["modes"][cat] = m
                if isinstance(saved.get("ip_whitelist"), list):
                    policy["ip_whitelist"] = [str(x).strip() for x in saved["ip_whitelist"] if str(x).strip()]
                for num_key, lo, hi in (
                    ("service_max_attempts", 1, 5),
                    ("service_window_minutes", 5, 60),
                    ("service_cooldown_seconds", 30, 600),
                    ("ssh_block_threshold", 3, 100),
                    ("ssh_max_ips_per_cycle", 1, 10),
                    ("disk_cooldown_hours", 1, 48),
                    ("agent_ota_max_attempts_24h", 1, 5),
                ):
                    if num_key in saved:
                        try:
                            val = int(saved[num_key])
                            policy[num_key] = max(lo, min(hi, val))
                        except (TypeError, ValueError):
                            pass
        except Exception:
            logger.debug("Invalid stored auto-fix policy JSON; falling back to defaults", exc_info=True)
    return policy


def save_auto_fix_policy(db: Session, body: dict[str, Any], actor_username: str) -> dict[str, Any]:
    """Validate and persist global Auto-Fix policy atomically."""
    current = get_auto_fix_policy(db)

    if "enabled" in body:
        current["enabled"] = bool(body["enabled"])

    if "modes" in body:
        if not isinstance(body["modes"], dict):
            raise HTTPException(status_code=400, detail="Invalid modes payload; expected object")
        for cat, raw_mode in body["modes"].items():
            if cat not in DEFAULT_AUTO_FIX_POLICY["modes"]:
                raise HTTPException(status_code=400, detail=f"Unknown Auto-Fix category '{cat}'")
            m = str(raw_mode).strip().lower()
            if m not in _VALID_MODES:
                raise HTTPException(status_code=400, detail=f"Invalid mode '{raw_mode}' for '{cat}'; expected off, suggest, or auto")
            current["modes"][cat] = m

    if "ip_whitelist" in body:
        raw_wl = body["ip_whitelist"]
        if isinstance(raw_wl, str):
            raw_list = [s.strip() for s in raw_wl.replace("\n", ",").split(",") if s.strip()]
        elif isinstance(raw_wl, list):
            raw_list = [str(s).strip() for s in raw_wl if str(s).strip()]
        else:
            raise HTTPException(status_code=400, detail="Invalid ip_whitelist format")
        cleaned_wl: list[str] = []
        for entry in raw_list:
            try:
                net = ipaddress.ip_network(entry, strict=False)
                cleaned_wl.append(str(net) if "/" in entry else str(net.network_address if net.num_addresses == 1 else entry))
            except ValueError:
                raise HTTPException(status_code=400, detail=f"Invalid IP or CIDR entry in whitelist: '{entry}'")
        current["ip_whitelist"] = list(dict.fromkeys(cleaned_wl))[:100]

    bounds = {
        "service_max_attempts": (1, 5),
        "service_window_minutes": (5, 60),
        "service_cooldown_seconds": (30, 600),
        "ssh_block_threshold": (3, 100),
        "ssh_max_ips_per_cycle": (1, 10),
        "disk_cooldown_hours": (1, 48),
        "agent_ota_max_attempts_24h": (1, 5),
    }
    for k, (lo, hi) in bounds.items():
        if k in body:
            try:
                v = int(body[k])
            except (TypeError, ValueError):
                raise HTTPException(status_code=400, detail=f"Invalid integer for '{k}'")
            if v < lo or v > hi:
                raise HTTPException(status_code=400, detail=f"Value for '{k}' must be between {lo} and {hi}")
            current[k] = v

    row = db.query(SystemSetting).filter(SystemSetting.key == "auto_fix_policy").first()
    serialized = json.dumps(current)
    if row:
        row.value = serialized
    else:
        db.add(SystemSetting(key="auto_fix_policy", value=serialized))

    db.add(AuditLog(
        username=actor_username,
        action="auto_fix_policy_updated",
        target="Global Auto-Fix Policy",
        result="success",
        meta=f"Updated Auto-Fix policy (enabled={current['enabled']}, modes={json.dumps(current['modes'])})",
        created_at=utcnow(),
    ))
    db.commit()
    return current


def classify_service_failure(excerpt: str, is_oom: bool = False, operator_stopped: bool = False) -> str:
    """Classify systemd service failure root cause from journal excerpt and kernel state."""
    if operator_stopped:
        return "operator_stopped"
    if is_oom:
        return "oom_killed"
    low = (excerpt or "").lower()
    if any(tok in low for tok in _CONFIG_ERROR_TOKENS):
        return "config_error"
    if any(tok in low for tok in _PORT_CONFLICT_TOKENS):
        return "port_conflict"
    return "transient_crash"


def _is_ip_whitelisted(ip_str: str, srv: Server, extra_whitelist: list[str]) -> bool:
    """Return True if IP is loopback, link-local, server's own IP, or in admin whitelist."""
    try:
        addr = ipaddress.ip_address(ip_str.strip())
    except ValueError:
        return True  # Never attempt to block malformed IP strings

    if addr.is_loopback or addr.is_link_local or addr.is_multicast or addr.is_unspecified:
        return True

    if srv.ip_address:
        try:
            if addr == ipaddress.ip_address(srv.ip_address.strip()):
                return True
        except ValueError:
            pass

    for entry in extra_whitelist:
        try:
            if addr in ipaddress.ip_network(entry, strict=False):
                return True
        except ValueError:
            continue
    return False


def _recent_autofix_commands(db: Session, server_id: int, action: str, since: datetime) -> list[Command]:
    return (
        db.query(Command)
        .filter(
            Command.server_id == server_id,
            Command.action == action,
            Command.issued_by.like("System (Auto-Fix)%") | Command.issued_by.like("Auto-Fix (%"),
            Command.created_at >= since,
        )
        .order_by(desc(Command.id))
        .all()
    )


def evaluate_auto_fix_plan(
    db: Session,
    srv: Server,
    key: str,
    context: Optional[dict[str, Any]],
    now: datetime,
    policy: Optional[dict[str, Any]] = None,
    operator_stopped: bool = False,
    is_oom: bool = False,
    journal_excerpt: str = "",
) -> dict[str, Any]:
    """Build a deterministic remediation plan and safety verdict for an active incident."""
    if policy is None:
        policy = get_auto_fix_policy(db)

    ctx = context if isinstance(context, dict) else {}

    def _plan(
        status: Optional[str],
        category: Optional[str] = None,
        root_cause: str = "",
        reason: str = "",
        actions: Optional[list[dict[str, Any]]] = None,
        summary: str = "",
        attempts: int = 0,
        max_attempts: int = 0,
    ) -> dict[str, Any]:
        return {
            "status": status,
            "category": category,
            "root_cause": root_cause,
            "reason": reason,
            "actions": actions or [],
            "summary": summary,
            "attempts": attempts,
            "max_attempts": max_attempts,
        }

    if not policy.get("enabled", True):
        return _plan(None)

    # Global maintenance / offline gate
    maint_dt = naive_utc(getattr(srv, "maintenance_until", None))
    is_maint_flag = getattr(srv, "is_maintenance", 0) in (1, True)
    if (is_maint_flag and maint_dt is None) or (maint_dt and maint_dt > now):
        return _plan("skipped", reason="Server is in Maintenance Mode")

    host_auto_enabled = bool(getattr(srv, "auto_fix_enabled", 0))
    host_online = _is_server_online(srv, now)

    # 1. Service Down Playbook
    if key.startswith("service_down:"):
        mode = policy["modes"].get("service_down", "auto")
        if mode == "off":
            return _plan(None)
        svc_name = key.split(":", 1)[1].replace(".service", "").strip().lower()
        root_cause = classify_service_failure(journal_excerpt, is_oom=is_oom, operator_stopped=operator_stopped)

        if root_cause == "operator_stopped":
            return _plan("skipped", "service_down", root_cause, "Service was intentionally stopped by operator")
        if svc_name in _NON_FIXABLE_DB_SERVICES:
            return _plan("blocked", "service_down", "stateful_database", f"Database '{svc_name}' is excluded from Auto-Fix restarts to protect data integrity")
        if svc_name in _NON_FIXABLE_CORE_SERVICES or svc_name.startswith("systemd-"):
            return _plan("blocked", "service_down", "core_os_unit", f"Core OS unit '{svc_name}' is excluded from Auto-Fix restart")
        if root_cause == "config_error":
            return _plan("blocked", "service_down", root_cause, f"Config or permission error in '{svc_name}' logs; fix config before restarting")
        if root_cause == "port_conflict":
            return _plan("blocked", "service_down", "port_conflict", f"Port conflict for '{svc_name}'; check Listening Ports before restarting")

        win_mins = int(policy.get("service_window_minutes", 15))
        max_att = int(policy.get("service_max_attempts", 2))
        cd_secs = int(policy.get("service_cooldown_seconds", 120))
        recent_cmds = _recent_autofix_commands(db, srv.id, "restart", now - timedelta(minutes=win_mins))
        matching: list[Command] = []
        for c in recent_cmds:
            try:
                cp = json.loads(c.params) if isinstance(c.params, str) else (c.params or {})
                if str(cp.get("service_name") or "").replace(".service", "").strip().lower() == svc_name:
                    matching.append(c)
            except Exception:
                continue

        for c in matching:
            c_at = naive_utc(c.created_at)
            if c.status in ("pending", "executing") and c_at and c_at >= now - timedelta(seconds=cd_secs):
                return _plan(
                    "executing" if c.status == "executing" else "queued",
                    "service_down", root_cause,
                    f"Restart for '{svc_name}' is currently {c.status}",
                    [{"action": "restart", "params": {"service_name": svc_name}}],
                    f"Restart service {svc_name}",
                    len(matching), max_att,
                )
            if c_at and c_at >= now - timedelta(seconds=cd_secs) and root_cause != "oom_killed":
                return _plan(
                    "suggested", "service_down", root_cause,
                    f"Cooldown active ({cd_secs}s between restart attempts)",
                    [{"action": "restart", "params": {"service_name": svc_name}}],
                    f"Restart service {svc_name}",
                    len(matching), max_att,
                )

        if len(matching) >= max_att:
            return _plan(
                "tripped", "service_down", root_cause,
                f"Auto-Fix paused: {len(matching)}/{max_att} restarts failed in {win_mins}m",
                [{"action": "restart", "params": {"service_name": svc_name}}],
                f"Force restart service {svc_name}",
                len(matching), max_att,
            )

        action_list = [{"action": "restart", "params": {"service_name": svc_name}}]
        summary = f"Restart service {svc_name}"
        if root_cause == "oom_killed":
            return _plan(
                "suggested", "service_down", root_cause,
                f"'{svc_name}' was killed by OOM; manual restart recommended",
                action_list, summary, len(matching), max_att,
            )

        if mode == "auto" and host_auto_enabled and host_online:
            return _plan("auto_ready", "service_down", root_cause, f"Auto-Fix ready to restart '{svc_name}'", action_list, summary, len(matching), max_att)
        return _plan("suggested", "service_down", root_cause, f"Ready to restart '{svc_name}'", action_list, summary, len(matching), max_att)

    # 2. Failed Logins (SSH Brute-Force) Playbook
    if key == "failed_logins":
        mode = policy["modes"].get("failed_logins", "suggest")
        if mode == "off":
            return _plan(None)
        src_ips = ctx.get("source_ips") or {}
        if not isinstance(src_ips, dict) or not src_ips:
            return _plan("skipped", "failed_logins", "no_source_ips", "No source IP telemetry available")

        threshold = int(policy.get("ssh_block_threshold", 10))
        eff_threshold = threshold
        max_ips = int(policy.get("ssh_max_ips_per_cycle", 5))
        whitelist = policy.get("ip_whitelist") or []

        recent_blocks = _recent_autofix_commands(db, srv.id, "block_ip", now - timedelta(minutes=30))
        already_blocked: set[str] = set()
        in_flight_ips: set[str] = set()
        for c in recent_blocks:
            if c.status == "failed":
                continue
            try:
                cp = json.loads(c.params) if isinstance(c.params, str) else (c.params or {})
                bip = str(cp.get("ip") or "").strip()
                if bip:
                    already_blocked.add(bip)
                    if c.status in ("pending", "executing"):
                        in_flight_ips.add(bip)
            except Exception:
                continue

        candidates: list[tuple[str, int]] = []
        for ip_k, cnt_v in src_ips.items():
            ip_s = str(ip_k).strip()
            try:
                cnt = int(cnt_v)
            except (TypeError, ValueError):
                continue
            if cnt < eff_threshold:
                continue
            if _is_ip_whitelisted(ip_s, srv, whitelist):
                continue
            if ip_s in already_blocked:
                continue
            candidates.append((ip_s, cnt))

        candidates.sort(key=lambda x: x[1], reverse=True)
        targets = [ip for ip, _ in candidates[:max_ips]]

        if not targets:
            if in_flight_ips:
                return _plan("queued", "failed_logins", "ssh_brute_force", f"Blocking {len(in_flight_ips)} offending IP(s) via firewall")
            return _plan("skipped", "failed_logins", "no_eligible_ips", "No non-whitelisted IPs exceed block threshold")

        actions = [{"action": "block_ip", "params": {"ip": ip, "reason": "Auto-Fix SSH brute-force"}} for ip in targets]
        summary = f"Block {len(targets)} offending IP(s): {', '.join(targets)}"
        if mode == "auto" and host_auto_enabled and host_online:
            return _plan("auto_ready", "failed_logins", "ssh_brute_force", summary, actions, summary)
        return _plan("suggested", "failed_logins", "ssh_brute_force", summary, actions, summary)

    # 3. Disk Usage Playbook (Safe Cleanup Only)
    if key.startswith("disk_usage:"):
        mode = policy["modes"].get("disk_usage", "suggest")
        if mode == "off":
            return _plan(None)
        mount = key.split(":", 1)[1]
        pct = float(ctx.get("pct") or 0.0)
        if pct < 85.0:
            return _plan("skipped", "disk_usage", "below_cleanup_threshold", "Disk usage is below cleanup threshold (<85%)")

        cd_hours = int(policy.get("disk_cooldown_hours", 6))
        recent_clean = _recent_autofix_commands(db, srv.id, "cleanup_disk_safe", now - timedelta(hours=cd_hours))
        mount_clean = []
        for c in recent_clean:
            try:
                cp = json.loads(c.params) if isinstance(c.params, str) else (c.params or {})
                cmount = str(cp.get("mount") or "/").strip()
            except Exception:
                cmount = "/"
            if cmount == mount:
                mount_clean.append(c)
        for c in mount_clean:
            if c.status in ("pending", "executing"):
                return _plan("executing" if c.status == "executing" else "queued", "disk_usage", "disk_full", f"Safe disk cleanup on {mount} is {c.status}", [{"action": "cleanup_disk_safe", "params": {"mount": mount}}], f"Run safe disk cleanup ({mount})")
            return _plan("tripped", "disk_usage", "disk_full_after_cleanup", f"Disk cleanup already ran on {mount} within {cd_hours}h; free space manually or expand disk", [{"action": "cleanup_disk_safe", "params": {"mount": mount}}], f"Re-run safe disk cleanup ({mount})", len(mount_clean), 1)

        actions = [{"action": "cleanup_disk_safe", "params": {"mount": mount}}]
        summary = f"Safe disk cleanup on {mount} (journal vacuum, package cache, stale /tmp)"
        if mode == "auto" and host_auto_enabled and host_online:
            return _plan("auto_ready", "disk_usage", "disk_full", summary, actions, summary, 0, 1)
        return _plan("suggested", "disk_usage", "disk_full", summary, actions, summary, 0, 1)

    # 4. Agent Outdated Playbook (OTA)
    if key == "agent_outdated":
        mode = policy["modes"].get("agent_outdated", "auto")
        if mode == "off":
            return _plan(None)
        if not host_online:
            return _plan("skipped", "agent_outdated", "host_offline", "Server is currently offline")
        from models.server import ServerExtras
        from services.agent_dispatch_service import get_go_agent_binary_meta
        extras = db.query(ServerExtras).filter(ServerExtras.server_id == srv.id).first()
        raw_arch = ((extras.arch if extras else "") or "").strip().lower()
        target_arch = "arm64" if raw_arch in ("arm64", "aarch64") else "amd64"
        _, latest_ver, sha256 = get_go_agent_binary_meta(target_arch)
        ota_params = {"version": latest_ver, "mode": "binary", "binary_sha256": sha256} if (latest_ver and sha256) else {}
        if not ota_params:
            return _plan("skipped", "agent_outdated", "binary_missing", "Agent binary not available on server for OTA")
        active_any_ota = (
            db.query(Command)
            .filter(Command.server_id == srv.id, Command.action == "update_agent", Command.status.in_(["pending", "executing"]))
            .first()
        )
        if active_any_ota:
            return _plan("executing" if active_any_ota.status == "executing" else "queued", "agent_outdated", "version_mismatch", "Agent OTA update in progress", [{"action": "update_agent", "params": ota_params}], "Update pantau-agent via OTA")
        max_ota = int(policy.get("agent_ota_max_attempts_24h", 2))
        recent_ota = _recent_autofix_commands(db, srv.id, "update_agent", now - timedelta(hours=24))
        for c in recent_ota:
            if c.status in ("pending", "executing"):
                return _plan("executing" if c.status == "executing" else "queued", "agent_outdated", "version_mismatch", "Agent OTA update in progress", [{"action": "update_agent", "params": ota_params}], "Update pantau-agent via OTA")
        failed_ota = [c for c in recent_ota if c.status == "failed"]
        if len(failed_ota) >= max_ota:
            return _plan("tripped", "agent_outdated", "ota_failed", f"Agent OTA failed {len(failed_ota)}/{max_ota} times in 24h; manual check required", [{"action": "update_agent", "params": ota_params}], "Retry agent OTA update", len(failed_ota), max_ota)

        actions = [{"action": "update_agent", "params": ota_params}]
        summary = "Update pantau-agent to latest server version"
        if mode == "auto" and host_auto_enabled and host_online:
            return _plan("auto_ready", "agent_outdated", "version_mismatch", summary, actions, summary, len(failed_ota), max_ota)
        return _plan("suggested", "agent_outdated", "version_mismatch", summary, actions, summary, len(failed_ota), max_ota)

    return _plan(None)


def queue_auto_fix_plan(
    db: Session,
    srv: Server,
    key: str,
    plan: dict[str, Any],
    now: datetime,
    actor_label: str = "System (Auto-Fix)",
) -> list[int]:
    """Persist Command entries and AuditLog for an approved or automatic Auto-Fix plan."""
    cmd_ids: list[int] = []
    actions = plan.get("actions") or []
    if not actions:
        return cmd_ids

    for item in actions:
        cmd = Command(
            server_id=srv.id,
            action=str(item["action"]),
            params=json.dumps(item.get("params") or {}),
            issued_by=actor_label,
            status="pending",
            created_at=now,
        )
        db.add(cmd)
        db.flush()
        cmd_ids.append(cmd.id)

    db.add(AuditLog(
        server_id=srv.id,
        username="System" if actor_label.startswith("System") else actor_label.replace("Auto-Fix (", "").rstrip(")"),
        action="auto_fix_triggered",
        target=key,
        result="pending",
        meta=f"{srv.hostname}: {plan.get('summary') or key} ({len(cmd_ids)} command(s) queued by {actor_label})",
        created_at=now,
    ))
    return cmd_ids


def execute_manual_auto_fix(db: Session, user: User, pid: int) -> dict[str, Any]:
    """Validate RBAC and execute a 1-click Auto-Fix remediation for an active incident."""
    if user.is_viewer:
        raise HTTPException(status_code=403, detail="Access denied: Viewer accounts cannot run Auto-Fix")

    prob = db.query(ServerProblem).filter(ServerProblem.id == pid).first()
    if not prob:
        raise HTTPException(status_code=404, detail="Incident not found")
    if prob.resolved_at is not None:
        raise HTTPException(status_code=400, detail="Incident is already resolved")
    if not prob.server_id or not user.can_access_server(prob.server_id):
        raise HTTPException(status_code=403, detail="Access denied for this server")

    srv = db.query(Server).filter(Server.id == prob.server_id).first()
    if not srv:
        raise HTTPException(status_code=404, detail="Target server not found")
    now = utcnow()
    if not _is_server_online(srv, now):
        raise HTTPException(status_code=400, detail="Cannot run Auto-Fix while target server is offline")

    # Granular RBAC check per incident category
    k = prob.key or ""
    if k.startswith("service_down:") and not user.has_perm("can_services"):
        raise HTTPException(status_code=403, detail="Permission 'can_services' is required")
    if k == "failed_logins" and not user.has_perm("can_firewall"):
        raise HTTPException(status_code=403, detail="Permission 'can_firewall' is required")
    if k.startswith("disk_usage:") and not user.has_perm("can_manage_servers"):
        raise HTTPException(status_code=403, detail="Permission 'can_manage_servers' is required")
    if k == "agent_outdated" and not user.has_perm("can_ota"):
        raise HTTPException(status_code=403, detail="Permission 'can_ota' is required")

    try:
        ctx = json.loads(prob.context) if isinstance(prob.context, str) and prob.context else {}
    except Exception:
        ctx = {}

    now = utcnow()
    policy = get_auto_fix_policy(db)
    # Explicit manual runs bypass category 'off' mode so operators can still invoke 1-click remediation.
    modes = dict(policy.get("modes") or {})
    for cat in list(modes.keys()):
        if modes[cat] == "off":
            modes[cat] = "suggest"
    policy = {**policy, "modes": modes}
    plan = evaluate_auto_fix_plan(
        db=db,
        srv=srv,
        key=k,
        context=ctx,
        now=now,
        policy=policy,
        operator_stopped=bool(ctx.get("operator_stopped")),
        is_oom=bool(ctx.get("oom_killed")),
        journal_excerpt=str(ctx.get("journal_excerpt") or ""),
    )

    if plan["status"] == "blocked":
        raise HTTPException(status_code=409, detail=plan["reason"] or "Auto-Fix blocked by safety rule")
    if not plan.get("actions"):
        raise HTTPException(status_code=400, detail=plan.get("reason") or "No Auto-Fix action available for this incident")
    if plan["status"] in ("queued", "executing"):
        return {"ok": True, "status": plan["status"], "message": plan["reason"], "command_ids": []}

    actor_label = f"Auto-Fix ({user.username})"
    cmd_ids = queue_auto_fix_plan(db, srv, k, plan, now, actor_label=actor_label)
    prob.auto_fix_status = "queued"
    prob.auto_fix_meta = json.dumps({
        "category": plan["category"],
        "root_cause": plan["root_cause"],
        "reason": plan["reason"],
        "summary": plan["summary"],
        "attempts": plan["attempts"] + 1,
        "max_attempts": plan["max_attempts"],
        "command_ids": cmd_ids,
        "triggered_by": user.username,
        "triggered_at": now.isoformat(),
    })
    db.commit()
    return {
        "ok": True,
        "status": "queued",
        "command_ids": cmd_ids,
        "summary": plan["summary"],
        "message": f"Auto-Fix queued: {plan['summary']}",
    }
