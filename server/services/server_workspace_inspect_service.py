"""Domain service for host workspace inspection tabs (services, processes, ports, accounts, firewall, cron, packages, SSL, logs)."""

import json
from datetime import datetime, timedelta
from core.time_utils import is_agent_online, mysql_utc_unix_ts, utc_timestamp, utcnow
from fastapi import HTTPException
from sqlalchemy import desc, func
from sqlalchemy.orm import Session
from models.misc import AuditLog
from models.problem import ServerProblem
from models.server import Metric, Server, ServerExtras, Service


_LOG_GROUP_MAP = {
    "Keamanan & Sistem": "System & Security",
    "Aplikasi / Lainnya": "Applications / Other",
    "Basis Data": "Database",
    "Web Server": "Web Server",
}

_LOG_NAME_MAP = {
    "SYSTEM_ERRORS": "System Critical Errors",
    "AUTH": "SSH & Sudo Auth Log",
    "SYSLOG": "System Syslog",
    "DPKG": "Package History (dpkg.log)",
}


def _parse_json_or(raw, default):
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default


def add_monitored_service_entry(db: Session, sid: int, body: dict, username: str) -> dict:
    """Register a service/port to monitored services for a host."""
    service_name = str(body.get("service_name") or "").strip()[:100]
    process_name = str(body.get("process_name") or service_name).strip()[:100]
    try:
        port = int(body.get("port") or 0)
    except (TypeError, ValueError):
        port = 0

    if not service_name or not (1 <= port <= 65535):
        raise HTTPException(status_code=400, detail="Service name and valid port (1-65535) are required.")

    existing = db.query(Service).filter(Service.server_id == sid, Service.service_name == service_name).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"Service '{service_name}' is already monitored on this host.")

    svc = Service(
        server_id=sid,
        service_name=service_name,
        port=port,
        process_name=process_name or service_name,
        is_core=1 if body.get("is_core", True) else 0,
    )
    db.add(svc)
    db.flush()
    db.add(AuditLog(
        server_id=sid,
        username=username,
        action="service_add",
        target=f"{service_name} (port {port})",
        result="success",
        meta=f"Added monitored service {service_name} on port {port}",
        created_at=utcnow(),
    ))
    db.commit()
    return {"ok": True, "service_id": svc.id, "message": f"Service '{service_name}' added to monitoring."}


def delete_monitored_service_entry(db: Session, sid: int, svc_id: int, username: str) -> dict:
    """Remove a monitored service and its metrics."""
    svc = db.query(Service).filter(Service.id == svc_id, Service.server_id == sid).first()
    if not svc:
        raise HTTPException(status_code=404, detail="Monitored service not found")

    sname = svc.service_name
    s_clean = str(sname or "").replace(".service", "").strip().lower()
    p_clean = str(svc.process_name or "").replace(".service", "").strip().lower()
    protected_tokens = (
        "agent_pantau", "agent-pantau", "pantau-agent", "pantau-server",
        "sshd", "ssh", "systemd", "dbus", "networkmanager", "networking",
        "udev", "journald", "polkit", "getty", "logind",
        "cloudflared", "ufw", "firewalld",
    )
    if any(tok in cand for cand in (s_clean, p_clean) if cand for tok in protected_tokens):
        raise HTTPException(status_code=400, detail=f"Protected essential service '{sname}' cannot be removed from monitoring.")
    now = utcnow()
    db.query(Metric).filter(Metric.service_id == svc.id).delete(synchronize_session=False)
    s_clean = str(sname or "").replace(".service", "").strip().lower()
    if s_clean:
        db.query(ServerProblem).filter(
            ServerProblem.server_id == sid,
            ServerProblem.key.in_((f"service_down:{s_clean}", f"service_flapping:{s_clean}")),
            ServerProblem.resolved_at.is_(None),
        ).update({"resolved_at": now, "resolved_note": "service_deleted"}, synchronize_session=False)
    db.delete(svc)
    db.add(AuditLog(
        server_id=sid,
        username=username,
        action="service_remove",
        target=sname,
        result="success",
        meta=f"Removed service '{sname}' from monitoring",
        created_at=now,
    ))
    db.commit()
    return {"ok": True, "message": f"Service '{sname}' removed from monitoring."}


