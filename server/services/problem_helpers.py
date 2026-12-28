"""Threshold configuration, maintenance sync, host reachability, and auto-heal helpers."""

import json
import logging
import re
import socket
import subprocess
from datetime import datetime, timedelta
from core.time_utils import utcnow, naive_utc
from typing import Optional
from fastapi import HTTPException
from sqlalchemy import desc
from sqlalchemy.orm import Session
from config import settings
from models.server import Server, Service, SystemSnapshot
from models.problem import ServerProblem
from models.command import Command
from models.fim import FIMPath
from models.misc import AuditLog, SystemSetting

logger = logging.getLogger("pantau.problem_helpers")

DEFAULT_THRESHOLDS = {
    "cpu_warn": 85.0,
    "cpu_average": 90.0,
    "cpu_high": 95.0,
    "ram_warn": 85.0,
    "ram_average": 90.0,
    "ram_high": 95.0,
    "disk_warn": 90.0,
    "disk_average": 92.5,
    "disk_high": 95.0,
    "swap_warn": 80.0,
    "swap_average": 86.0,
    "swap_high": 92.0,
    "ssh_fail_warn": 5,
    "ssh_fail_average": 12,
}

_LEGACY_THRESHOLD_ALIASES = {
    "cpu_warning": "cpu_warn", "cpu_critical": "cpu_average", "cpu_danger": "cpu_high",
    "ram_warning": "ram_warn", "ram_critical": "ram_average", "ram_danger": "ram_high",
    "disk_warning": "disk_warn", "disk_critical": "disk_average", "disk_danger": "disk_high",
    "swap_warning": "swap_warn", "swap_critical": "swap_average", "swap_danger": "swap_high",
    "ssh_warning": "ssh_fail_warn", "ssh_average": "ssh_fail_average",
    "ssh_danger": "ssh_fail_average", "ssh_fail_danger": "ssh_fail_average",
}


def _normalize_threshold_dict(raw: dict) -> dict:
    """Map legacy *_danger/*_critical/*_warning threshold keys to canonical *_high/*_average/*_warn."""
    normalized = dict(raw)
    for src_k, dst_k in _LEGACY_THRESHOLD_ALIASES.items():
        if src_k in normalized and dst_k not in normalized:
            normalized[dst_k] = normalized[src_k]
    return normalized

SENSITIVE_FIM_PATHS = (
    "/etc/sudoers",
    "/etc/passwd",
    "/etc/shadow",
    "/etc/ssh/sshd_config",
    "authorized_keys",
)


VALID_ENVIRONMENTS = ("production_core", "production_standard", "non_production")


def normalize_environment(value: object, default: str = "production_core") -> str:
    """Normalize asset environment to production_core, production_standard, or non_production."""
    raw = str(value or "").strip().lower()
    if raw in VALID_ENVIRONMENTS:
        return raw
    return default


def cap_severity_for_env(base_sev: str, environment: str) -> str:
    """Apply uniform Environment cap (production_core, production_standard, non_production)."""
    if base_sev == "info":
        return "info"
    env = normalize_environment(environment)
    if env == "production_core":
        return base_sev
    if env == "production_standard":
        return "average" if base_sev == "high" else base_sev
    return "warning"


def is_sensitive_fim_path(path: str) -> bool:
    """Return True if a FIM path affects OS privilege, authentication, or SSH access."""
    low = str(path or "").strip().lower()
    return any(tok in low for tok in SENSITIVE_FIM_PATHS)

_RETENTION_LIMITS = {
    "login_attempts_days": 1,
    "audit_logs_days": 365,
    "commands_days": 180,
    "log_requests_days": 30,
    "resolved_problems_days": 30,
}

OS_CORE_SERVICES = {
    "sshd", "ssh", "systemd-resolved", "systemd-resolve", "ufw", "docker", "zabbix-agent2",
}

APP_CORE_SERVICES = {
    "nginx", "mariadb", "mysql", "postgresql", "apache2", "caddy", "haproxy",
    "redis", "redis-server", "php-fpm", "php8.1-fpm", "php8.2-fpm", "php8.3-fpm", "php8.4-fpm",
}

CRITICAL_SERVICES = OS_CORE_SERVICES | APP_CORE_SERVICES

