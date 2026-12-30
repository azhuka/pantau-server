import json
import logging
import re
import threading
from datetime import datetime, timedelta
from core.time_utils import SERVER_STARTED_AT, utcnow, naive_utc, utc_timestamp, is_within_server_startup_grace
from typing import Optional
from sqlalchemy import desc, text
from sqlalchemy.orm import Session
from config import settings
from models.server import Server, Service, SystemSnapshot
from models.problem import ServerProblem
from models.command import Command, LogRequest
from models.fim import FIMPath
from models.misc import AuditLog, SystemSetting
from services.problem_helpers import (
    DEFAULT_THRESHOLDS,
    _RETENTION_LIMITS,
    CRITICAL_SERVICES,
    _SERVICE_ALIASES,
    _NON_DAEMON_UNITS,
    _parse_ver_tuple,
    _is_agent_outdated,
    get_global_thresholds,
    get_server_thresholds,
    cap_severity_for_env,
    is_sensitive_fim_path,
    normalize_environment,
    sync_maintenance_state,
    _has_recent_pantau_action,
    _was_pantau_self_action_window,
    _get_recent_host_power_cmd,
    _suppress_dependent_incidents_on_offline,
    _probe_host_reachability,
    _extract_journal_root_cause,
)
from services.auto_fix_service import (
    evaluate_auto_fix_plan,
    get_auto_fix_policy,
    queue_auto_fix_plan,
)

logger = logging.getLogger("pantau.problem")
_stale_eval_lock = threading.Lock()
_service_restart_tracker: dict[tuple[int, str], dict] = {}
_restart_tracker_loaded = False


def _load_restart_tracker(db: Session) -> None:
    """Load persisted service restart counts once into memory so flapping survives restarts."""
    global _restart_tracker_loaded
    if _restart_tracker_loaded:
        return
    _restart_tracker_loaded = True
    try:
        row = db.query(SystemSetting).filter(SystemSetting.key == "service_restart_tracker").first()
        if not row or not row.value:
            return
        raw = json.loads(row.value)
        if not isinstance(raw, dict):
            return
        for k_str, val in raw.items():
            if not isinstance(val, dict) or ":" not in k_str:
                continue
            sid_s, svc = k_str.split(":", 1)
            events = []
            for ts_s in (val.get("events") or []):
                try:
                    events.append(datetime.fromisoformat(ts_s))
                except (ValueError, TypeError):
                    pass
            _service_restart_tracker[(int(sid_s), svc)] = {
                "last_n": int(val.get("last_n") or 0),
                "events": events,
            }
    except Exception:
        logger.debug("Failed loading service_restart_tracker", exc_info=True)


def _save_restart_tracker(db: Session, now: datetime) -> None:
    """Persist sliding-window restart tracker to SystemSetting when state changes."""
    try:
        cutoff = now - timedelta(minutes=10)
        payload = {
            f"{sid}:{svc}": {
                "last_n": rec["last_n"],
                "events": [ts.isoformat() for ts in rec["events"] if ts >= cutoff],
            }
            for (sid, svc), rec in _service_restart_tracker.items()
        }
        row = db.query(SystemSetting).filter(SystemSetting.key == "service_restart_tracker").first()
        encoded = json.dumps(payload)
        if not row:
            db.add(SystemSetting(key="service_restart_tracker", value=encoded, updated_at=now))
        else:
            row.value = encoded
            row.updated_at = now
    except Exception:
        logger.debug("Failed saving service_restart_tracker", exc_info=True)


def _track_service_flapping(
    server_id: int,
    svc_name: str,
    n_restarts: int,
    now: datetime,
    suppressed: bool,
    db: Optional[Session] = None,
) -> int:
    """Return recent restart count within a 10m sliding window; 0 if stable or suppressed."""
    if db is not None:
        _load_restart_tracker(db)
    key = (server_id, svc_name)
    rec = _service_restart_tracker.get(key)
    if rec is None or n_restarts < rec["last_n"]:
        _service_restart_tracker[key] = {"last_n": n_restarts, "events": []}
        if db is not None:
            _save_restart_tracker(db, now)
        return 0
    delta = n_restarts - rec["last_n"]
    rec["last_n"] = n_restarts
    cutoff = now - timedelta(minutes=10)
    events = [ts for ts in rec["events"] if ts >= cutoff]
    if delta > 0 and not suppressed:
        events.extend([now] * min(delta, 20))
    rec["events"] = events
    if delta != 0 and db is not None:
        _save_restart_tracker(db, now)
    return len(events)

def _collect_pre_offline_signals(db: Session, srv: Server) -> list[str]:
    """Extract measurable high-pressure telemetry signals recorded right before disconnect."""
    snap = (
        db.query(SystemSnapshot)
        .filter(SystemSnapshot.server_id == srv.id)
        .order_by(desc(SystemSnapshot.timestamp))
        .first()
    )
    if not snap:
        return []
    signals: list[str] = []
    if snap.mem_total and snap.mem_total > 0 and snap.mem_used is not None:
        ram_pct = (float(snap.mem_used) / float(snap.mem_total)) * 100.0
        if ram_pct >= 92.0:
            signals.append(f"RAM was at {ram_pct:.1f}% before disconnect (possible OOM freeze).")
    if snap.swap_total and snap.swap_total > 0 and snap.swap_used is not None:
        swap_pct = (float(snap.swap_used) / float(snap.swap_total)) * 100.0
        if swap_pct >= 90.0:
            signals.append(f"Swap was at {swap_pct:.1f}% before disconnect (heavy memory pressure).")
    if snap.cpu is not None and float(snap.cpu) >= 95.0:
        signals.append(f"CPU load was at {float(snap.cpu):.1f}% before disconnect.")
    if snap.disks:
        try:
            disks = json.loads(snap.disks)
            if isinstance(disks, list):
                for d in disks:
                    if not isinstance(d, dict):
                        continue
                    pct = float(d.get("pct") or d.get("used_percent") or d.get("percent") or 0.0)
                    mount = d.get("mount") or d.get("mounted_on") or "/"
                    if pct >= 95.0:
                        signals.append(f"Disk {mount} was at {pct:.1f}% before disconnect (possible I/O stall).")
                        break
        except Exception:
            logger.debug("Failed to parse pre-offline disks JSON for server %s", srv.id, exc_info=True)
    return signals