STALE_SERVICE_MINUTES = 15


def clean_stale_monitored_services(db: Session, sid: int, username: str) -> dict:
    """Remove monitored service entries with no metrics for >= 15m (or none at all) while host is online."""
    server = db.query(Server).filter(Server.id == sid, Server.is_active == 1).first()
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")
    now = utcnow()
    if not is_agent_online(server.last_seen, now):
        raise HTTPException(status_code=409, detail="Host is offline; stale service cleanup is unavailable.")

    cutoff = server.last_seen - timedelta(minutes=STALE_SERVICE_MINUTES)
    svcs = db.query(Service).filter(Service.server_id == sid).all()
    stale_svcs = []
    for svc in svcs:
        sname = svc.service_name or ""
        if sname.startswith("(") or sname.startswith("port-") or sname == "systemd":
            continue
        latest_ts = (
            db.query(func.max(Metric.timestamp))
            .filter(Metric.service_id == svc.id)
            .scalar()
        )
        if latest_ts is None or latest_ts < cutoff:
            stale_svcs.append(svc)

    if not stale_svcs:
        return {"ok": True, "removed_count": 0, "removed_services": [], "message": "No stale services to clean."}

    stale_ids = [s.id for s in stale_svcs]
    stale_names = sorted([s.service_name for s in stale_svcs])
    db.query(Metric).filter(Metric.service_id.in_(stale_ids)).delete(synchronize_session=False)
    for svc in stale_svcs:
        db.delete(svc)
    db.add(AuditLog(
        server_id=sid,
        username=username,
        action="service_clean",
        target=f"{len(stale_names)} stale service(s)",
        result="success",
        meta=f"Cleaned stale services: {', '.join(stale_names[:50])}",
        created_at=now,
    ))
    db.commit()
    return {
        "ok": True,
        "removed_count": len(stale_names),
        "removed_services": stale_names,
        "message": f"Cleaned {len(stale_names)} stale service(s) from monitoring.",
    }


def ignore_monitored_service_entry(db: Session, sid: int, svc_id: int, body: dict, username: str) -> dict:
    """Mute incident alerts for a monitored service for a specified duration or permanently."""
    svc = db.query(Service).filter(Service.id == svc_id, Service.server_id == sid).first()
    if not svc:
        raise HTTPException(status_code=404, detail="Monitored service not found")

    duration = str(body.get("duration", "permanent")).lower().strip()
    reason = str(body.get("reason", "")).strip()[:255] or f"Ignored by {username}"
    now = utcnow()
    dur_map = {"2h": timedelta(hours=2), "24h": timedelta(hours=24), "7d": timedelta(days=7), "30d": timedelta(days=30)}
    until = now + dur_map[duration] if duration in dur_map else None
    ignore_mode = "duration" if until else "permanent"

    svc.is_ignored = 1
    svc.ignored_until = until
    svc.ignored_by = username
    svc.ignored_reason = reason
    svc.ignore_mode = ignore_mode

    prob = db.query(ServerProblem).filter(
        ServerProblem.server_id == sid,
        ServerProblem.key == f"service_down:{svc.service_name}",
        ServerProblem.resolved_at.is_(None),
    ).first()
    if prob:
        prob.is_ignored = 1
        prob.ignored_until = until
        prob.ignored_by = username
        prob.ignored_reason = reason
        prob.ignore_mode = ignore_mode
        prob.updated_at = now
        if not prob.acknowledged_at:
            prob.acknowledged_at = now
            prob.acknowledged_by = username

    db.add(AuditLog(
        server_id=sid,
        username=username,
        action="problem_ignore",
        target=f"Service {svc.service_name}",
        result=f"ignored ({duration})",
        meta=reason,
        created_at=now,
    ))
    db.commit()
    return {"ok": True, "message": f"Alerts ignored for '{svc.service_name}'."}