_SERVICE_ALIASES = {
    "ssh": ("ssh", "sshd"),
    "sshd": ("ssh", "sshd"),
    "mysql": ("mysql", "mariadb"),
    "mariadb": ("mysql", "mariadb"),
    "redis": ("redis", "redis-server"),
    "redis-server": ("redis", "redis-server"),
    "systemd-resolved": ("systemd-resolved", "systemd-resolve"),
    "systemd-resolve": ("systemd-resolved", "systemd-resolve"),
}

_NON_DAEMON_UNITS = frozenset({
    "motd-news", "logrotate", "certbot", "dphys-swapfile", "cockpit-tls",
    "apt-daily", "apt-daily-upgrade", "fstrim", "man-db", "e2scrub_all",
    "phpsessionclean", "dpkg-db-backup", "sysstat-collect", "sysstat-summary",
    "ua-timer", "systemd-tmpfiles-clean", "fwupd-refresh",
    "smtpd", "smtp", "http", "https",
})


def _parse_ver_tuple(ver: str) -> tuple[int, ...]:
    nums = [int(x) for x in re.findall(r"\d+", str(ver or ""))]
    return tuple(nums) if nums else (0,)


def _is_agent_outdated(agent_ver: str, app_ver: str) -> bool:
    if not agent_ver or not app_ver:
        return False
    return _parse_ver_tuple(agent_ver) < _parse_ver_tuple(app_ver)


def get_global_thresholds(db: Session) -> dict:
    """Fetch global incident thresholds from SystemSetting with factory defaults fallback."""
    try:
        row = db.query(SystemSetting).filter(SystemSetting.key == "thresholds").first()
        if row and row.value:
            data = _normalize_threshold_dict(json.loads(row.value))
            res = dict(DEFAULT_THRESHOLDS)
            for k in res:
                if k in data and data[k] is not None and str(data[k]).strip() != "":
                    try:
                        res[k] = int(data[k]) if "fail" in k else float(data[k])
                    except (ValueError, TypeError):
                        pass
            return res
    except Exception:
        logger.debug("Invalid/missing global threshold store; using factory defaults", exc_info=True)
    return dict(DEFAULT_THRESHOLDS)


def get_server_thresholds(srv: Server, db: Session) -> dict:
    """Merge per-server custom_thresholds on top of global thresholds."""
    th = get_global_thresholds(db)
    raw = getattr(srv, "custom_thresholds", None)
    if raw:
        try:
            custom = json.loads(raw) if isinstance(raw, str) else raw
            if isinstance(custom, dict):
                custom = _normalize_threshold_dict(custom)
                for k in th:
                    if k in custom and custom[k] is not None and str(custom[k]).strip() != "":
                        try:
                            th[k] = int(custom[k]) if "fail" in k else float(custom[k])
                        except (ValueError, TypeError):
                            pass
        except Exception:
            logger.debug("Invalid per-server threshold JSON; keeping global defaults", exc_info=True)
    return th


def sync_maintenance_state(srv: Server, now: Optional[datetime] = None) -> bool:
    """Clear expired maintenance window on Server and return True if currently in active maintenance."""
    if not getattr(srv, "is_maintenance", 0):
        return False
    ref_now = now or utcnow()
    m_until = getattr(srv, "maintenance_until", None)
    if m_until and m_until < ref_now:
        srv.is_maintenance = 0
        srv.maintenance_until = None
        srv.maintenance_reason = None
        return False
    return True


def _has_recent_pantau_action(
    db: Session,
    srv: Server,
    now: datetime,
    actions: tuple[str, ...],
    window_seconds: int = 180,
) -> bool:
    """Return True if Pantau Server has an active or recent internal/authorized command for this host."""
    try:
        cutoff = now - timedelta(seconds=window_seconds)
        active_cutoff = now - timedelta(minutes=15)
        cmd = (
            db.query(Command.id)
            .filter(
                Command.server_id == srv.id,
                Command.action.in_(list(actions)),
                (Command.status.in_(["pending", "executing"]) & (Command.created_at >= active_cutoff))
                | (Command.created_at >= cutoff),
            )
            .first()
        )
        return cmd is not None
    except Exception:
        return False