def check_server_stale(db: Session, srv: Server, now: datetime = None):
    """
    Evaluate whether a monitored client node is silent/offline (agent_stale).
    - Operator-initiated reboot/poweroff -> warning.
    - Production Core (`production_core`): average at 60s, high at 180s.
    - Production Standard (`production_standard`): average at 60s, never high.
    - Non-Production (`non_production`): warning, never escalates.
    """
    if now is None:
        now = utcnow()

    if sync_maintenance_state(srv, now):
        return
    # Caller (process_telemetry_report) commits the full unit of work atomically.

    ls = naive_utc(srv.last_seen)
    if ls is None:
        return
    sec_silent = (now - ls).total_seconds()
    env_val = normalize_environment(getattr(srv, "environment", None))

    active_stale_rows = (
        db.query(ServerProblem)
        .filter(
            ServerProblem.server_id == srv.id,
            ServerProblem.key == "agent_stale",
            ServerProblem.resolved_at.is_(None),
        )
        .order_by(ServerProblem.id.asc())
        .all()
    )
    existing_stale = active_stale_rows[0] if active_stale_rows else None
    for dup in active_stale_rows[1:]:
        dup.resolved_at = now
        dup.updated_at = now
        dup.resolved_note = "dedup"

    if sec_silent >= 60.0:
        if existing_stale is None and (is_within_server_startup_grace(now, 120) or (ls and ls < SERVER_STARTED_AT and (now - SERVER_STARTED_AT).total_seconds() < 120)):
            return
        if sec_silent < 240.0 and existing_stale is None and _has_recent_pantau_action(db, srv, now, ("update_agent", "restart_agent"), window_seconds=240):
            return
        dur_mins = max(1, int(sec_silent // 60))
        dur_txt = f"{dur_mins}m"
        power_cmd = _get_recent_host_power_cmd(db, srv, now)

        if power_cmd:
            op_by = (power_cmd.issued_by or "operator").upper()
            sev = "info"
            if power_cmd.action == "reboot_host":
                msg = f"Host rebooting by operator ({op_by})"
                tip = f"Host is rebooting (initiated by {op_by})."
                reason = "operator_reboot"
                cause = f"Operator {op_by} initiated a host reboot."
                impact = "Host services are temporarily unavailable until boot completes."
            else:
                msg = f"Host powered off by operator ({op_by})"
                tip = f"Host was powered off by {op_by}."
                reason = "operator_poweroff"
                cause = f"Operator {op_by} powered off this host."
                impact = "All workloads on this host are stopped until powered back on."
            diag_ctx = {
                "offline_reason": reason,
                "tcp_reachable": False,
                "ping_reachable": False,
                "pre_offline_signals": [],
                "probable_cause": cause,
                "impact": impact,
                "remediation": tip,
            }
        else:
            should_probe = (
                existing_stale is None
                or existing_stale.updated_at is None
                or (now - existing_stale.updated_at).total_seconds() >= 30.0
            )
            prev_ctx = {}
            if existing_stale and existing_stale.context:
                try:
                    parsed_ctx = json.loads(existing_stale.context)
                    if isinstance(parsed_ctx, dict):
                        prev_ctx = parsed_ctx
                except Exception:
                    prev_ctx = {}

            if should_probe:
                tcp_ok, ping_ok = _probe_host_reachability(getattr(srv, "ip_address", None))
            else:
                tcp_ok = bool(prev_ctx.get("tcp_reachable")) or (
                    existing_stale is not None and "Host Reachable" in (existing_stale.message or "")
                )
                ping_ok = bool(prev_ctx.get("ping_reachable")) or tcp_ok

            pre_signals = prev_ctx.get("pre_offline_signals") if (prev_ctx and not should_probe) else _collect_pre_offline_signals(db, srv)

            if tcp_ok:
                sev = cap_severity_for_env("average", env_val)
                msg = f"Agent Down (> {dur_txt})"
                tip = (
                    "Host and SSH are reachable, but pantau-agent stopped reporting. "
                    "Check daemon: sudo systemctl status pantau-agent && sudo journalctl -u pantau-agent -n 30"
                )
                reason = "agent_down"
                cause = "Host OS and SSH are up, but pantau-agent stopped reporting or outbound traffic to port 8400 is blocked."
                impact = "Live telemetry, incident detection, and remote actions are paused even though the host OS is still running."
            elif ping_ok:
                sev = cap_severity_for_env("average", env_val)
                msg = f"SSH Unreachable (> {dur_txt})"
                tip = (
                    "Host replies to ping, but SSH is unreachable. "
                    "Check host firewall rules, sshd service, or inspect hypervisor console for OS freeze."
                )
                reason = "ssh_unreachable"
                cause = "Network interface responds to Ping, but SSH/TCP port is closed, filtered by firewall, or OS user-space is unresponsive."
                impact = "Remote SSH management and agent telemetry are blocked while the host network stack still replies to ICMP."
            elif env_val == "production_core":
                sev = "high" if sec_silent >= 180.0 else "average"
                msg = f"Server Offline (> {dur_txt})"
                tip = "Host is unreachable via ping and SSH. Check the hypervisor console (Proxmox), power, firewall, or network."
                reason = "network_or_host_down"
                cause = "Host failed ping and SSH checks; likely network loss, power-off, or firewall block."
                impact = "Production Core host is completely unreachable; all hosted services are likely down."
            elif env_val == "production_standard":
                sev = "average"
                msg = f"Server Offline (> {dur_txt})"
                tip = "Production Standard host is unreachable via ping and SSH. Check the hypervisor console or network."
                reason = "network_or_host_down"
                cause = "Host failed ping and SSH checks; likely network outage, shutdown, or firewall block."
                impact = "Production Standard host is unreachable from the monitoring server."
            else:
                sev = "warning"
                msg = f"Server Offline (> {dur_txt})"
                tip = "Non-production host is unreachable via ping and SSH. Check VM power state or network."
                reason = "network_or_host_down"
                cause = "Non-production host failed ping and SSH checks."
                impact = "Staging/test workloads on this host are unreachable."

            if pre_signals:
                cause = f"{cause} Pre-disconnect telemetry: {' '.join(pre_signals)}"

            diag_ctx = {
                "offline_reason": reason,
                "tcp_reachable": tcp_ok,
                "ping_reachable": ping_ok,
                "pre_offline_signals": pre_signals,
                "probable_cause": cause,
                "impact": impact,
                "remediation": tip,
            }

        ctx_json = json.dumps(diag_ctx, ensure_ascii=False)
        if existing_stale:
            old_sev = existing_stale.severity
            existing_stale.severity = sev
            existing_stale.message = msg
            existing_stale.tip = tip
            existing_stale.context = ctx_json
            existing_stale.last_active_at = now
            if should_probe or old_sev != sev:
                existing_stale.updated_at = now
            if old_sev != sev:
                existing_stale.ai_status = None
                existing_stale.ai_analysis = None
                existing_stale.ai_error = None
                existing_stale.ai_analyzed_at = None
                db.add(AuditLog(
                    server_id=srv.id,
                    username="System",
                    action="incident_escalated",
                    target="agent_stale",
                    result=sev,
                    meta=f"{srv.hostname}: severity changed [{old_sev.upper()} -> {sev.upper()}]: {msg}",
                    created_at=now,
                ))
        else:
            db.add(ServerProblem(
                server_id=srv.id,
                key="agent_stale",
                severity=sev,
                message=msg,
                tip=tip,
                context=ctx_json,
                started_at=now,
                updated_at=now,
                last_active_at=now,
            ))
            db.flush()

        _suppress_dependent_incidents_on_offline(db, srv, now)
        db.commit()
    elif existing_stale:
        existing_stale.resolved_at = now
        existing_stale.updated_at = now
        existing_stale.resolved_note = (
            "suppressed_self_action"
            if _was_pantau_self_action_window(
                db, srv.id, existing_stale.started_at, now,
                ("update_agent", "restart_agent", "reboot_host", "poweroff_host"),
            )
            else "server_online"
        )
        db.commit()


def check_all_servers_stale(db: Session):
    """Periodically check online/stale status across all active servers."""
    if not _stale_eval_lock.acquire(blocking=False):
        return
    try:
        now = utcnow()
        servers = db.query(Server).filter(Server.is_active == 1).all()
        for srv in servers:
            try:
                check_server_stale(db, srv, now=now)
            except Exception:
                logger.warning("Stale check failed for server_id=%s", getattr(srv, "id", None), exc_info=True)
                db.rollback()
    finally:
        _stale_eval_lock.release()


def _resolve_resource_severity(
    values_desc: list[float],
    warn_th: float,
    avg_th: float,
    high_th: float,
    is_open: bool,
    environment: str,
    deadband: float = 0.0,
) -> Optional[str]:
    """
    Evaluate resource utilization with 3-snapshot anti-flapping hysteresis when opening new incidents.
    Returns 'high', 'average', 'warning', or None.
    """
    if not values_desc:
        return None
    cur = values_desc[0]
    avg = sum(values_desc) / len(values_desc)

    if is_open:
        if cur >= high_th or avg >= high_th:
            return cap_severity_for_env("high", environment)
        if cur >= avg_th or avg >= avg_th:
            return cap_severity_for_env("average", environment)
        if cur >= (warn_th - deadband) or avg >= (warn_th - deadband):
            return "warning"
        return None

    # Require 3 consecutive snapshots above warning threshold before opening a new incident
    if len(values_desc) >= 3 and all(v >= warn_th for v in values_desc[:3]):
        if cur >= high_th and avg >= high_th:
            return cap_severity_for_env("high", environment)
        if cur >= avg_th and avg >= avg_th:
            return cap_severity_for_env("average", environment)
        return "warning"
    return None


def _collect_operator_stopped_services(db: Session, srv: Server, now: datetime) -> dict[str, str]:
    """Collect service/process names intentionally stopped by an operator."""
    op_map: dict[str, str] = {}
    try:
        for s in db.query(Service).filter(Service.server_id == srv.id).all():
            reason = (s.ignored_reason or "").upper()
            if "DIMATIKAN OLEH OPERATOR" in reason or "DIHENTIKAN OLEH OPERATOR" in reason or "STOPPED BY OPERATOR" in reason:
                by = s.ignored_by or "operator"
                if s.service_name:
                    op_map[s.service_name.lower()] = by
                if s.process_name:
                    op_map[s.process_name.lower()] = by

        cutoff = now - timedelta(minutes=15)
        recent_cmds = (
            db.query(Command)
            .filter(
                Command.server_id == srv.id,
                Command.action.in_(["stop", "start", "stop_service", "start_service"]),
                Command.created_at >= cutoff,
            )
            .order_by(desc(Command.id))
            .limit(20)
            .all()
        )
        seen = set()
        for cmd in recent_cmds:
            tgt = None
            if cmd.params:
                try:
                    cp = json.loads(cmd.params) if isinstance(cmd.params, str) else cmd.params
                    tgt = cp.get("service_name") or cp.get("unit") or cp.get("process_name")
                except Exception:
                    tgt = None
            if tgt:
                clean = tgt[:-8].lower() if tgt.lower().endswith(".service") else tgt.lower()
                if clean not in seen:
                    seen.add(clean)
                    if cmd.action in ("stop", "stop_service") and cmd.status in ("pending", "executing", "success", "executed"):
                        by = cmd.issued_by or "operator"
                        op_map[clean] = by
                        op_map[tgt.lower()] = by
    except Exception:
        logger.warning("Operator-action map build failed; operator attribution may be incomplete", exc_info=True)
    return op_map


def evaluate_server_problems(db: Session, srv: Server, report_dict: dict, extras):
    """Evaluate host health telemetry and synchronize active/resolved rows in server_problems."""
    now = utcnow()

    if sync_maintenance_state(srv, now):
        return
    # Caller (process_telemetry_report) commits the full unit of work atomically.

    # Close agent_stale since agent just reported
    active_stale_rows = (
        db.query(ServerProblem)
        .filter(
            ServerProblem.server_id == srv.id,
            ServerProblem.key == "agent_stale",
            ServerProblem.resolved_at.is_(None),
        )
        .order_by(ServerProblem.id.asc())
        .all()
    )
    existing_stale = active_stale_rows[0] if active_stale_rows else None
    for dup in active_stale_rows[1:]:
        dup.resolved_at = now
        dup.updated_at = now
        dup.resolved_note = "dedup"
    if existing_stale:
        existing_stale.resolved_at = now
        existing_stale.updated_at = now
        existing_stale.resolved_note = (
            "suppressed_self_action"
            if _was_pantau_self_action_window(
                db, srv.id, existing_stale.started_at, now,
                ("update_agent", "restart_agent", "reboot_host", "poweroff_host"),
            )
            else "server_online"
        )

    existing_active = (
        db.query(ServerProblem)
        .filter(
            ServerProblem.server_id == srv.id,
            ServerProblem.resolved_at.is_(None),
        )
        .order_by(ServerProblem.id.asc())
        .all()
    )
    existing_map: dict[str, ServerProblem] = {}
    for p in existing_active:
        if p.key not in existing_map:
            existing_map[p.key] = p
        else:
            p.resolved_at = now
            p.updated_at = now
            p.resolved_note = "dedup"

    active_keys: set[str] = set()
    active_instances: list[dict] = []
    env_val = normalize_environment(getattr(srv, "environment", None))
    th = get_server_thresholds(srv, db)

    def _add(key: str, severity: str, message: str, tip: str, context=None):
        active_keys.add(key)
        ctx_str = json.dumps(context, ensure_ascii=False) if isinstance(context, (dict, list)) else context
        active_instances.append({
            "key": key,
            "severity": severity,
            "message": message,
            "tip": tip,
            "context": ctx_str,
        })

    # 1. Agent Outdated Check (Notice / info) — suppress during server startup / active OTA rollout
    agent_ver = getattr(extras, "agent_version", None) or report_dict.get("agent_version")
    if agent_ver and _is_agent_outdated(agent_ver, settings.APP_VERSION):
        ota_in_flight = (
            is_within_server_startup_grace(now, 180)
            or _has_recent_pantau_action(db, srv, now, ("update_agent", "restart_agent"), window_seconds=240)
        )
        if "agent_outdated" in existing_map or not ota_in_flight:
            _add(
                "agent_outdated",
                "info",
                f"Agent version v{agent_ver} is older than control plane v{settings.APP_VERSION}",
                "Dispatch an OTA agent update from the host workspace to keep telemetry and security modules up to date.",
                {"agent_version": agent_ver, "app_version": settings.APP_VERSION},
            )

    # 2. OS Package Updates Available (info)
    apt_up = getattr(extras, "apt_upgradable", 0) or 0
    if not apt_up and isinstance(report_dict.get("apt"), dict):
        apt_up = int(report_dict["apt"].get("upgradable") or 0)
    if apt_up > 0 and getattr(srv, "is_isolated_net", 0) != 1:
        _add(
            "pkg_updates",
            "info",
            f"{apt_up} OS package updates available",
            "OS package updates are pending. Upgrade during a maintenance window.",
            {"upgradable_count": apt_up},
        )

    # Parse security summary early so session checks can inspect PermitRootLogin & brute-force IPs
    sec_raw = report_dict.get("security") or getattr(extras, "security", None)
    if isinstance(sec_raw, str):
        try:
            sec_raw = json.loads(sec_raw)
        except Exception:
            sec_raw = None
    if not isinstance(sec_raw, dict):
        sec_raw = {}
    permit_root_login = str(sec_raw.get("permit_root_login") or "unknown").strip().lower()
    sec_src_ips = sec_raw.get("source_ips") or {}
    if not isinstance(sec_src_ips, dict):
        sec_src_ips = {}
    sec_failed = int(sec_raw.get("failed") or 0)
    ssh_warn_th = int(th.get("ssh_fail_warn", 5))
    ssh_crit_th = int(th.get("ssh_fail_average", 12))

    # 3. Active Remote SSH Sessions (suppressed if matched by TrustedSshSource)
    from services.trusted_ssh_service import (
        cleanup_closed_session_trusts,
        find_matching_trusted_rule,
        get_active_trusted_ssh_rules,
    )
    trusted_ssh_rules = get_active_trusted_ssh_rules(db, srv.id, now)
    active_ssh_session_keys: set[str] = set()
    accounts = report_dict.get("accounts")
    accounts_present = isinstance(accounts, list)
    if isinstance(accounts, str):
        try:
            accounts = json.loads(accounts)
            accounts_present = isinstance(accounts, list)
        except Exception:
            accounts = []
            accounts_present = False
    if isinstance(accounts, list):
        for acc in accounts:
            if not isinstance(acc, dict):
                continue
            u_name = str(acc.get("user") or "unknown").strip()
            if u_name == "pantau":
                continue
            raw_uid = acc.get("uid")
            try:
                acc_uid = int(raw_uid) if raw_uid is not None else None
            except (TypeError, ValueError):
                acc_uid = None
            acc_shell = str(acc.get("shell") or "").strip().lower()
            is_restricted_user = (
                u_name == "operator"
                or (u_name != "root" and acc_uid is not None and acc_uid < 1000)
                or acc_shell in {"/usr/sbin/nologin", "/sbin/nologin", "/bin/false", "/bin/nologin"}
            )
            for s in (acc.get("sessions") or []):
                if not isinstance(s, dict):
                    continue
                raw_from = str(s.get("from") or "").strip().strip("()")
                r_tty = str(s.get("tty") or "").strip()
                r_time = str(s.get("time") or "").strip()
                low_from = raw_from.lower()
                if raw_from and not raw_from.startswith(":") and not low_from.startswith(("local", "lokal", "web terminal", "tmux(")):
                    clean_tty = r_tty.replace("/", "_") if r_tty else "ssh"
                    clean_from = re.sub(r"[^a-zA-Z0-9_.:-]", "_", raw_from)
                    sess_key = f"ssh_active_session:{u_name}:{clean_tty}:{clean_from}"[:150]
                    active_ssh_session_keys.add(sess_key)
                    if find_matching_trusted_rule(trusted_ssh_rules, srv.id, u_name, raw_from, sess_key):
                        continue
                    tty_disp = f" ({r_tty})" if r_tty else ""
                    time_disp = f" since {r_time}" if r_time else ""
                    if u_name == "root":
                        if permit_root_login == "no":
                            sev = "high"
                            diag = "Unauthorized Root SSH Session (PermitRootLogin=no Bypassed)"
                            tip = f"Root SSH session active from {raw_from}{tty_disp} with PermitRootLogin=no. Terminate session and audit sshd."
                        else:
                            sev = "average"
                            diag = "Active Root SSH Session (PermitRootLogin Not Disabled)"
                            tip = f"Root SSH session active from {raw_from}{tty_disp}. Set PermitRootLogin no in sshd_config and terminate if unauthorized."
                    elif is_restricted_user:
                        sev = "high"
                        diag = "Unauthorized System/Restricted User SSH Session"
                        tip = f"Restricted/system account '{u_name}' connected via SSH from {raw_from}{tty_disp}. Terminate session and audit system."
                    elif raw_from in sec_src_ips:
                        sev = "high"
                        diag = "SSH Login Succeeded After Failed Attempts"
                        tip = f"Source IP {raw_from} had failed SSH attempts and now holds an active session as '{u_name}'. Terminate if unauthorized."
                    else:
                        sev = "info"
                        diag = "Active Remote SSH Session in Progress"
                        tip = f"Remote SSH session for '{u_name}' from {raw_from}{tty_disp}{time_disp}. Terminate if unauthorized."
                    _add(
                        sess_key,
                        sev,
                        f"Active remote SSH session: user '{u_name}' from {raw_from}{tty_disp}",
                        tip,
                        {
                            "diagnosa_en": diag,
                            "penyebab_en": f"User '{u_name}' connected via remote SSH from {raw_from}{tty_disp}.",
                            "dampak_en": "Interactive administrative session active on target host.",
                            "data_teknis": {"user": u_name, "source_ip": raw_from, "tty": r_tty, "login_time": r_time, "permit_root_login": permit_root_login},
                        },
                    )
    if accounts_present:
        cleanup_closed_session_trusts(db, srv.id, active_ssh_session_keys)

    # 4. SSH Failed Logins (warning up to threshold, average above; never high) & Confirmed Breaches (high)
    if sec_raw:
        invalid = int(sec_raw.get("invalid_users") or 0)
        nips = len(sec_src_ips)
        if sec_failed > ssh_crit_th:
            _add(
                "failed_logins",
                "average",
                f"SSH brute-force suspected: {sec_failed} failed logins, {invalid} invalid users from {nips} IP(s) (> {ssh_crit_th})",
                "Block offending source IPs via Firewall controls and verify SSH key-only authentication.",
                {"failed": sec_failed, "invalid_users": invalid, "source_ips": sec_src_ips, "threshold": ssh_crit_th},
            )
        elif sec_failed >= ssh_warn_th:
            _add(
                "failed_logins",
                "warning",
                f"{sec_failed} failed SSH login attempts from {nips} IP(s) (threshold >= {ssh_warn_th})",
                "Check auth logs and block repeat offender IPs in Firewall.",
                {"failed": sec_failed, "invalid_users": invalid, "source_ips": sec_src_ips, "threshold": ssh_warn_th},
            )

        for acc_ev in (sec_raw.get("accepted_logins") or []):
            if not isinstance(acc_ev, dict):
                continue
            acc_user = str(acc_ev.get("user") or "").strip()
            acc_ip = str(acc_ev.get("ip") or "").strip()
            acc_method = str(acc_ev.get("method") or "ssh").strip()
            if not acc_user or not acc_ip:
                continue
            if find_matching_trusted_rule(trusted_ssh_rules, srv.id, acc_user, acc_ip):
                continue
            if acc_user == "root" and permit_root_login == "no":
                _add(
                    f"ssh_breach:root:{re.sub(r'[^a-zA-Z0-9_.:-]', '_', acc_ip)}"[:150],
                    "high",
                    f"Unauthorized root SSH login from {acc_ip} with PermitRootLogin=no",
                    "Root SSH login succeeded while PermitRootLogin is disabled. Audit sshd configuration and logs.",
                    {"user": acc_user, "source_ip": acc_ip, "method": acc_method, "permit_root_login": permit_root_login},
                )
            elif acc_ip in sec_src_ips or (sec_failed >= ssh_warn_th and acc_method == "password"):
                _add(
                    f"ssh_breach:{acc_user}:{re.sub(r'[^a-zA-Z0-9_.:-]', '_', acc_ip)}"[:150],
                    "high",
                    f"SSH login succeeded for '{acc_user}' from {acc_ip} ({acc_method}) after failed attempts",
                    "Source IP had failed SSH attempts before authenticating. Terminate sessions, rotate credentials, and block the IP.",
                    {"user": acc_user, "source_ip": acc_ip, "method": acc_method, "failed_attempts": sec_failed},
                )

    # 4b. Host Posture Intrusion & Compromise Checks
    posture_raw = report_dict.get("host_posture") or sec_raw.get("host_posture")
    if isinstance(posture_raw, dict):
        ignored_posture = set(str(x) for x in (sec_raw.get("ignored_posture_checks") or []) if x)
        intrusion_ids = {
            "uid0_accounts",
            "masquerading_processes",
            "deleted_or_tmp_outbound",
            "suid_writable_paths",
            "ssh_root_login",
            "suspicious_cron_profile",
        }
        for chk in (posture_raw.get("checks") or []):
            if not isinstance(chk, dict):
                continue
            cid = str(chk.get("id") or "").strip()
            if cid not in intrusion_ids or cid in ignored_posture:
                continue
            if str(chk.get("status") or "").lower() != "failed":
                continue
            csev = str(chk.get("severity") or "high").lower()
            if csev not in ("high", "average", "warning"):
                csev = "warning"
            _add(
                f"posture:{cid}"[:150],
                cap_severity_for_env(csev, env_val),
                f"Security Posture: {chk.get('title') or cid}",
                str(chk.get("remediation") or chk.get("evidence") or "Inspect host in Security Scan tab."),
                {"check_id": cid, "category": chk.get("category"), "target": chk.get("target"), "evidence": chk.get("evidence")},
            )

    # 5. Kernel Events (OOM Killer, Disk I/O Error, Kernel Panic, Segfault)
    oom_event_map: dict[str, dict] = {}
    ke_raw = report_dict.get("kernel_events") or getattr(extras, "kernel_events", None)
    if isinstance(ke_raw, str):
        try:
            ke_raw = json.loads(ke_raw)
        except Exception:
            ke_raw = None
    if isinstance(ke_raw, dict):
        now_ts = utc_timestamp(now)
        for ev in (ke_raw.get("events") or []):
            if not isinstance(ev, dict):
                continue
            ev_type = ev.get("type")
            ev_epoch = float(ev.get("epoch") or 0.0)
            if ev_epoch > 0 and (now_ts - ev_epoch) > 1800:
                continue
            if ev_type == "oom_kill":
                p_name = str(ev.get("proc") or "process").strip()
                u_name = str(ev.get("unit") or "").strip()
                clean_proc = p_name.lower()
                clean_unit = u_name[:-8].lower() if u_name.lower().endswith(".service") else u_name.lower()
                oom_info = {"proc": p_name, "pid": ev.get("pid"), "unit": u_name, "time": ev.get("time")}
                if clean_proc:
                    oom_event_map[clean_proc] = oom_info
                if clean_unit:
                    oom_event_map[clean_unit] = oom_info
                _add(
                    f"oom_kill:{clean_proc}",
                    cap_severity_for_env("high", env_val),
                    f"Process '{p_name}' terminated by Kernel OOM Killer",
                    "Host ran out of RAM and swap. Check for memory leaks or add RAM.",
                    oom_info,
                )
            elif ev_type == "disk_io_error":
                dev_name = str(ev.get("dev") or "storage").strip()
                _add(
                    f"disk_io_error:{dev_name}",
                    cap_severity_for_env("high", env_val),
                    f"Storage I/O error detected on {dev_name}",
                    f"Kernel logged I/O errors on {dev_name}. Back up data and check drive health.",
                    {"device": dev_name, "time": ev.get("time"), "raw": ev.get("message")},
                )
            elif ev_type == "kernel_panic":
                _add(
                    "kernel_panic",
                    "high" if env_val in ("production_core", "production_standard") else "warning",
                    "Kernel Panic or fatal hardware error (MCE) detected",
                    "Inspect dmesg/journalctl crash logs and verify hardware stability.",
                    {"detail": ev.get("detail"), "raw": ev.get("message")},
                )
            elif ev_type == "segfault":
                p_name = str(ev.get("proc") or "process").strip()
                _add(
                    f"segfault:{p_name.lower()}",
                    "average" if env_val == "production_core" else "warning",
                    f"Process '{p_name}' crashed with segmentation fault (SIGSEGV)",
                    f"Process '{p_name}' crashed with SIGSEGV. Check app logs and binary integrity.",
                    {"process": p_name, "time": ev.get("time"), "raw": ev.get("message")},
                )

    # 6. Crucial Services Down / Failed (with operator stop downgrade & time escalation)
    running_set: set[str] = set()
    unit_meta_map: dict[str, dict] = {}
    for raw_src in (report_dict.get("units"), report_dict.get("services"), report_dict.get("systemd_units")):
        parsed_src = raw_src
        if isinstance(raw_src, str):
            try:
                parsed_src = json.loads(raw_src)
            except Exception:
                parsed_src = []
        if not isinstance(parsed_src, list):
            continue
        for item in parsed_src:
            if isinstance(item, str):
                clean = item.replace(".service", "").strip().lower()
                if clean:
                    running_set.add(clean)
            elif isinstance(item, dict):
                clean = str(item.get("name") or "").replace(".service", "").strip().lower()
                if not clean:
                    continue
                unit_meta_map[clean] = item
                act = str(item.get("active") or item.get("status") or "").strip().lower()
                if act in ("active", "running"):
                    running_set.add(clean)

    op_action_map = _collect_operator_stopped_services(db, srv, now)
    failed_excerpts = report_dict.get("failed_excerpts") if isinstance(report_dict.get("failed_excerpts"), dict) else {}

    def _is_service_running(name: str) -> bool:
        aliases = _SERVICE_ALIASES.get(name, (name,))
        return any(a in running_set for a in aliases)

    active_report_ports: set[int] = set()
    raw_svcs = report_dict.get("services")
    if isinstance(raw_svcs, list):
        for sv in raw_svcs:
            if not isinstance(sv, dict):
                continue
            st = str(sv.get("status") or "up").strip().lower()
            p_raw = sv.get("port")
            if st != "down" and p_raw is not None:
                try:
                    active_report_ports.add(int(p_raw))
                except (TypeError, ValueError):
                    pass

    _preferred_alias = {
        "mysql": "mariadb",
        "ssh": "sshd",
        "systemd-resolve": "systemd-resolved",
        "redis": "redis-server",
    }
    db_svcs = db.query(Service).filter(Service.server_id == srv.id).all()
    present_names = {
        str(x.service_name or "").replace(".service", "").strip().lower()
        for x in db_svcs
    }

    expected_services: dict[str, str] = {}
    for db_svc in db_svcs:
        if getattr(db_svc, "is_ignored", 0):
            continue
        s_clean = str(db_svc.service_name or "").replace(".service", "").strip().lower()
        if not s_clean or s_clean in _NON_DAEMON_UNITS:
            continue
        # Skip legacy alias/fallback row when another active service serves its port or canonical unit exists.
        if db_svc.port is not None and db_svc.port in active_report_ports and not _is_service_running(s_clean):
            continue
        canon = _preferred_alias.get(s_clean)
        if canon and canon in present_names and (canon in unit_meta_map or not _is_service_running(s_clean)):
            continue
        expected_services[s_clean] = "monitored"
    for f_unit in failed_excerpts.keys():
        f_clean = str(f_unit).replace(".service", "").strip().lower()
        if f_clean and f_clean not in _NON_DAEMON_UNITS and f_clean in CRITICAL_SERVICES:
            expected_services.setdefault(f_clean, "failed")
    for u_name, u_meta in unit_meta_map.items():
        if u_name in _NON_DAEMON_UNITS:
            continue
        act = str(u_meta.get("active") or "").strip().lower()
        sub = str(u_meta.get("sub") or "").strip().lower()
        if (act == "failed" or sub == "failed") and (u_name in CRITICAL_SERVICES or u_meta.get("monitored")):
            expected_services.setdefault(u_name, "failed")

    apt_grace = (
        db.query(LogRequest.id)
        .filter(
            LogRequest.server_id == srv.id,
            LogRequest.unit.in_(("APT_UPGRADE", "APT_UPGRADE_INTERACT", "APT_DIST_UPGRADE", "APT_FIX")),
            (LogRequest.status.in_(("pending", "executing"))) | (LogRequest.updated_at >= now - timedelta(seconds=120)),
        )
        .first()
        is not None
    )
    restart_grace = apt_grace or _has_recent_pantau_action(db, srv, now, ("restart_service", "start_service", "reload_service", "restart"), window_seconds=60)
    for svc_name, detect_hint in expected_services.items():
        u_meta = unit_meta_map.get(svc_name, {})
        if _is_service_running(svc_name) and svc_name not in failed_excerpts:
            raw_nr = u_meta.get("n_restarts")
            if isinstance(raw_nr, int) and raw_nr >= 0:
                recent_restarts = _track_service_flapping(srv.id, svc_name, raw_nr, now, restart_grace or (svc_name in op_action_map), db=db)
                if recent_restarts >= 3:
                    _add(
                        f"service_flapping:{svc_name}",
                        cap_severity_for_env("average", env_val),
                        f"Service {svc_name}: Frequent restarts ({recent_restarts}x in 10m)",
                        f"Unit '{svc_name}' is crash-looping. Inspect 'journalctl -u {svc_name} -n 50' for root cause.",
                        {"service": svc_name, "restarts": recent_restarts, "window_min": 10},
                    )
            continue
        k = f"service_down:{svc_name}"
        if restart_grace and k not in existing_map:
            continue
        if svc_name in ("pantau-server", "agent_pantau", "pantau-agent") and is_within_server_startup_grace(now, 120):
            continue
        active_state = str(u_meta.get("active") or ("failed" if svc_name in failed_excerpts else "inactive")).strip().lower()
        sub_state = str(u_meta.get("sub") or ("failed" if svc_name in failed_excerpts else "dead")).strip().lower()
        if svc_name in op_action_map:
            op_by = op_action_map[svc_name]
            sev = "info"
            msg = f"Service {svc_name} stopped by operator ({op_by})"
            tip = f"Unit '{svc_name}' was intentionally stopped by operator ({op_by})."
        elif svc_name in oom_event_map:
            sev = cap_severity_for_env("high", env_val)
            msg = f"Service {svc_name} down: killed by Kernel OOM Killer"
            tip = f"Primary process for '{svc_name}' was terminated by OOM Killer. Verify RAM availability and restart unit."
        else:
            down_secs = 0.0
            open_svc = existing_map.get(k)
            if open_svc and open_svc.started_at:
                st_dt = naive_utc(open_svc.started_at) or now
                down_secs = max(0.0, (now - st_dt).total_seconds())
            is_core_svc = svc_name in CRITICAL_SERVICES
            if is_core_svc:
                base_sev = "high" if down_secs >= 60.0 else "average"
                sev = cap_severity_for_env(base_sev, env_val)
            else:
                sev = "average" if env_val == "production_core" else "warning"
            msg = f"Service {svc_name} is down ({active_state}/{sub_state})"
            excerpt_raw = str(failed_excerpts.get(svc_name) or "")
            root_line = _extract_journal_root_cause(excerpt_raw)
            if root_line:
                tip = f"Journal: {root_line}. Check 'journalctl -u {svc_name} -n 30' and restart service."
            else:
                tip = f"Service '{svc_name}' is down. Restart it or check journalctl logs."
        _add(
            k,
            sev,
            msg,
            tip,
            {
                "service": svc_name,
                "active": active_state,
                "sub": sub_state,
                "description": u_meta.get("description", ""),
                **({"operator_stopped": True} if svc_name in op_action_map else {}),
                **({"oom_killed": True} if svc_name in oom_event_map else {}),
                **({"journal_excerpt": str(failed_excerpts.get(svc_name))[:800]} if failed_excerpts.get(svc_name) else {}),
            },
        )

    # 7. Resource Metrics with 3-Snapshot Anti-Flapping Hysteresis
    recent_snaps = (
        db.query(SystemSnapshot)
        .filter(SystemSnapshot.server_id == srv.id)
        .order_by(desc(SystemSnapshot.timestamp), desc(SystemSnapshot.id))
        .limit(3)
        .all()
    )
    sysd = report_dict.get("system") if isinstance(report_dict.get("system"), dict) else report_dict

    # 7a. CPU
    cur_cpu = float(sysd.get("cpu") if sysd.get("cpu") is not None else (report_dict.get("cpu") or 0.0))
    cur_load1 = float(sysd.get("load1") if sysd.get("load1") is not None else (report_dict.get("load1") or 0.0))
    cpu_series = [cur_cpu] + [float(s.cpu) for s in recent_snaps if s.cpu is not None][:2]
    cpu_warn_th = float(th.get("cpu_warn", 85.0))
    cpu_avg_th = float(th.get("cpu_average", 90.0))
    cpu_dng_th = float(th.get("cpu_high", 95.0))
    cpu_sev = _resolve_resource_severity(
        cpu_series,
        cpu_warn_th,
        cpu_avg_th,
        cpu_dng_th,
        is_open=("cpu_usage" in existing_map or "cpu_critical" in existing_map or "cpu_high" in existing_map),
        environment=env_val,
    )
    if cpu_sev:
        cpu_th_used = cpu_dng_th if cpu_sev == "high" else (cpu_avg_th if cpu_sev == "average" else cpu_warn_th)
        _add(
            "cpu_usage",
            cpu_sev,
            f"High CPU usage ({cpu_sev}): {cur_cpu:.1f}%",
            "Inspect top CPU-consuming processes in the host workspace.",
            {"cpu_pct": round(cur_cpu, 1), "threshold": cpu_th_used, "load1": round(cur_load1, 2)},
        )

    # 7b. RAM
    mem_total = int(sysd.get("mem_total") or (report_dict.get("mem") or {}).get("total") or 0)
    mem_used = int(sysd.get("mem_used") or (report_dict.get("mem") or {}).get("used") or 0)
    if mem_total > 0:
        cur_ram = (mem_used / mem_total) * 100.0
        ram_series = [cur_ram] + [
            (s.mem_used / s.mem_total) * 100.0
            for s in recent_snaps
            if (s.mem_total or 0) > 0 and s.mem_used is not None
        ][:2]
        ram_warn_th = float(th.get("ram_warn", 85.0))
        ram_avg_th = float(th.get("ram_average", 90.0))
        ram_dng_th = float(th.get("ram_high", 95.0))
        ram_sev = _resolve_resource_severity(
            ram_series,
            ram_warn_th,
            ram_avg_th,
            ram_dng_th,
            is_open=("ram_usage" in existing_map or "ram_danger" in existing_map or "ram_warning" in existing_map),
            environment=env_val,
        )
        if ram_sev:
            ram_th_used = ram_dng_th if ram_sev == "high" else (ram_avg_th if ram_sev == "average" else ram_warn_th)
            _add(
                "ram_usage",
                ram_sev,
                f"High memory usage ({ram_sev}): {cur_ram:.1f}%",
                "High RAM usage risks OOM kills. Check top memory processes in Host Workspace.",
                {"ram_pct": round(cur_ram, 1), "used": mem_used, "total": mem_total, "threshold": ram_th_used},
            )

    # 7c. Swap
    swap = report_dict.get("swap") if isinstance(report_dict.get("swap"), dict) else {}
    swap_total = int(sysd.get("swap_total") or swap.get("total") or 0)
    swap_used = int(sysd.get("swap_used") or swap.get("used") or 0)
    if swap_total > 0:
        cur_swap = (swap_used / swap_total) * 100.0
        swap_series = [cur_swap] + [
            (s.swap_used / s.swap_total) * 100.0
            for s in recent_snaps
            if (s.swap_total or 0) > 0 and s.swap_used is not None
        ][:2]
        swap_warn_th = float(th.get("swap_warn", 80.0))
        swap_avg_th = float(th.get("swap_average", 86.0))
        swap_dng_th = float(th.get("swap_high", 92.0))
        swap_sev = _resolve_resource_severity(
            swap_series,
            swap_warn_th,
            swap_avg_th,
            swap_dng_th,
            is_open=("swap_usage" in existing_map),
            environment=env_val,
        )
        if swap_sev:
            swap_th_used = swap_dng_th if swap_sev == "high" else (swap_avg_th if swap_sev == "average" else swap_warn_th)
            _add(
                "swap_usage",
                swap_sev,
                f"High swap usage ({swap_sev}): {cur_swap:.1f}%",
                "Heavy swap usage indicates low RAM and will slow down disk I/O.",
                {"swap_pct": round(cur_swap, 1), "used": swap_used, "total": swap_total, "threshold": swap_th_used},
            )

    # 7d. Disk Partitions, Read-Only Filesystems & Sustained I/O Latency
    disks_raw = sysd.get("disks") if sysd.get("disks") is not None else report_dict.get("disk")
    disk_warn = float(th.get("disk_warn", 90.0))
    disk_crit = float(th.get("disk_average", 92.5))
    disk_danger = float(th.get("disk_high", 95.0))
    if isinstance(disks_raw, list):
        snap_disk_maps: list[dict[str, float]] = []
        snap_disk_pct_maps: list[dict[str, float]] = []
        for s in recent_snaps[:3]:
            dmap: dict[str, float] = {}
            pmap: dict[str, float] = {}
            if s.disks:
                try:
                    parsed_sd = json.loads(s.disks)
                    if isinstance(parsed_sd, list):
                        for sd in parsed_sd:
                            if not isinstance(sd, dict):
                                continue
                            m_key = str(sd.get("mount") or "/")
                            if sd.get("await_ms") is not None:
                                dmap[m_key] = float(sd["await_ms"])
                            p_raw = sd.get("pct") or sd.get("used_percent") or sd.get("percent")
                            if p_raw is not None:
                                pmap[m_key] = float(p_raw)
                except Exception:
                    pass
            snap_disk_maps.append(dmap)
            snap_disk_pct_maps.append(pmap)

        for d in disks_raw:
            if not isinstance(d, dict):
                continue
            mount = d.get("mount") or d.get("mounted_on") or "/"
            pct = float(d.get("pct") or d.get("used_percent") or d.get("percent") or 0.0)
            d_used = d.get("used")
            d_total = d.get("total")
            is_ro = bool(d.get("is_ro"))
            if is_ro:
                _add(
                    f"disk_ro:{mount}",
                    "high" if mount == "/" else cap_severity_for_env("high", env_val),
                    f"Filesystem {mount} mounted Read-Only",
                    f"Kernel remounted {mount} read-only due to I/O or filesystem errors. Check dmesg and storage health.",
                    {"mount": mount},
                )
            disk_key = f"disk_usage:{mount}"
            disk_series = [pct] + [pm[mount] for pm in snap_disk_pct_maps if mount in pm][:2]
            disk_sev = _resolve_resource_severity(
                disk_series,
                disk_warn,
                disk_crit,
                disk_danger,
                is_open=(disk_key in existing_map),
                environment=env_val,
                deadband=2.0,
            )
            if disk_sev:
                d_th_used = disk_danger if disk_sev == "high" else (disk_crit if disk_sev == "average" else disk_warn)
                _add(
                    disk_key,
                    disk_sev,
                    f"Disk usage ({disk_sev}) on {mount}: {pct:.1f}%",
                    f"Partition {mount} exceeded threshold ({d_th_used:.0f}%). Clean logs or expand volume.",
                    {"mount": mount, "pct": round(pct, 1), "used": d_used, "total": d_total, "threshold": d_th_used},
                )

            cur_await = float(d.get("await_ms") or 0.0)
            io_key = f"disk_io_latency:{mount}"
            is_io_open = io_key in existing_map
            if cur_await >= 50.0 and (is_io_open or (len(snap_disk_maps) >= 3 and all(m.get(mount, 0.0) >= 50.0 for m in snap_disk_maps))):
                _add(
                    io_key,
                    cap_severity_for_env("average", env_val) if cur_await >= 100.0 else "warning",
                    f"Disk {mount}: High I/O latency ({cur_await:.1f} ms >= 50 ms)",
                    f"Storage {mount} response time is elevated ({cur_await:.1f} ms). Check heavy I/O processes via iotop or iostat.",
                    {"mount": mount, "await_ms": round(cur_await, 1), "io_util": d.get("io_util"), "threshold": 50.0},
                )
            elif is_io_open and cur_await >= 35.0:
                _add(
                    io_key,
                    "warning",
                    f"Disk {mount}: Elevated I/O latency ({cur_await:.1f} ms)",
                    f"Storage {mount} response time is still elevated ({cur_await:.1f} ms).",
                    {"mount": mount, "await_ms": round(cur_await, 1), "io_util": d.get("io_util"), "threshold": 50.0},
                )

    # 8. S.M.A.R.T. / NVMe Hardware Health
    hw_raw = report_dict.get("hardware_specs") or report_dict.get("hardware") or getattr(extras, "hardware_specs", None)
    if isinstance(hw_raw, str):
        try:
            hw_raw = json.loads(hw_raw)
        except Exception:
            hw_raw = None
    if isinstance(hw_raw, dict):
        for disk in (hw_raw.get("disks") or []):
            if not isinstance(disk, dict) or disk.get("is_virtual"):
                continue
            dname = str(disk.get("name") or "").strip()
            smart = disk.get("smart")
            if not dname or not isinstance(smart, dict) or smart.get("is_virtual"):
                continue
            health = smart.get("health")
            temp_c = smart.get("temp_c")
            wear_pct = smart.get("wearout_pct")
            wear_rem = smart.get("wearout_remaining")
            realloc = smart.get("reallocated_sectors") or 0

            if health == "critical" or smart.get("status_label") == "CRITICAL":
                _add(
                    f"disk_smart_failing:{dname}",
                    cap_severity_for_env("high", tier_val),
                    f"Drive {dname} S.M.A.R.T. health CRITICAL",
                    f"S.M.A.R.T. predicts drive failure on {dname}. Back up data and schedule drive replacement.",
                    smart,
                )
            elif temp_c and temp_c >= 65:
                _add(
                    f"disk_smart_temp:{dname}",
                    cap_severity_for_env("high", env_val) if temp_c >= 75 else "warning",
                    f"Drive {dname} temperature high: {temp_c}°C",
                    f"Check chassis airflow and cooling fans for drive {dname}.",
                    smart,
                )
            elif (wear_pct is not None and wear_pct >= 90) or (wear_rem is not None and wear_rem <= 10):
                rem_val = wear_rem if wear_rem is not None else (100 - wear_pct)
                _add(
                    f"disk_smart_wear:{dname}",
                    cap_severity_for_env("high", env_val) if rem_val <= 3 else "warning",
                    f"SSD/NVMe {dname} endurance low: {rem_val}% remaining",
                    f"SSD/NVMe {dname} is nearing its write endurance limit. Schedule replacement.",
                    smart,
                )
            elif realloc > 50:
                _add(
                    f"disk_smart_sectors:{dname}",
                    "warning",
                    f"Drive {dname} has {realloc} reallocated sectors",
                    f"Physical bad sectors detected on {dname}. Monitor I/O stability.",
                    smart,
                )

    # 9. File Integrity Monitoring (FIM) Anomalies
    try:
        anom_paths = db.query(FIMPath).filter(
            FIMPath.server_id == srv.id,
            FIMPath.is_active == 1,
            FIMPath.status.in_(["CHANGED", "MISSING", "ERROR"]),
        ).all()
        ota_fim_grace = _has_recent_pantau_action(db, srv, now, ("update_agent", "restart_agent"), window_seconds=180)
        for ap in anom_paths:
            if ap.status == "MISSING" and not ap.sha256_hash:
                continue
            if ota_fim_grace and ap.path.startswith(("/etc/systemd/system", "/etc/pantau", "/etc/sudoers", "/etc/profile.d")):
                continue
            fim_sev = (
                "average"
                if is_sensitive_fim_path(ap.path)
                else ("warning" if ap.category == "system" else "info")
            )
            _add(
                f"fim_anomaly:{ap.path}"[:150],
                fim_sev,
                f"File integrity changed on {ap.path} ({ap.status})",
                f"Review changes to {ap.path} in FIM and update the baseline if expected.",
                {"path": ap.path, "status": ap.status, "category": ap.category},
            )
    except Exception:
        logger.warning("FIM incident sync failed", exc_info=True)

    # 10. Upsert Active Incidents & Evaluate Smart Auto-Fix Plans (dedup by key first)
    deduped_instances: list[dict] = []
    seen_inst_keys: set[str] = set()
    for _inst in active_instances:
        _k = _inst["key"]
        if _k in seen_inst_keys:
            continue
        seen_inst_keys.add(_k)
        deduped_instances.append(_inst)
    active_instances = deduped_instances

    auto_fix_policy = get_auto_fix_policy(db)
    for inst in active_instances:
        k = inst["key"]
        ctx_raw = inst.get("context")
        try:
            ctx_dict = json.loads(ctx_raw) if isinstance(ctx_raw, str) and ctx_raw else (ctx_raw if isinstance(ctx_raw, dict) else {})
        except Exception:
            ctx_dict = {}

        existing_prob = existing_map.get(k)
        is_ignored_prob = bool(existing_prob and existing_prob.is_ignored == 1)

        af_status = None
        af_meta_str = None
        if not is_ignored_prob:
            plan = evaluate_auto_fix_plan(
                db=db,
                srv=srv,
                key=k,
                context=ctx_dict,
                now=now,
                policy=auto_fix_policy,
                operator_stopped=bool(ctx_dict.get("operator_stopped")),
                is_oom=bool(ctx_dict.get("oom_killed")),
                journal_excerpt=str(ctx_dict.get("journal_excerpt") or ""),
            )
            af_status = plan.get("status")
            cmd_ids: list[int] = []
            if af_status == "auto_ready":
                cmd_ids = queue_auto_fix_plan(db, srv, k, plan, now, actor_label="System (Auto-Fix)")
                if cmd_ids:
                    af_status = "queued"
                    inst["tip"] = f"{inst['tip']} | Auto-Fix queued: {plan['summary']}"
            elif af_status in ("blocked", "tripped") and plan.get("reason"):
                inst["tip"] = f"{plan['reason']} | {inst['tip']}"
            elif af_status in ("queued", "executing") and plan.get("reason"):
                inst["tip"] = f"{inst['tip']} | {plan['reason']}."

            if af_status:
                af_meta_str = json.dumps({
                    "category": plan.get("category"),
                    "root_cause": plan.get("root_cause"),
                    "reason": plan.get("reason"),
                    "summary": plan.get("summary"),
                    "attempts": plan.get("attempts", 0) + (1 if cmd_ids else 0),
                    "max_attempts": plan.get("max_attempts", 0),
                    "can_run_manual": bool(plan.get("actions")) and af_status in ("suggested", "tripped"),
                    **({"command_ids": cmd_ids} if cmd_ids else {}),
                })

        if k in existing_map:
            prob = existing_map[k]
            old_sev = prob.severity
            old_msg = prob.message
            old_ctx = prob.context
            new_ctx = inst.get("context")
            prob.severity = inst["severity"]
            prob.updated_at = now
            prob.last_active_at = now
            prob.message = inst["message"]
            if inst.get("tip"):
                prob.tip = inst["tip"]
            if new_ctx:
                prob.context = new_ctx
            if old_sev != inst["severity"]:
                prob.ai_status = None
                prob.ai_analysis = None
                prob.ai_error = None
                prob.ai_analyzed_at = None
            prob.auto_fix_status = af_status
            prob.auto_fix_meta = af_meta_str
            if old_sev != inst["severity"]:
                db.add(AuditLog(
                    server_id=srv.id,
                    username="System",
                    action="incident_escalated",
                    target=k,
                    result=inst["severity"],
                    meta=f"{srv.hostname}: severity changed [{old_sev.upper()} -> {inst['severity'].upper()}]: {inst['message']}",
                    created_at=now,
                ))
        else:
            # Inherit active permanent or unexpired duration ignore policy for this (server_id, key)
            prev_ign = (
                db.query(ServerProblem)
                .filter(
                    ServerProblem.server_id == srv.id,
                    ServerProblem.key == k,
                    ServerProblem.is_ignored == 1,
                )
                .order_by(ServerProblem.id.desc())
                .first()
            )
            inh_ignored = 0
            inh_until = None
            inh_by = None
            inh_reason = None
            inh_mode = None
            inh_ack_at = None
            inh_ack_by = None
            if prev_ign:
                p_mode = prev_ign.ignore_mode
                if p_mode == "permanent" or (p_mode == "duration" and prev_ign.ignored_until and prev_ign.ignored_until > now):
                    inh_ignored = 1
                    inh_until = prev_ign.ignored_until
                    inh_by = prev_ign.ignored_by
                    inh_reason = prev_ign.ignored_reason
                    inh_mode = p_mode
                    inh_ack_at = now
                    inh_ack_by = prev_ign.ignored_by or "operator"

            new_prob = ServerProblem(
                server_id=srv.id,
                key=k,
                severity=inst["severity"],
                message=inst["message"],
                tip=inst.get("tip"),
                started_at=now,
                updated_at=now,
                last_active_at=now,
                context=inst.get("context"),
                auto_fix_status=None if inh_ignored else af_status,
                auto_fix_meta=None if inh_ignored else af_meta_str,
                is_ignored=inh_ignored,
                ignored_until=inh_until,
                ignored_by=inh_by,
                ignored_reason=inh_reason,
                ignore_mode=inh_mode,
                acknowledged_at=inh_ack_at,
                acknowledged_by=inh_ack_by,
            )
            db.add(new_prob)
            db.flush()
            existing_map[k] = new_prob

    # 11. Auto-Resolve Cleared Incidents
    for k, prob in existing_map.items():
        if k == "agent_stale" or k.startswith("probe_failed:") or prob.probe_id is not None:
            continue
        if k not in active_keys:
            prob.resolved_at = now
            prob.updated_at = now
            if k.startswith("ssh_active_session:"):
                prob.resolved_note = "session_closed"
            elif k.startswith("service_down:") or k in ("failed_logins", "agent_outdated") or k.startswith("disk_usage:"):
                expected_actions = (
                    ("restart_service", "start_service", "reload_service", "restart")
                    if k.startswith("service_down:")
                    else ("block_ip",)
                    if k == "failed_logins"
                    else ("update_agent",)
                    if k == "agent_outdated"
                    else ("cleanup_disk_safe",)
                )
                recent_fix = (
                    db.query(Command)
                    .filter(
                        Command.server_id == srv.id,
                        Command.action.in_(expected_actions),
                        Command.issued_by.like("System (Auto-Fix)%") | Command.issued_by.like("Auto-Fix (%"),
                        Command.created_at >= now - timedelta(minutes=10),
                    )
                    .order_by(desc(Command.id))
                    .first()
                )
                if recent_fix or prob.auto_fix_status in ("queued", "executing"):
                    prob.resolved_note = "auto_fixed"
                    prob.auto_fix_status = "succeeded"
                    db.add(AuditLog(
                        server_id=srv.id,
                        username="System",
                        action="auto_fix_success",
                        target=k,
                        result="success",
                        meta=f"{srv.hostname}: Auto-Fix resolved incident '{k}'",
                        created_at=now,
                    ))
                elif k.startswith("service_down:"):
                    svc_target = k.split(":", 1)[1].replace(".service", "").strip().lower()
                    prob.resolved_note = (
                        "suppressed_self_action"
                        if _was_pantau_self_action_window(
                            db,
                            srv.id,
                            prob.started_at,
                            now,
                            ("restart_service", "start_service", "reload_service", "restart", "reboot_host", "poweroff_host"),
                            target_service=svc_target,
                            near_start_only=True,
                        )
                        else "service_up"
                    )
                elif k.startswith("disk_usage:"):
                    prob.resolved_note = "auto"
                else:
                    prob.resolved_note = "resolved"
            elif k in ("pkg_updates", "apt_updates"):
                prob.resolved_note = "packages_updated"
            elif k.startswith(("cpu_", "ram_", "swap_", "disk_")):
                prob.resolved_note = "auto"
            else:
                prob.resolved_note = "resolved"


def _compute_disk_max_pct(raw_disks) -> float | None:
    if not raw_disks:
        return None
    try:
        items = json.loads(raw_disks) if isinstance(raw_disks, str) else raw_disks
    except (TypeError, ValueError):
        return None
    if not isinstance(items, list):
        return None
    pcts = []
    for d in items:
        if isinstance(d, dict) and d.get("pct") is not None:
            try:
                pcts.append(float(d["pct"]))
            except (TypeError, ValueError):
                pass
    return round(max(pcts), 1) if pcts else None


def _backfill_hourly_disk_pct(db: Session, start_hour: datetime, end_hour: datetime) -> int:
    rep_rows = db.execute(
        text(
            """
            SELECT server_id, DATE_FORMAT(timestamp, '%Y-%m-%d %H:00:00') AS bucket, MAX(id) AS snap_id
            FROM sys_snapshots
            WHERE timestamp >= :start_hour AND timestamp < :end_hour AND disks IS NOT NULL
            GROUP BY server_id, DATE_FORMAT(timestamp, '%Y-%m-%d %H:00:00')
            """
        ),
        {"start_hour": start_hour, "end_hour": end_hour},
    ).all()
    if not rep_rows:
        return 0
    snap_ids = [r[2] for r in rep_rows if r[2] is not None]
    disk_map: dict[int, float | None] = {}
    for i in range(0, len(snap_ids), 500):
        chunk = snap_ids[i : i + 500]
        placeholders = ",".join(f":id{j}" for j in range(len(chunk)))
        params = {f"id{j}": v for j, v in enumerate(chunk)}
        for sid_id, disks_raw in db.execute(
            text(f"SELECT id, disks FROM sys_snapshots WHERE id IN ({placeholders})"),
            params,
        ).all():
            disk_map[sid_id] = _compute_disk_max_pct(disks_raw)
    updates = []
    for server_id, bucket_str, snap_id in rep_rows:
        pct = disk_map.get(snap_id)
        if pct is not None:
            updates.append({"sid": server_id, "bucket": bucket_str, "pct": pct})
    if updates:
        db.execute(
            text("UPDATE sys_snapshots_hourly SET disk_max_pct = :pct WHERE server_id = :sid AND bucket = :bucket"),
            updates,
        )
    return len(updates)


def rollup_sys_snapshots_hourly(db: Session, max_hours_per_tick: int = 168) -> int:
    """Aggregate completed UTC hours from sys_snapshots into sys_snapshots_hourly idempotently."""
    now = utcnow()
    current_hour = now.replace(minute=0, second=0, microsecond=0)
    last_bucket = db.execute(text("SELECT MAX(bucket) FROM sys_snapshots_hourly")).scalar()
    min_snap_ts = db.execute(text("SELECT MIN(timestamp) FROM sys_snapshots")).scalar()
    if not min_snap_ts:
        return 0
    floor_hour = min_snap_ts.replace(minute=0, second=0, microsecond=0)
    if last_bucket is None:
        start_hour = max(floor_hour, current_hour - timedelta(days=40))
    else:
        # Advance past gaps >= max_hours_per_tick by jumping to the next raw snapshot timestamp >= last_bucket
        next_snap_ts = db.execute(
            text("SELECT MIN(timestamp) FROM sys_snapshots WHERE timestamp >= :lb"),
            {"lb": last_bucket + timedelta(hours=1)},
        ).scalar()
        if not next_snap_ts:
            return 0
        start_hour = max(floor_hour, next_snap_ts.replace(minute=0, second=0, microsecond=0))
    if start_hour >= current_hour:
        return 0

    end_hour = min(current_hour, start_hour + timedelta(hours=max_hours_per_tick))
    res = db.execute(
        text(
            """
            INSERT INTO sys_snapshots_hourly (
                server_id, bucket, samples,
                cpu_avg, cpu_max, load1_avg, load5_avg, load15_avg,
                mem_total, mem_used_avg, mem_avail_avg,
                swap_total, swap_used_avg, procs_avg, disk_max_pct
            )
            SELECT
                server_id,
                DATE_FORMAT(timestamp, '%Y-%m-%d %H:00:00') AS bucket,
                COUNT(*) AS samples,
                COALESCE(AVG(cpu), 0) AS cpu_avg,
                COALESCE(MAX(cpu), 0) AS cpu_max,
                AVG(load1) AS load1_avg,
                AVG(load5) AS load5_avg,
                AVG(load15) AS load15_avg,
                COALESCE(MAX(mem_total), 0) AS mem_total,
                COALESCE(ROUND(AVG(mem_used)), 0) AS mem_used_avg,
                COALESCE(ROUND(AVG(mem_avail)), 0) AS mem_avail_avg,
                COALESCE(MAX(swap_total), 0) AS swap_total,
                COALESCE(ROUND(AVG(swap_used)), 0) AS swap_used_avg,
                ROUND(AVG(procs)) AS procs_avg,
                NULL AS disk_max_pct
            FROM sys_snapshots
            WHERE timestamp >= :start_hour AND timestamp < :end_hour
            GROUP BY server_id, DATE_FORMAT(timestamp, '%Y-%m-%d %H:00:00')
            ON DUPLICATE KEY UPDATE
                samples = VALUES(samples),
                cpu_avg = VALUES(cpu_avg),
                cpu_max = VALUES(cpu_max),
                load1_avg = VALUES(load1_avg),
                load5_avg = VALUES(load5_avg),
                load15_avg = VALUES(load15_avg),
                mem_total = VALUES(mem_total),
                mem_used_avg = VALUES(mem_used_avg),
                mem_avail_avg = VALUES(mem_avail_avg),
                swap_total = VALUES(swap_total),
                swap_used_avg = VALUES(swap_used_avg),
                procs_avg = VALUES(procs_avg)
            """
        ),
        {"start_hour": start_hour, "end_hour": end_hour},
    )
    _backfill_hourly_disk_pct(db, start_hour, end_hour)
    db.commit()
    return int(res.rowcount or 0)


def run_retention_prune(db: Session) -> None:
    """Roll up hourly metrics, then prune expired sessions, old telemetry/audit/command history, and transient resolved incidents."""
    from models.command import Command, LogRequest
    from models.user import AppSession

    try:
        rollup_sys_snapshots_hourly(db)
    except Exception:
        db.rollback()
        logger.warning("sys_snapshots_hourly rollup failed; continuing retention prune", exc_info=True)

    now = utcnow()
    db.query(Command).filter(
        Command.status == "executing",
        Command.created_at < now - timedelta(minutes=10),
    ).update(
        {"status": "failed", "result": "Command execution timed out (> 10 minutes)"},
        synchronize_session=False,
    )
    db.query(AppSession).filter(AppSession.expires_at < now).delete(synchronize_session=False)
    db.query(AuditLog).filter(
        AuditLog.created_at < now - timedelta(days=_RETENTION_LIMITS["audit_logs_days"])
    ).delete(synchronize_session=False)
    db.query(Command).filter(
        Command.status.in_(["success", "failed", "executed", "canceled"]),
        Command.created_at < now - timedelta(days=_RETENTION_LIMITS["commands_days"]),
    ).delete(synchronize_session=False)
    db.query(LogRequest).filter(
        LogRequest.status.in_(["success", "failed"]),
        LogRequest.updated_at < now - timedelta(days=_RETENTION_LIMITS["log_requests_days"]),
    ).delete(synchronize_session=False)
    db.query(ServerProblem).filter(
        ServerProblem.resolved_at.isnot(None),
        ServerProblem.resolved_at < now - timedelta(days=_RETENTION_LIMITS["resolved_problems_days"]),
        (ServerProblem.is_ignored == 0) | (ServerProblem.is_ignored.is_(None)) | (ServerProblem.ignore_mode != "permanent"),
    ).delete(synchronize_session=False)

    mcut = now - timedelta(days=7)
    for _ in range(25):
        del_cnt = db.execute(
            text("DELETE FROM metrics WHERE timestamp < :cutoff LIMIT 10000"),
            {"cutoff": mcut},
        ).rowcount
        db.commit()
        if del_cnt < 10000:
            break

    # Prune unbounded telemetry tables in bounded batches to prevent disk exhaustion
    snap_cut = now - timedelta(days=14)
    for _ in range(10):
        del_cnt = db.execute(
            text("DELETE FROM sys_snapshots WHERE timestamp < :cutoff LIMIT 10000"),
            {"cutoff": snap_cut},
        ).rowcount
        db.commit()
        if del_cnt < 10000:
            break

    probe_cut = now - timedelta(days=30)
    for _ in range(10):
        del_cnt = db.execute(
            text("DELETE FROM probe_logs WHERE checked_at < :cutoff LIMIT 10000"),
            {"cutoff": probe_cut},
        ).rowcount
        db.commit()
        if del_cnt < 10000:
            break

    nd_cut = now - timedelta(days=30)
    for _ in range(10):
        del_cnt = db.execute(
            text("DELETE FROM network_metrics WHERE recorded_at < :cutoff LIMIT 10000"),
            {"cutoff": nd_cut},
        ).rowcount
        db.commit()
        if del_cnt < 10000:
            break

    fim_cut = now - timedelta(days=90)
    db.execute(
        text("DELETE FROM fim_events WHERE detected_at < :cutoff LIMIT 5000"),
        {"cutoff": fim_cut},
    )
    db.commit()

    pcut = now - timedelta(days=7)
    db.execute(
        text(
            "DELETE FROM server_problems WHERE resolved_at IS NOT NULL AND resolved_at < :pcut "
            "AND resolved_note IN ('duplicate_cleanup', 'auto', 'server_online', 'service_up') "
            "AND (is_ignored = 0 OR is_ignored IS NULL OR (ignore_mode != 'permanent' AND (ignored_until IS NULL OR ignored_until < :now_utc)))"
        ),
        {"pcut": pcut, "now_utc": now},
    )
    db.commit()