def unignore_monitored_service_entry(db: Session, sid: int, svc_id: int, username: str) -> dict:
    """Resume incident monitoring for a previously ignored service."""
    svc = db.query(Service).filter(Service.id == svc_id, Service.server_id == sid).first()
    if not svc:
        raise HTTPException(status_code=404, detail="Monitored service not found")

    svc.is_ignored = 0
    svc.ignored_until = None
    svc.ignored_reason = None
    svc.ignore_mode = None

    db.query(ServerProblem).filter(
        ServerProblem.server_id == sid,
        ServerProblem.key == f"service_down:{svc.service_name}",
    ).update({
        ServerProblem.is_ignored: 0,
        ServerProblem.ignored_until: None,
        ServerProblem.ignored_reason: None,
        ServerProblem.ignore_mode: None,
    }, synchronize_session=False)

    db.add(AuditLog(
        server_id=sid,
        username=username,
        action="problem_unignore",
        target=f"Service {svc.service_name}",
        result="monitoring resumed",
        created_at=utcnow(),
    ))
    db.commit()
    return {"ok": True, "message": f"Monitoring resumed for '{svc.service_name}'."}


def get_monitored_service_history_payload(db: Session, sid: int, svc_id: int, range_str: str) -> dict:
    """Return uptime timeline, active connections, and response time history for a monitored service."""
    svc = db.query(Service).filter(Service.id == svc_id, Service.server_id == sid).first()
    if not svc:
        raise HTTPException(status_code=404, detail="Monitored service not found")

    now = utcnow()
    if range_str == "today":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        span = max(now - start, timedelta(minutes=5))
    else:
        span = {
            "1h": timedelta(hours=1),
            "6h": timedelta(hours=6),
            "24h": timedelta(hours=24),
            "7d": timedelta(days=7),
            "30d": timedelta(days=30),
        }.get(range_str)
        if not span:
            raise HTTPException(status_code=400, detail="Unsupported time range")
        start = now - span

    step_secs = max(int(span.total_seconds() / 120), 30)
    rows = (
        db.query(
            (func.floor(mysql_utc_unix_ts(Metric.timestamp) / step_secs) * step_secs).label("tb"),
            func.count(Metric.id),
            func.sum(getattr(func, "if")(Metric.status == "up", 1, 0)),
            func.avg(Metric.active_connections),
            func.avg(Metric.response_time_ms),
        )
        .filter(Metric.service_id == svc_id, Metric.timestamp >= start, Metric.timestamp <= now)
        .group_by("tb")
        .order_by("tb")
        .all()
    )
    points = []
    for tb, n, ups, conns, rt in rows:
        up_ratio = (int(ups or 0) / n) if n else None
        points.append({
            "t": int(tb),
            "up_ratio": round(up_ratio, 3) if up_ratio is not None else None,
            "samples": int(n),
            "conns": round(float(conns), 1) if conns is not None else 0,
            "rt": round(float(rt), 1) if rt is not None else None,
        })

    latest = db.query(Metric).filter(Metric.service_id == svc_id).order_by(desc(Metric.timestamp)).first()
    return {
        "ok": True,
        "service": {"id": svc.id, "name": svc.service_name, "port": svc.port},
        "range": range_str,
        "from": int(utc_timestamp(start)),
        "to": int(utc_timestamp(now)),
        "now": {
            "status": latest.status if latest else "unknown",
            "connections": latest.active_connections if latest else 0,
            "response_time_ms": latest.response_time_ms if latest else None,
        },
        "points": points,
    }