def _parse_cmd_target_service(params_raw: object) -> str:
    """Extract normalized service/unit name from Command.params JSON."""
    if isinstance(params_raw, dict):
        data = params_raw
    elif isinstance(params_raw, str) and params_raw.strip():
        try:
            data = json.loads(params_raw)
        except Exception:
            data = {}
    else:
        data = {}
    if not isinstance(data, dict):
        return ""
    raw = data.get("service_name") or data.get("unit") or data.get("service") or ""
    return str(raw).replace(".service", "").strip().lower()


def _was_pantau_self_action_window(
    db: Session,
    server_id: int,
    started_at: datetime | None,
    ended_at: datetime | None,
    actions: tuple[str, ...] = (
        "update_agent",
        "restart_agent",
        "restart_service",
        "start_service",
        "reload_service",
        "reboot_host",
        "poweroff_host",
        "auto_fix",
    ),
    target_service: Optional[str] = None,
    near_start_only: bool = False,
) -> bool:
    """Return True if a matching Pantau-initiated command caused/overlapped the incident window."""
    if not server_id or not started_at:
        return False
    try:
        start_naive = naive_utc(started_at)
        win_start = start_naive - timedelta(seconds=180)
        end_ref = start_naive if near_start_only else (naive_utc(ended_at) if ended_at else start_naive)
        win_end = end_ref + timedelta(seconds=60)
        time_cond = (Command.created_at >= win_start) & (Command.created_at <= win_end)
        if not near_start_only:
            active_cutoff = utcnow() - timedelta(minutes=15)
            time_cond = (Command.status.in_(["pending", "executing"]) & (Command.created_at >= active_cutoff)) | time_cond

        cmds = (
            db.query(Command)
            .filter(
                Command.server_id == server_id,
                Command.action.in_(list(actions)),
                time_cond,
            )
            .all()
        )
        if not cmds:
            return False
        if not target_service:
            return True

        svc_clean = target_service.replace(".service", "").strip().lower()
        svc_aliases = set(_SERVICE_ALIASES.get(svc_clean, (svc_clean,)))
        host_wide_actions = {"reboot_host", "poweroff_host", "update_agent", "restart_agent"}
        for cmd in cmds:
            act = str(cmd.action or "").strip().lower()
            if act in host_wide_actions:
                return True
            cmd_svc = _parse_cmd_target_service(getattr(cmd, "params", None))
            if cmd_svc and (cmd_svc in svc_aliases or svc_clean in _SERVICE_ALIASES.get(cmd_svc, (cmd_svc,))):
                return True
        return False
    except Exception:
        return False


def _get_recent_host_power_cmd(db: Session, srv: Server, now: datetime) -> Optional[Command]:
    """Check if an operator intentionally rebooted or powered off this host within the last 30 minutes."""
    try:
        cutoff = now - timedelta(minutes=30)
        last_cmd = (
            db.query(Command)
            .filter(
                Command.server_id == srv.id,
                Command.action.in_(["poweroff_host", "reboot_host"]),
                Command.created_at >= cutoff,
            )
            .order_by(desc(Command.id))
            .first()
        )
        if last_cmd and last_cmd.created_at:
            ls_time = naive_utc(srv.last_seen)
            if ls_time is None or last_cmd.created_at >= ls_time - timedelta(seconds=60):
                return last_cmd
    except Exception:
        logger.debug("Power-command lookup failed; treating as none", exc_info=True)
    return None


def _suppress_dependent_incidents_on_offline(db: Session, srv: Server, now: datetime):
    """Close open service_down and resource incidents when host is offline to prevent alert storms."""
    open_deps = db.query(ServerProblem).filter(
        ServerProblem.server_id == srv.id,
        ServerProblem.resolved_at.is_(None),
    ).all()
    for p in open_deps:
        if p.key == "agent_stale" or p.key.startswith("probe_failed:") or p.probe_id is not None:
            continue
        if p.key.startswith(("service_down:", "svc_no_data:", "cpu_", "ram_", "swap_", "disk_")):
            p.resolved_at = now
            p.updated_at = now
            p.resolved_note = "server_offline"


