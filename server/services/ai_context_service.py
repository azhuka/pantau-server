"""Incident-aware context assembler and secret redactor for AI Advisor.

Collects strictly read-only telemetry from pantau_db, enforces RBAC and
master-admin concealment, trims payloads to token budgets, and redacts secrets.
"""

import json
import re
from typing import Any

from fastapi import HTTPException
from sqlalchemy import desc
from sqlalchemy.orm import Session

from core.time_utils import utcnow, is_agent_online
from core.utils import parse_allowed_server_ids
from models.fim import FIMEvent, FIMPath
from models.network_device import NetworkDevice
from models.probe import ProbeTarget
from models.problem import ServerProblem
from models.server import Server, ServerExtras, SystemSnapshot
from models.user import User
from services.problem_helpers import _NON_DAEMON_UNITS

_SECRET_PATTERNS = [
    (re.compile(r"(?i)(authorization\s*:\s*bearer\s+)[^\s\"']+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9\-._~+/]+=*"), r"\1[REDACTED]"),
    (re.compile(r"(?i)((?:api[_-]?key|secret|password|passwd|pwd|token|auth_token|private_key)\s*[=:]\s*[\"']?)[^\s\"',;]+"), r"\1[REDACTED]"),
    (re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"), "[REDACTED_PRIVATE_KEY]"),
    (re.compile(r"(?i)\bmaster[-_]?admin\b"), "System"),
]


def redact_secrets(text: str) -> str:
    """Strip credentials, tokens, private keys, and master-admin references."""
    if not text:
        return ""
    cleaned = str(text)
    for pattern, repl in _SECRET_PATTERNS:
        cleaned = pattern.sub(repl, cleaned)
    return cleaned


def _redact_obj(obj: Any) -> Any:
    if isinstance(obj, str):
        return redact_secrets(obj)
    if isinstance(obj, list):
        return [_redact_obj(item) for item in obj]
    if isinstance(obj, dict):
        return {k: _redact_obj(v) for k, v in obj.items()}
    return obj


def _trim_tail(text: str | None, max_chars: int = 1800) -> str:
    if not text:
        return ""
    s = str(text).strip()
    if len(s) <= max_chars:
        return s
    return "...[truncated]...\n" + s[-max_chars:]


def _trim_head(text: str | None, max_chars: int = 1800) -> str:
    if not text:
        return ""
    s = str(text).strip()
    if len(s) <= max_chars:
        return s
    return s[:max_chars] + "\n...[truncated]..."


def _safe_json_slice(raw: str | None, max_chars: int = 1800) -> Any:
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
        dumped = json.dumps(parsed, ensure_ascii=False)
        if len(dumped) <= max_chars:
            return parsed
        return _trim_head(dumped, max_chars)
    except (json.JSONDecodeError, TypeError):
        return _trim_head(raw, max_chars)


def _filter_host_systemd_units(raw_units: str | None, max_chars: int = 1600) -> Any:
    """Filter out noisy non-daemon timer units and OTA agent restart counters."""
    if not raw_units:
        return None
    try:
        parsed = json.loads(raw_units)
    except (json.JSONDecodeError, TypeError):
        return _safe_json_slice(raw_units, max_chars)
    if not isinstance(parsed, list):
        return _safe_json_slice(raw_units, max_chars)
    os_noise_prefixes = ("console-getty", "container-getty", "getty@", "serial-getty", "systemd-", "user@")
    failed_rows = []
    app_rows = []
    os_rows = []
    for item in parsed:
        if not isinstance(item, dict):
            continue
        uname = str(item.get("name") or item.get("unit") or "").replace(".service", "").strip().lower()
        if uname in _NON_DAEMON_UNITS:
            continue
        entry = {
            "name": uname,
            "active": item.get("active"),
            "sub": item.get("sub"),
            "boot": item.get("boot"),
        }
        if uname not in ("agent_pantau", "agent-pantau", "pantau-agent", "pantau-server") and item.get("n_restarts"):
            entry["n_restarts"] = item.get("n_restarts")
        if str(item.get("active") or "").lower() == "failed" or str(item.get("sub") or "").lower() == "failed":
            failed_rows.append(entry)
        elif uname.startswith(os_noise_prefixes):
            os_rows.append(entry)
        else:
            app_rows.append(entry)
    return _safe_json_slice(json.dumps(failed_rows + app_rows + os_rows, ensure_ascii=False), max_chars)


def _compact_listening_ports(raw_ports: str | None, max_chars: int = 1200) -> Any:
    """Prioritize TCP listeners and compact fields so AI sees all service ports without truncation."""
    if not raw_ports:
        return None
    try:
        parsed = json.loads(raw_ports)
    except (json.JSONDecodeError, TypeError):
        return _safe_json_slice(raw_ports, max_chars)
    if not isinstance(parsed, list):
        return _safe_json_slice(raw_ports, max_chars)
    seen: set[tuple[str, Any, str]] = set()
    tcp_rows = []
    other_rows = []
    for item in parsed:
        if not isinstance(item, dict):
            continue
        proto = str(item.get("proto") or "").lower()
        port = item.get("port")
        pname = str(item.get("pname") or item.get("proc") or "")
        key = (proto, port, pname)
        if key in seen:
            continue
        seen.add(key)
        compact = {"proto": proto, "ip": item.get("ip"), "port": port, "pname": pname}
        if proto.startswith("tcp"):
            tcp_rows.append(compact)
        else:
            other_rows.append(compact)
    return _safe_json_slice(json.dumps(tcp_rows + other_rows, ensure_ascii=False), max_chars)


def _iso(dt: Any) -> str | None:
    return dt.isoformat() if dt else None


def _format_environment(env_val: Any) -> str:
    if env_val == "production_core":
        return "Production Core"
    if env_val == "production_standard":
        return "Production Standard"
    if env_val == "non_production":
        return "Non-Production"
    return "Production Core"


def _select_extras_for_incident(key: str, extras: ServerExtras) -> dict[str, Any]:
    """Slice ServerExtras fields based on incident key to keep context compact."""
    k = (key or "").lower()
    selected: dict[str, Any] = {
        "os_label": extras.os_label,
        "kernel": extras.kernel,
        "arch": extras.arch,
        "agent_version": extras.agent_version,
    }

    if any(t in k for t in ("cpu", "load", "ram", "mem", "swap", "oom")):
        selected["top_procs"] = _safe_json_slice(extras.top_procs, 800)
        selected["kernel_events"] = _trim_tail(extras.kernel_events, 600)

    if any(t in k for t in ("disk", "inode", "fs", "readonly", "ro_")):
        selected["kernel_events"] = _trim_tail(extras.kernel_events, 700)
        selected["system_logs"] = _trim_tail(extras.system_logs, 700)

    if k.startswith("fim_anomaly:") or "fim" in k:
        # Keep FIM incidents strictly scoped to the changed path; do not leak
        # unrelated firewall/listening_ports/system_logs noise into the prompt.
        return selected

    if any(t in k for t in ("ssh", "auth", "sec")):
        selected["security"] = _safe_json_slice(extras.security, 700)
        selected["system_logs"] = _trim_tail(extras.system_logs, 700)

    if any(t in k for t in ("firewall", "port")):
        selected["firewall"] = _safe_json_slice(extras.firewall, 600)
        selected["listening_ports"] = _compact_listening_ports(extras.listening_ports, 1200)

    if any(t in k for t in ("svc", "service", "unit", "agent", "offline", "down", "probe")):
        selected["systemd_units"] = _filter_host_systemd_units(extras.systemd_units, 800)
        selected["listening_ports"] = _compact_listening_ports(extras.listening_ports, 1200)
        selected["system_logs"] = _trim_tail(extras.system_logs, 800)

    if len(selected) <= 4:
        selected["top_procs"] = _safe_json_slice(extras.top_procs, 600)
        selected["systemd_units"] = _filter_host_systemd_units(extras.systemd_units, 600)
        selected["listening_ports"] = _compact_listening_ports(extras.listening_ports, 1000)
        selected["system_logs"] = _trim_tail(extras.system_logs, 700)

    return selected


def _serialize_telemetry_snapshots(snaps: list[SystemSnapshot], include_net: bool = False) -> list[dict[str, Any]]:
    """Serialize up to 3 snapshots, keeping disks/net only on the latest snapshot."""
    rows: list[dict[str, Any]] = []
    for idx, s in enumerate(snaps):
        item: dict[str, Any] = {
            "timestamp": _iso(s.timestamp),
            "cpu_pct": s.cpu,
            "load1": s.load1,
            "load5": s.load5,
            "mem_used_pct": round((s.mem_used / s.mem_total) * 100.0, 1) if s.mem_total and s.mem_used is not None else None,
            "swap_used_pct": round((s.swap_used / s.swap_total) * 100.0, 1) if s.swap_total and s.swap_used is not None else None,
            "procs": s.procs,
            "uptime_secs": s.uptime_secs,
        }
        if idx == 0:
            item["disks"] = _safe_json_slice(s.disks, 500)
            if include_net:
                item["net"] = _safe_json_slice(s.net, 500)
        rows.append(item)
    return rows


def build_incident_context(db: Session, problem_id: int, user: User | None = None) -> tuple[ServerProblem, dict[str, Any]]:
    """Assemble RBAC-checked, secret-redacted context for an incident."""
    problem = db.query(ServerProblem).filter(ServerProblem.id == problem_id).first()
    if not problem:
        raise HTTPException(status_code=404, detail="Incident not found.")

    allowed_ids = parse_allowed_server_ids(user)
    if allowed_ids is not None and problem.server_id is not None:
        if problem.server_id not in allowed_ids:
            raise HTTPException(status_code=403, detail="Access denied: You do not have permission for this host.")

    ctx: dict[str, Any] = {
        "incident": {
            "key": problem.key,
            "severity": problem.severity,
            "message": problem.message,
            "static_tip": problem.tip,
            "started_at": _iso(problem.started_at),
            "resolved_at": _iso(problem.resolved_at),
            "recorded_context": _safe_json_slice(problem.context, 800),
        }
    }

    if problem.server_id is not None:
        srv = db.query(Server).filter(Server.id == problem.server_id).first()
        if srv:
            ctx["host"] = {
                "id": srv.id,
                "hostname": srv.hostname,
                "ip_address": srv.ip_address,
                "group_name": srv.group_name,
                "environment": _format_environment(srv.environment),
                "is_proxmox_ha": bool(srv.is_proxmox_ha),
                "is_isolated_net": bool(srv.is_isolated_net),
                "is_maintenance": bool(srv.is_maintenance),
                "last_seen": _iso(srv.last_seen),
            }
            if not (problem.key or "").startswith("fim_anomaly:"):
                snaps = (
                    db.query(SystemSnapshot)
                    .filter(SystemSnapshot.server_id == srv.id)
                    .order_by(desc(SystemSnapshot.timestamp))
                    .limit(3)
                    .all()
                )
                ctx["recent_telemetry"] = _serialize_telemetry_snapshots(snaps, include_net=True)
            extras = db.query(ServerExtras).filter(ServerExtras.server_id == srv.id).first()
            if extras:
                ctx["host_extras"] = _select_extras_for_incident(problem.key, extras)

    if problem.key and problem.key.startswith("fim_anomaly:") and problem.server_id is not None:
        fim_path = problem.key.split("fim_anomaly:", 1)[1]
        fp = (
            db.query(FIMPath)
            .filter(FIMPath.server_id == problem.server_id, FIMPath.path == fim_path)
            .first()
        )
        ev = (
            db.query(FIMEvent)
            .filter(FIMEvent.server_id == problem.server_id, FIMEvent.path == fim_path)
            .order_by(desc(FIMEvent.detected_at))
            .first()
        )
        fim_details: dict[str, Any] = {"path": fim_path}
        if fp:
            fim_details.update({
                "status": fp.status,
                "category": fp.category,
                "size_human": fp.size_human,
                "size_detail": fp.size_detail,
                "permissions": fp.permissions,
                "owner_group": fp.owner_group,
                "last_checked_at": _iso(fp.last_checked_at),
            })
        if ev:
            fim_details["latest_event"] = {
                "event_type": ev.event_type,
                "details": ev.details,
                "detected_at": _iso(ev.detected_at),
            }
        ctx["fim_details"] = fim_details

    if problem.probe_id is not None:
        probe = db.query(ProbeTarget).filter(ProbeTarget.id == problem.probe_id).first()
        if probe:
            ctx["probe"] = {
                "name": probe.name,
                "probe_type": probe.probe_type,
                "target": probe.target,
                "port": probe.port,
                "status": probe.status,
                "last_latency_ms": probe.last_latency_ms,
                "last_status_code": probe.last_status_code,
                "last_error": probe.last_error,
                "ssl_days_remaining": probe.ssl_days_remaining,
                "consecutive_failures": probe.consecutive_failures,
                "uptime_24h": probe.uptime_24h,
            }

    if problem.network_device_id is not None:
        dev = db.query(NetworkDevice).filter(NetworkDevice.id == problem.network_device_id).first()
        if dev:
            ctx["network_device"] = {
                "name": dev.name,
                "ip_address": dev.ip_address,
                "vendor": dev.vendor,
                "sys_name": dev.sys_name,
                "status": dev.status,
                "gateway_ip": dev.gateway_ip,
                "gateway_status": dev.gateway_status,
                "gateway_latency_ms": dev.gateway_latency_ms,
                "cpu_pct": dev.cpu_pct,
                "mem_pct": dev.mem_pct,
                "uptime_secs": dev.uptime_secs,
                "last_error": dev.last_error,
            }

    return problem, _redact_obj(ctx)


def build_host_health_context(db: Session, server_id: int, user: User | None = None) -> tuple[Server, dict[str, Any]]:
    """Assemble RBAC-checked, secret-redacted host health telemetry context."""
    if user is not None and not user.can_access_server(server_id):
        raise HTTPException(status_code=403, detail="Access denied: You do not have permission for this host.")

    srv = db.query(Server).filter(Server.id == server_id).first()
    if not srv:
        raise HTTPException(status_code=404, detail="Server not found.")

    snaps = (
        db.query(SystemSnapshot)
        .filter(SystemSnapshot.server_id == srv.id)
        .order_by(desc(SystemSnapshot.timestamp))
        .limit(6)
        .all()
    )
    extras = db.query(ServerExtras).filter(ServerExtras.server_id == srv.id).first()
    active_problems = (
        db.query(ServerProblem)
        .filter(ServerProblem.server_id == srv.id, ServerProblem.resolved_at.is_(None))
        .order_by(desc(ServerProblem.started_at))
        .limit(10)
        .all()
    )

    now = utcnow()
    ctx: dict[str, Any] = {
        "host": {
            "id": srv.id,
            "hostname": srv.hostname,
            "ip_address": srv.ip_address,
            "group_name": srv.group_name,
            "environment": _format_environment(srv.environment),
            "is_online": is_agent_online(srv.last_seen, now),
            "is_proxmox_ha": bool(srv.is_proxmox_ha),
            "is_isolated_net": bool(srv.is_isolated_net),
            "is_maintenance": bool(srv.is_maintenance),
            "last_seen": _iso(srv.last_seen),
        },
        "recent_telemetry": _serialize_telemetry_snapshots(snaps, include_net=False),
        "active_incidents": [
            {
                "id": p.id,
                "key": p.key,
                "severity": p.severity,
                "message": p.message,
                "started_at": _iso(p.started_at),
                **({"details": _safe_json_slice(p.details, 400)} if getattr(p, "details", None) else {}),
            }
            for p in active_problems
        ],
        "probe_targets": [
            {
                "id": pt.id,
                "name": pt.name,
                "probe_type": pt.probe_type,
                "target": pt.target,
                "status": pt.status,
                "last_error": pt.last_error,
                "last_status_code": pt.last_status_code,
                "last_latency_ms": pt.last_latency_ms,
                "ssl_days_remaining": pt.ssl_days_remaining,
                "ssl_expires_at": _iso(pt.ssl_expires_at),
            }
            for pt in db.query(ProbeTarget).filter(ProbeTarget.server_id == srv.id, ProbeTarget.is_active == 1).all()
        ],
    }

    if extras:
        ctx["host_extras"] = {
            "os_label": extras.os_label,
            "kernel": extras.kernel,
            "arch": extras.arch,
            "agent_version": extras.agent_version,
            "systemd_units": _filter_host_systemd_units(extras.systemd_units, 1600),
            "listening_ports": _compact_listening_ports(extras.listening_ports, 1200),
            "top_procs": _safe_json_slice(extras.top_procs, 1200),
            "backup_status": _safe_json_slice(extras.backup_status, 600),
        }

    return srv, _redact_obj(ctx)


def build_assets_briefing_context(db: Session, user: User | None = None) -> dict[str, Any]:
    """Assemble RBAC-filtered, secret-redacted macro summary across monitored assets."""
    srv_q = db.query(Server)
    prob_q = db.query(ServerProblem).filter(ServerProblem.resolved_at.is_(None))
    allowed_ids = parse_allowed_server_ids(user)
    if allowed_ids is not None:
        if not allowed_ids:
            return {
                "assets_summary": {"total": 0, "online": 0, "offline": 0, "maintenance": 0},
                "offline_hosts": [],
                "active_incidents": [],
            }
        srv_q = srv_q.filter(Server.id.in_(allowed_ids))
        prob_q = prob_q.filter(ServerProblem.server_id.in_(allowed_ids))

    now = utcnow()
    servers = srv_q.order_by(Server.id).all()
    srv_map = {s.id: s for s in servers}
    online_map = {s.id: is_agent_online(s.last_seen, now) for s in servers}
    offline_hosts = [
        {
            "id": s.id,
            "hostname": s.hostname,
            "ip_address": s.ip_address,
            "environment": _format_environment(s.environment),
            "is_maintenance": bool(s.is_maintenance),
            "last_seen": _iso(s.last_seen),
        }
        for s in servers
        if not online_map[s.id]
    ][:15]

    all_open = prob_q.order_by(desc(ServerProblem.started_at)).limit(50).all()
    problems = [p for p in all_open if not getattr(p, "is_ignored", 0)][:25]
    ignored_count = sum(1 for p in all_open if getattr(p, "is_ignored", 0))
    ctx = {
        "assets_summary": {
            "total": len(servers),
            "online": sum(1 for s in servers if online_map[s.id]),
            "offline": sum(1 for s in servers if not online_map[s.id]),
            "maintenance": sum(1 for s in servers if s.is_maintenance),
            "active_incidents": len(problems),
            "ignored_incidents": ignored_count,
        },
        "offline_hosts": offline_hosts,
        "active_incidents": [
            {
                "id": p.id,
                "server_id": p.server_id,
                "hostname": srv_map[p.server_id].hostname if p.server_id in srv_map else None,
                "environment": _format_environment(srv_map[p.server_id].environment) if p.server_id in srv_map else None,
                "key": p.key,
                "severity": p.severity,
                "message": p.message,
                "started_at": _iso(p.started_at),
            }
            for p in problems
        ],
    }
    return _redact_obj(ctx)