def get_server_processes_payload(db: Session, sid: int) -> dict:
    """Return deduplicated top CPU/memory processes for a host."""
    extras = db.query(ServerExtras).filter(ServerExtras.server_id == sid).first()
    if not extras or not extras.top_procs:
        return {"ok": True, "processes": []}
    data = _parse_json_or(extras.top_procs, [])
    if isinstance(data, dict):
        proc_map = {}
        for p in (data.get("cpu") or []) + (data.get("mem") or []):
            pid = p.get("pid")
            if not pid:
                continue
            if pid not in proc_map:
                proc_map[pid] = {
                    "pid": pid,
                    "user": p.get("user") or "unknown",
                    "cpu": float(p.get("cpu") or 0.0),
                    "mem": float(p.get("mem") or 0.0),
                    "state": p.get("state") or "S",
                    "cmd": p.get("comm") or p.get("cmd") or "-",
                }
            else:
                if p.get("mem") is not None:
                    proc_map[pid]["mem"] = max(proc_map[pid]["mem"], float(p.get("mem") or 0.0))
                if p.get("cpu") is not None:
                    proc_map[pid]["cpu"] = max(proc_map[pid]["cpu"], float(p.get("cpu") or 0.0))
                if p.get("state"):
                    proc_map[pid]["state"] = p.get("state")
        return {"ok": True, "processes": list(proc_map.values())}
    if isinstance(data, list):
        return {"ok": True, "processes": data}
    return {"ok": True, "processes": []}


def get_server_ports_payload(db: Session, sid: int) -> dict:
    """Return normalized listening sockets/ports for a host."""
    extras = db.query(ServerExtras).filter(ServerExtras.server_id == sid).first()
    if not extras or not extras.listening_ports:
        return {"ok": True, "ports": []}
    data = _parse_json_or(extras.listening_ports, [])
    normalized = []
    if isinstance(data, list):
        for p in data:
            if not isinstance(p, dict):
                continue
            ip_val = p.get("ip") or p.get("bind") or p.get("address") or "0.0.0.0"
            is_loop = bool(p.get("is_loopback")) or ip_val.startswith(("127.", "::1"))
            is_pub = p.get("is_public") if "is_public" in p else (not is_loop)
            normalized.append({
                "port": p.get("port"),
                "proto": (p.get("proto") or "tcp").lower(),
                "ip": ip_val,
                "bind": ip_val,
                "proc": p.get("proc") or p.get("service") or p.get("program") or p.get("process") or "-",
                "pid": p.get("pid"),
                "pname": p.get("pname") or "",
                "is_loopback": is_loop,
                "is_public": bool(is_pub),
            })
    return {"ok": True, "ports": normalized}


def get_server_accounts_payload(db: Session, sid: int) -> dict:
    """Return local user accounts and system groups."""
    extras = db.query(ServerExtras).filter(ServerExtras.server_id == sid).first()
    return {
        "ok": True,
        "accounts": _parse_json_or(extras.accounts, []) if extras else [],
        "groups": _parse_json_or(extras.system_groups, []) if extras else [],
    }


def get_server_firewall_payload(db: Session, sid: int) -> dict:
    """Return UFW firewall status and rules."""
    extras = db.query(ServerExtras).filter(ServerExtras.server_id == sid).first()
    default_fw = {"status": "unknown", "rules": [], "blocked_ips": []}
    data = _parse_json_or(extras.firewall, default_fw) if (extras and extras.firewall) else default_fw
    return {"ok": True, "firewall": data}


def get_server_cron_payload(db: Session, sid: int) -> dict:
    """Return scheduled cron jobs and systemd timers."""
    extras = db.query(ServerExtras).filter(ServerExtras.server_id == sid).first()
    default_cron = {"jobs": []}
    data = _parse_json_or(extras.cron_jobs, default_cron) if (extras and extras.cron_jobs) else default_cron
    return {"ok": True, "cron": data}