def _probe_host_reachability(ip_addr: Optional[str]) -> tuple[bool, bool]:
    """Quickly test TCP/22 (SSH) and ICMP Ping reachability for a stale host."""
    if not ip_addr or str(ip_addr).strip() in ("", "-", "0.0.0.0"):
        return False, False
    host = str(ip_addr).strip()
    tcp_ok = False
    try:
        with socket.create_connection((host, 22), timeout=1.5):
            tcp_ok = True
    except OSError:
        tcp_ok = False
    if tcp_ok:
        return True, True
    ping_ok = False
    try:
        res = subprocess.run(
            ["ping", "-c", "1", "-W", "1", host],
            capture_output=True,
            timeout=2,
        )
        ping_ok = res.returncode == 0
    except Exception:
        ping_ok = False
    return tcp_ok, ping_ok


def _extract_journal_root_cause(excerpt: str) -> str:
    """Extract the most informative error line from a systemd journal excerpt."""
    if not excerpt:
        return ""
    lines = [ln.strip() for ln in str(excerpt).splitlines() if ln.strip()]
    if not lines:
        return ""
    err_tokens = (
        "error", "failed", "fatal", "panic", "cannot", "address already in use",
        "permission denied", "oom", "killed", "refused", "syntax", "exception",
    )
    for ln in reversed(lines):
        low = ln.lower()
        if any(tok in low for tok in err_tokens):
            return ln[:220]
    return lines[-1][:220]


def validate_and_save_thresholds(db: Session, body: dict, actor_username: str) -> dict:
    """Validate threshold ordering/bounds and persist atomically to SystemSetting."""
    normalized_body = _normalize_threshold_dict(body)

    new_th = {}
    float_keys = [
        "cpu_warn", "cpu_average", "cpu_high",
        "ram_warn", "ram_average", "ram_high",
        "disk_warn", "disk_average", "disk_high",
        "swap_warn", "swap_average", "swap_high",
    ]
    int_keys = ["ssh_fail_warn", "ssh_fail_average"]

    for k in float_keys:
        if k in normalized_body and normalized_body[k] is not None:
            try:
                val = float(normalized_body[k])
                if not (1.0 <= val <= 100.0):
                    raise HTTPException(status_code=400, detail=f"Threshold {k} must be between 1 and 100.")
                new_th[k] = val
            except (ValueError, TypeError):
                raise HTTPException(status_code=400, detail=f"Invalid numeric value for threshold {k}.")

    for k in int_keys:
        if k in normalized_body and normalized_body[k] is not None:
            try:
                val = int(normalized_body[k])
                if val < 1:
                    raise HTTPException(status_code=400, detail=f"Threshold {k} must be at least 1.")
                new_th[k] = val
            except (ValueError, TypeError):
                raise HTTPException(status_code=400, detail=f"Invalid integer value for threshold {k}.")

    current_th = get_global_thresholds(db)
    merged = dict(current_th)
    merged.update(new_th)

    trios = [
        ("cpu_warn", "cpu_average", "cpu_high", "CPU Load"),
        ("ram_warn", "ram_average", "ram_high", "Memory / RAM Usage"),
        ("disk_warn", "disk_average", "disk_high", "Disk Usage"),
        ("swap_warn", "swap_average", "swap_high", "Swap Usage"),
    ]
    for w_k, a_k, d_k, lbl in trios:
        w_val, a_val, d_val = merged[w_k], merged[a_k], merged[d_k]
        if not (w_val <= a_val <= d_val):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid threshold ordering for {lbl}: Warning ({w_val:.0f}%) <= Average ({a_val:.0f}%) <= High ({d_val:.0f}%).",
            )
    if merged["ssh_fail_warn"] > merged["ssh_fail_average"]:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid SSH failure threshold ordering: Warning ({merged['ssh_fail_warn']}) <= Average ({merged['ssh_fail_average']}).",
        )

    row = db.query(SystemSetting).filter(SystemSetting.key == "thresholds").first()
    if not row:
        row = SystemSetting(key="thresholds", value=json.dumps(merged), updated_at=utcnow())
        db.add(row)
    else:
        row.value = json.dumps(merged)
        row.updated_at = utcnow()

    db.add(AuditLog(
        username=actor_username,
        action="settings_update",
        target="Global Incident Thresholds",
        result="success",
        created_at=utcnow(),
    ))
    db.commit()
    return merged