def get_server_packages_payload(db: Session, sid: int) -> dict:
    """Return merged installed and upgradable OS packages."""
    extras = db.query(ServerExtras).filter(ServerExtras.server_id == sid).first()
    if not extras:
        return {"ok": True, "packages": [], "upgradable_count": 0}

    apt_map = {}
    for item in _parse_json_or(extras.apt_packages, []):
        if isinstance(item, dict) and item.get("name"):
            apt_map[item["name"]] = item

    installed_list = _parse_json_or(extras.installed_packages, [])
    if not isinstance(installed_list, list):
        installed_list = []

    packages = []
    seen = set()
    for pkg in installed_list:
        if not isinstance(pkg, dict) or not pkg.get("name"):
            continue
        name = pkg["name"]
        seen.add(name)
        upg = apt_map.get(name)
        packages.append({
            "name": name,
            "current_version": (upg.get("current_version") if upg else None) or pkg.get("version") or "-",
            "candidate_version": (upg.get("new_version") or upg.get("candidate_version") or upg.get("version")) if upg else None,
            "arch": pkg.get("arch") or "",
            "size_kb": pkg.get("size_kb") or 0,
            "summary": pkg.get("summary") or "",
            "is_user": bool(pkg.get("is_user")),
            "is_upgradable": bool(upg),
            "status": pkg.get("status") or "installed",
        })

    for name, upg in apt_map.items():
        if name not in seen:
            packages.append({
                "name": name,
                "current_version": upg.get("current_version") or "-",
                "candidate_version": upg.get("candidate_version") or upg.get("new_version") or upg.get("version") or "-",
                "arch": "",
                "size_kb": 0,
                "summary": ", ".join(upg.get("services") or []),
                "is_user": False,
                "is_upgradable": True,
                "status": "installed",
            })

    packages.sort(key=lambda x: (0 if x["is_upgradable"] else 1, x["name"].lower()))
    upg_cnt = extras.apt_upgradable if extras.apt_upgradable is not None else len(apt_map)
    return {"ok": True, "packages": packages, "upgradable_count": upg_cnt}


def get_server_ssl_payload(db: Session, sid: int) -> dict:
    """Return discovered SSL/TLS certificates for a host."""
    extras = db.query(ServerExtras).filter(ServerExtras.server_id == sid).first()
    certs = _parse_json_or(extras.ssl_certs, []) if (extras and extras.ssl_certs) else []
    return {"ok": True, "certs": certs}


def _normalize_available_logs(avail_data: list) -> list:
    normalized = []
    for item in avail_data:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        entry = dict(item)
        grp = str(entry.get("group") or "System").strip()
        if grp in _LOG_GROUP_MAP:
            grp = _LOG_GROUP_MAP[grp]
        elif grp.startswith("Layanan ("):
            grp = "Service (" + grp[len("Layanan ("):]
        entry["group"] = grp
        src_id = str(entry.get("id"))
        if src_id in _LOG_NAME_MAP:
            entry["name"] = _LOG_NAME_MAP[src_id]
        normalized.append(entry)
    return normalized


def get_server_logs_payload(db: Session, sid: int) -> dict:
    """Return recent system logs and normalized available log sources."""
    extras = db.query(ServerExtras).filter(ServerExtras.server_id == sid).first()
    logs_data = _parse_json_or(extras.system_logs, []) if (extras and extras.system_logs) else []
    avail_raw = _parse_json_or(getattr(extras, "available_logs", None), []) if extras else []
    if not avail_raw:
        avail_data = [
            {"id": "SYSTEM_ERRORS", "group": "System & Security", "name": "System Critical Errors", "desc": "journalctl -p 0..3"},
            {"id": "AUTH", "group": "System & Security", "name": "SSH & Sudo Auth Log", "desc": "/var/log/auth.log"},
            {"id": "SYSLOG", "group": "System & Security", "name": "System Syslog", "desc": "/var/log/syslog"},
            {"id": "DPKG", "group": "System & Security", "name": "Package History (dpkg.log)", "desc": "/var/log/dpkg.log"},
        ]
    else:
        avail_data = _normalize_available_logs(avail_raw)
    return {"ok": True, "logs": logs_data, "available_logs": avail_data}


def get_server_security_scan_payload(db: Session, sid: int) -> dict:
    """Return host posture, web exposure, webshell scan, quarantine, and whitelist data for a host."""
    extras = db.query(ServerExtras).filter(ServerExtras.server_id == sid).first()
    sec = _parse_json_or(extras.security, {}) if (extras and extras.security) else {}
    if not isinstance(sec, dict):
        sec = {}
    posture = sec.get("host_posture")
    if not isinstance(posture, dict):
        posture = {"score": None, "passed_count": 0, "failed_count": 0, "total_count": 0, "scanned_at": None, "checks": []}
    web_exposure = sec.get("web_exposure")
    if not isinstance(web_exposure, dict):
        web_exposure = {"scanned_at": None, "webroots": [], "port_exposures": [], "sensitive_files": []}
    webshell_scan = sec.get("webshell_scan")
    if not isinstance(webshell_scan, dict):
        webshell_scan = {"scanned_at": None, "duration_ms": 0, "scanned_files": 0, "roots": [], "findings": [], "truncated": False}
    quarantined = sec.get("quarantined_files")
    if not isinstance(quarantined, list):
        quarantined = []
    ignored = [str(x) for x in (sec.get("ignored_posture_checks") or []) if x]
    ignored_hashes = [str(x) for x in (sec.get("ignored_webshell_hashes") or []) if x]
    return {
        "ok": True,
        "host_posture": posture,
        "ignored_checks": ignored,
        "web_exposure": web_exposure,
        "webshell_scan": webshell_scan,
        "quarantined_files": quarantined,
        "ignored_webshell_hashes": ignored_hashes,
    }


def toggle_webshell_ignore_entry(db: Session, sid: int, file_hash: str, ignore: bool, username: str) -> dict:
    """Add or remove a file SHA-256 hash from the webshell whitelist."""
    fhash = str(file_hash or "").strip().lower()[:64]
    if not fhash:
        raise HTTPException(status_code=400, detail="sha256 is required.")
    extras = db.query(ServerExtras).filter(ServerExtras.server_id == sid).first()
    if not extras:
        extras = ServerExtras(server_id=sid)
        db.add(extras)
        db.flush()
    sec = _parse_json_or(extras.security, {}) if extras.security else {}
    if not isinstance(sec, dict):
        sec = {}
    ignored = [str(x) for x in (sec.get("ignored_webshell_hashes") or []) if x]
    if ignore and fhash not in ignored:
        ignored.append(fhash)
    elif not ignore and fhash in ignored:
        ignored = [x for x in ignored if x != fhash]
    sec["ignored_webshell_hashes"] = ignored
    extras.security = json.dumps(sec, ensure_ascii=False)
    db.add(AuditLog(
        server_id=sid,
        username=username,
        action="security_webshell_ignore" if ignore else "security_webshell_unignore",
        target=fhash[:16],
        result="success",
        meta=f"{'Whitelisted' if ignore else 'Removed whitelist for'} webshell hash {fhash[:16]}",
        created_at=utcnow(),
    ))
    db.commit()
    return {"ok": True, "ignored_webshell_hashes": ignored}


def toggle_posture_ignore_entry(db: Session, sid: int, check_id: str, ignore: bool, username: str) -> dict:
    """Add or remove a posture check ID from the host's whitelist."""
    cid = str(check_id or "").strip()[:64]
    if not cid:
        raise HTTPException(status_code=400, detail="check_id is required.")
    extras = db.query(ServerExtras).filter(ServerExtras.server_id == sid).first()
    if not extras:
        extras = ServerExtras(server_id=sid)
        db.add(extras)
        db.flush()
    sec = _parse_json_or(extras.security, {}) if extras.security else {}
    if not isinstance(sec, dict):
        sec = {}
    ignored = [str(x) for x in (sec.get("ignored_posture_checks") or []) if x]
    if ignore and cid not in ignored:
        ignored.append(cid)
    elif not ignore and cid in ignored:
        ignored = [x for x in ignored if x != cid]
    sec["ignored_posture_checks"] = ignored
    extras.security = json.dumps(sec, ensure_ascii=False)
    if ignore:
        db.query(ServerProblem).filter(
            ServerProblem.server_id == sid,
            ServerProblem.key == f"posture:{cid}",
            ServerProblem.resolved_at.is_(None),
        ).update({"resolved_at": utcnow()}, synchronize_session=False)
    db.add(AuditLog(
        server_id=sid,
        username=username,
        action="security_posture_ignore" if ignore else "security_posture_unignore",
        target=cid,
        result="success",
        meta=f"{'Whitelisted' if ignore else 'Re-enabled'} posture check {cid}",
        created_at=utcnow(),
    ))
    db.commit()
    return {"ok": True, "ignored_checks": ignored}
