"""Domain service for asset inventory, server details, maintenance state, and lifecycle."""

import json
import secrets
from datetime import datetime, timedelta
from core.time_utils import utcnow, is_agent_online
from sqlalchemy import func, desc
from sqlalchemy.orm import Session
from core.utils import hash_api_key
from models.misc import AuditLog
from models.problem import ServerProblem
from models.probe import ProbeTarget
from models.server import Server, ServerExtras, Service, SystemSnapshot, Metric
from models.user import User
from services.problem_service import DEFAULT_THRESHOLDS, sync_maintenance_state


def classify_platform(platform_dict: dict | None, override: str | None = None) -> dict:
    """Classify host platform type as LXC container, VM, baremetal, or auto-detect pending."""
    if override == "baremetal":
        return {"type": "baremetal", "label": "Baremetal", "short_label": "Baremetal", "virt": "Baremetal"}
    if override == "vm":
        return {"type": "vm", "label": "Virtual Machine (VM)", "short_label": "VM", "virt": "VM"}
    if override == "lxc":
        return {"type": "lxc", "label": "LXC Container", "short_label": "LXC", "virt": "LXC"}

    if not isinstance(platform_dict, dict) or not platform_dict:
        return {"type": "pending", "label": "Auto Detect", "short_label": "AUTO", "virt": "Auto"}

    virt = str(platform_dict.get("virt") or "").strip().upper()
    vendor = str(platform_dict.get("vendor") or "").strip()
    product = str(platform_dict.get("product") or "").strip()
    p_type = str(platform_dict.get("platform_type") or "").strip().lower()

    if p_type == "lxc" or virt in ("LXC", "LXC-LIBVIRT", "DOCKER", "PODMAN", "CONTAINER", "WSL", "SYSTEMD-NSPAWN"):
        return {
            "type": "lxc",
            "virt": platform_dict.get("virt") or "LXC",
            "label": platform_dict.get("platform_label") or "LXC Container",
            "short_label": "LXC",
            "vendor": vendor,
            "product": product,
        }

    vm_types = ("KVM", "QEMU", "VMWARE", "XEN", "VIRTUALBOX", "ORACLE", "HYPERV", "BOCHS", "BHYVE")
    is_vm = p_type == "vm" or virt in vm_types or any(x in (vendor + product).upper() for x in ("QEMU", "KVM", "VMWARE", "VIRTUALBOX"))
    if is_vm:
        v_name = platform_dict.get("virt") or "KVM"
        return {
            "type": "vm",
            "virt": v_name,
            "label": platform_dict.get("platform_label") or (f"VM ({v_name})" if v_name != "VM" else "Virtual Machine"),
            "short_label": f"VM ({v_name})" if v_name != "VM" else "VM",
            "vendor": vendor,
            "product": product,
        }

    return {
        "type": "baremetal",
        "virt": "Baremetal",
        "label": platform_dict.get("platform_label") or "Baremetal",
        "short_label": "Baremetal",
        "vendor": vendor,
        "product": product,
    }


def _parse_json_safe(val):
    if not val:
        return None
    if isinstance(val, (dict, list)):
        return val
    try:
        return json.loads(val)
    except Exception:
        return val


def list_servers_payload(db: Session, user: User) -> dict:
    """Return authorized active assets with batch-loaded telemetry, incident counts, and probes."""
    servers = db.query(Server).filter(Server.is_active == 1).order_by(Server.id.asc()).all()
    servers = [s for s in servers if user.can_access_server(s.id)]
    now = utcnow()
    result = []

    active_problems = (
        db.query(ServerProblem)
        .filter(ServerProblem.resolved_at.is_(None), ServerProblem.probe_id.is_(None))
        .all()
    )
    active_problems = [p for p in active_problems if user.can_access_server(p.server_id)]
    problems_by_server: dict[int, list] = {}
    down_services_by_server: dict[int, int] = {}
    for p in active_problems:
        problems_by_server.setdefault(p.server_id, []).append(p)
        if p.key and p.key.startswith("service_down:"):
            down_services_by_server[p.server_id] = down_services_by_server.get(p.server_id, 0) + 1

    server_ids = [s.id for s in servers]
    latest_snaps_map: dict[int, SystemSnapshot] = {}
    extras_map: dict[int, ServerExtras] = {}
    services_by_server: dict[int, list[Service]] = {}
    latest_metric_by_svc: dict[int, Metric] = {}
    probes_by_server: dict[int, list] = {}

    if server_ids:
        all_linked_probes = (
            db.query(ProbeTarget)
            .filter(ProbeTarget.server_id.in_(server_ids))
            .order_by(ProbeTarget.name.asc())
            .all()
        )
        for pr in all_linked_probes:
            probes_by_server.setdefault(pr.server_id, []).append({
                "id": pr.id,
                "name": pr.name,
                "probe_type": pr.probe_type,
                "target": pr.target,
                "port": pr.port,
                "status": pr.status if pr.is_active else "paused",
                "last_latency_ms": round(pr.last_latency_ms, 1) if pr.last_latency_ms is not None else None,
            })

        for sid in server_ids:
            snap = (
                db.query(SystemSnapshot)
                .filter(SystemSnapshot.server_id == sid)
                .order_by(desc(SystemSnapshot.timestamp), desc(SystemSnapshot.id))
                .first()
            )
            if snap:
                latest_snaps_map[sid] = snap

        extras_list = db.query(ServerExtras).filter(ServerExtras.server_id.in_(server_ids)).all()
        extras_map = {e.server_id: e for e in extras_list}

        all_svcs = (
            db.query(Service)
            .filter(Service.server_id.in_(server_ids))
            .all()
        )
        svc_ids = []
        for sv in all_svcs:
            sv_name = sv.service_name or ""
            if sv_name.startswith("(") or sv_name.startswith("port-") or sv_name == "systemd":
                continue
            services_by_server.setdefault(sv.server_id, []).append(sv)
            svc_ids.append(sv.id)
        if svc_ids:
            # Use covering index idx_metrics_service_ts (service_id, timestamp) instead of slow MAX(id) GROUP BY
            for sv_id in svc_ids:
                m_row = (
                    db.query(Metric)
                    .filter(Metric.service_id == sv_id)
                    .order_by(desc(Metric.timestamp), desc(Metric.id))
                    .first()
                )
                if m_row:
                    latest_metric_by_svc[sv_id] = m_row

    for s in servers:
        is_online = is_agent_online(s.last_seen, now)
        latest_snap = latest_snaps_map.get(s.id)

        cpu = latest_snap.cpu if latest_snap else 0.0
        mem_pct = 0.0
        if latest_snap and latest_snap.mem_total and latest_snap.mem_total > 0:
            mem_pct = round((latest_snap.mem_used / latest_snap.mem_total) * 100, 1)

        disk_pct = 0.0
        if latest_snap and latest_snap.disks:
            disks_data = _parse_json_safe(latest_snap.disks)
            if isinstance(disks_data, list) and disks_data:
                root_d = next((d for d in disks_data if isinstance(d, dict) and d.get("mount") == "/"), disks_data[0])
                if isinstance(root_d, dict):
                    try:
                        disk_pct = float(root_d.get("pct") or root_d.get("used_percent") or root_d.get("percent") or 0.0)
                    except (ValueError, TypeError):
                        disk_pct = 0.0

        from services.problem_helpers import normalize_environment
        s_env = normalize_environment(getattr(s, "environment", None))
        s_probs = problems_by_server.get(s.id, [])
        high_p, average_p, warning_p, info_p, ignored_p = [], [], [], [], []

        for p in s_probs:
            raw_sev = (p.severity or "warning").lower()
            if raw_sev == "danger":
                raw_sev = "high"
            elif raw_sev == "critical":
                raw_sev = "average"
            if raw_sev == "info":
                info_p.append(p)
                continue
            if getattr(p, "is_ignored", 0) and (not p.ignored_until or p.ignored_until > now):
                ignored_p.append(p)
                continue

            eff_sev = "warning" if (s_env == "non_production" and raw_sev in ("high", "average")) else raw_sev

            if eff_sev == "high":
                high_p.append(p)
            elif eff_sev == "average":
                average_p.append(p)
            else:
                warning_p.append(p)

        active_problems_count = len(high_p) + len(average_p) + len(warning_p)
        acknowledged_count = sum(
            1 for p in s_probs
            if (p.severity or "").lower() != "info" and p.acknowledged_by and not getattr(p, "is_ignored", 0)
        )
        all_acknowledged = bool(active_problems_count > 0 and acknowledged_count == active_problems_count)

        if s.is_maintenance and s.maintenance_until and s.maintenance_until < now:
            s.is_maintenance = 0
            s.maintenance_until = None
            s.maintenance_reason = None
            db.commit()

        extra = extras_map.get(s.id)
        hw_specs = _parse_json_safe(extra.hardware_specs) if (extra and extra.hardware_specs) else {}
        if not isinstance(hw_specs, dict):
            hw_specs = {}

        plat_dict = hw_specs.get("platform", {})
        plat_info = classify_platform(plat_dict, override=s.platform_override)

        plat_vendor = str(plat_dict.get("vendor") or "").strip() if isinstance(plat_dict, dict) else ""
        plat_product = str(plat_dict.get("product") or "").strip() if isinstance(plat_dict, dict) else ""
        hardware_model = f"{plat_vendor} {plat_product}".strip()
        if not hardware_model or hardware_model.upper() in ("UNKNOWN", "NONE"):
            hardware_model = plat_info.get("virt", "")

        net_specs = hw_specs.get("network", {})
        net_ifaces = net_specs.get("interfaces", []) if isinstance(net_specs, dict) else []
        primary_iface = None
        if isinstance(net_ifaces, list):
            for ifc in net_ifaces:
                if isinstance(ifc, dict) and ifc.get("name") and not ifc.get("name", "").startswith(("veth", "br-", "docker", "tailscale", "fake", "lo")):
                    primary_iface = ifc.get("name")
                    break
            if not primary_iface and net_ifaces and isinstance(net_ifaces[0], dict):
                primary_iface = net_ifaces[0].get("name")

        srv_svcs = services_by_server.get(s.id, [])
        active_ports: set[int] = set()
        for sv in srv_svcs:
            m = latest_metric_by_svc.get(sv.id)
            if not m:
                continue
            is_fresh = not (s.last_seen and m.timestamp and m.timestamp < s.last_seen - timedelta(seconds=60))
            if is_fresh and m.status == "up" and sv.port is not None:
                active_ports.add(sv.port)
        tot_svcs = 0
        up_svcs = 0
        for sv in srv_svcs:
            if getattr(sv, "is_ignored", 0):
                continue
            m = latest_metric_by_svc.get(sv.id)
            is_stale_up = bool(
                m and m.status == "up" and s.last_seen and m.timestamp
                and m.timestamp < s.last_seen - timedelta(seconds=60)
            )
            is_up_fresh = bool(m and m.status == "up" and not is_stale_up)
            if sv.port is not None and sv.port in active_ports and not is_up_fresh:
                continue
            tot_svcs += 1
            if is_online and is_up_fresh:
                up_svcs += 1

        result.append({
            "id": s.id,
            "hostname": s.hostname,
            "ip_address": s.ip_address,
            "group_name": s.group_name or "",
            "tags": s.tags or "",
            "environment": getattr(s, "environment", None) or "production_core",
            "auto_fix_enabled": bool(getattr(s, "auto_fix_enabled", 0)),
            "linked_endpoints": probes_by_server.get(s.id, []),
            "is_online": is_online,
            "last_seen": s.last_seen.isoformat() if s.last_seen else None,
            "cpu": cpu,
            "mem_pct": mem_pct,
            "disk_pct": disk_pct,
            "uptime_secs": latest_snap.uptime_secs if latest_snap else 0,
            "platform_type": plat_info["type"],
            "platform_label": plat_info["label"],
            "platform_short": plat_info["short_label"],
            "platform_vendor": plat_vendor,
            "platform_product": plat_product,
            "hardware_model": hardware_model,
            "net_iface": primary_iface or "",
            "kernel": extra.kernel if extra and extra.kernel else "",
            "os_label": extra.os_label if extra and extra.os_label else "",
            "arch": extra.arch if extra and extra.arch else "",
            "agent_version": extra.agent_version if extra and extra.agent_version else "",
            "apt_upgradable": extra.apt_upgradable if extra and extra.apt_upgradable else 0,
            "load1": latest_snap.load1 if latest_snap else 0.0,
            "mem_used": latest_snap.mem_used if latest_snap else 0,
            "mem_total": latest_snap.mem_total if latest_snap else 0,
            "swap_used": latest_snap.swap_used if latest_snap and latest_snap.swap_used is not None else 0,
            "swap_total": latest_snap.swap_total if latest_snap and latest_snap.swap_total is not None else 0,
            "services_total": tot_svcs,
            "services_up": up_svcs,
            "active_problems_count": active_problems_count,
            "acknowledged_count": acknowledged_count,
            "all_acknowledged": all_acknowledged,
            "high_count": len(high_p),
            "average_count": len(average_p),
            "warning_count": len(warning_p),
            "info_count": len(info_p),
            "ignored_count": len(ignored_p),
            "high_msgs": " • ".join(p.message for p in high_p if p.message),
            "average_msgs": " • ".join(p.message for p in average_p if p.message),
            "warning_msgs": " • ".join(p.message for p in warning_p if p.message),
            "info_msgs": " • ".join(p.message for p in info_p if p.message),
            "ignored_msgs": " • ".join(p.message for p in ignored_p if p.message),
            "is_maintenance": bool(s.is_maintenance),
            "maintenance_until": s.maintenance_until.isoformat() if s.maintenance_until else None,
            "maintenance_reason": s.maintenance_reason,
            "public_label": s.public_label or "",
            "notes": s.notes or "",
            "platform_override": s.platform_override or "auto",
        })

    return {"ok": True, "servers": result}


def get_server_detail_payload(db: Session, sid: int) -> dict | None:
    """Return full server profile, hardware specs, and normalized latest snapshot metrics."""
    server = db.query(Server).filter(Server.id == sid, Server.is_active == 1).first()
    if not server:
        return None

    now = utcnow()
    is_online = is_agent_online(server.last_seen, now)
    was_maint = bool(server.is_maintenance)
    if not sync_maintenance_state(server, now) and was_maint:
        db.commit()

    extras = db.query(ServerExtras).filter(ServerExtras.server_id == sid).first()
    latest_snap = (
        db.query(SystemSnapshot)
        .filter(SystemSnapshot.server_id == sid)
        .order_by(SystemSnapshot.timestamp.desc(), SystemSnapshot.id.desc())
        .first()
    )

    raw_disks = _parse_json_safe(latest_snap.disks) if latest_snap else []
    normalized_disks = []
    if isinstance(raw_disks, list):
        for d in raw_disks:
            if isinstance(d, dict):
                d_copy = dict(d)
                pct = d_copy.get("percent") if d_copy.get("percent") is not None else (d_copy.get("pct") if d_copy.get("pct") is not None else d_copy.get("used_percent"))
                if pct is None and d_copy.get("total") and d_copy.get("used"):
                    try:
                        pct = round((d_copy["used"] / d_copy["total"]) * 100, 1)
                    except ZeroDivisionError:
                        pct = 0.0
                d_copy["percent"] = pct
                d_copy["used_percent"] = pct
                d_copy["pct"] = pct
                normalized_disks.append(d_copy)

    return {
        "ok": True,
        "server": {
            "id": server.id,
            "hostname": server.hostname,
            "ip_address": server.ip_address,
            "group_name": server.group_name or "",
            "environment": getattr(server, "environment", None) or "production_core",
            "is_online": is_online,
            "last_seen": server.last_seen.isoformat() if server.last_seen else None,
            "is_maintenance": bool(server.is_maintenance),
            "maintenance_until": server.maintenance_until.isoformat() if server.maintenance_until else None,
            "maintenance_reason": server.maintenance_reason,
            "is_proxmox_ha": bool(server.is_proxmox_ha),
            "is_isolated_net": bool(server.is_isolated_net),
            "auto_fix_enabled": bool(getattr(server, "auto_fix_enabled", 0)),
            "platform_override": server.platform_override or "auto",
            "custom_thresholds": _parse_json_safe(server.custom_thresholds) or {},
            "tags": server.tags,
            "public_label": server.public_label or "",
            "notes": server.notes,
            "kernel": extras.kernel if extras else None,
            "os_label": extras.os_label if extras else None,
            "arch": extras.arch if extras else None,
            "agent_version": extras.agent_version if extras else None,
            "apt_upgradable": extras.apt_upgradable if extras else 0,
            "hardware": _parse_json_safe(extras.hardware_specs) if extras else None,
            "metrics": {
                "cpu": latest_snap.cpu if latest_snap else 0.0,
                "load": [latest_snap.load1, latest_snap.load5, latest_snap.load15] if latest_snap else [0, 0, 0],
                "mem_total": latest_snap.mem_total if latest_snap else 0,
                "mem_used": latest_snap.mem_used if latest_snap else 0,
                "mem_avail": latest_snap.mem_avail if latest_snap else 0,
                "swap_total": latest_snap.swap_total if latest_snap else 0,
                "swap_used": latest_snap.swap_used if latest_snap else 0,
                "procs": latest_snap.procs if latest_snap else 0,
                "uptime_secs": latest_snap.uptime_secs if latest_snap else 0,
                "disks": normalized_disks,
                "net": _parse_json_safe(latest_snap.net) if latest_snap else {},
            },
        },
    }


def toggle_server_maintenance_entry(db: Session, sid: int, body: dict, username: str) -> dict | None:
    """Enable or disable maintenance mode on an active host with audit trail."""
    server = db.query(Server).filter(Server.id == sid, Server.is_active == 1).first()
    if not server:
        return None

    now = utcnow()
    sync_maintenance_state(server, now)

    action = body.get("action", "toggle")
    try:
        duration = int(body.get("duration_minutes", 60) or 0)
    except (ValueError, TypeError):
        duration = 60
    reason = str(body.get("reason", "") or "").strip()[:255]

    if action == "toggle":
        action = "disable" if server.is_maintenance else "enable"

    if action == "enable":
        server.is_maintenance = 1
        server.maintenance_reason = reason or "Scheduled maintenance"
        server.maintenance_until = (now + timedelta(minutes=duration)) if duration > 0 else None
        detail_msg = f"Maintenance mode enabled ({duration}m, reason: {server.maintenance_reason})"
    else:
        server.is_maintenance = 0
        server.maintenance_until = None
        server.maintenance_reason = None
        detail_msg = "Maintenance mode disabled"

    db.add(AuditLog(
        server_id=sid,
        username=username,
        action="maintenance_mode",
        target=f"{server.hostname}: is_maintenance={server.is_maintenance}",
        result="success",
        meta=detail_msg,
        created_at=now,
    ))
    db.commit()

    return {
        "ok": True,
        "is_maintenance": bool(server.is_maintenance),
        "maintenance_until": server.maintenance_until.isoformat() if server.maintenance_until else None,
        "maintenance_reason": server.maintenance_reason,
        "message": detail_msg,
    }


def create_server_entry(db: Session, body: dict, username: str) -> dict:
    """Register a new monitored host and return its one-time agent API key."""
    hostname = str(body.get("hostname") or "").strip()[:255]
    if not hostname:
        raise ValueError("Hostname is required")

    ip_address = str(body.get("ip_address") or "").strip()[:45] or None
    group_name = str(body.get("group_name") or "").strip()[:64] or None
    tags = str(body.get("tags") or "").strip()[:255] or None
    notes = str(body.get("notes") or "").strip() or None
    po_raw = str(body.get("platform_override") or "").strip().lower()
    platform_override = po_raw if po_raw in ("baremetal", "vm", "lxc") else None
    from services.problem_helpers import normalize_environment
    environment = normalize_environment(body.get("environment"))
    is_proxmox_ha = 0 if platform_override == "baremetal" else (1 if body.get("is_proxmox_ha") else 0)
    is_isolated_net = 1 if body.get("is_isolated_net") else 0
    allow_web_terminal = 1 if body.get("allow_web_terminal", True) else 0
    auto_fix_enabled = 1 if (body.get("auto_fix_enabled") or body.get("auto_heal_enabled")) else 0

    raw_key = "pk_" + secrets.token_hex(24)
    srv = Server(
        hostname=hostname,
        ip_address=ip_address,
        api_key=hash_api_key(raw_key),
        is_active=1,
        group_name=group_name,
        tags=tags,
        notes=notes,
        platform_override=platform_override,
        environment=environment,
        is_proxmox_ha=is_proxmox_ha,
        is_isolated_net=is_isolated_net,
        allow_web_terminal=allow_web_terminal,
        auto_fix_enabled=auto_fix_enabled,
    )
    db.add(srv)
    db.flush()
    db.add(AuditLog(
        server_id=srv.id,
        username=username,
        action="create_server",
        target=f"{hostname} ({ip_address or 'pending'})",
        result="success",
        created_at=utcnow(),
    ))
    db.commit()
    db.refresh(srv)
    return {
        "ok": True,
        "server_id": srv.id,
        "hostname": srv.hostname,
        "api_key": raw_key,
        "message": f"Added host '{srv.hostname}'",
    }


def update_server_entry(db: Session, sid: int, body: dict, username: str) -> dict | None:
    """Update host configuration fields and record an audit log entry."""
    server = db.query(Server).filter(Server.id == sid).first()
    if not server:
        return None

    if "hostname" in body and body["hostname"]:
        server.hostname = str(body["hostname"]).strip()
    if "ip_address" in body:
        server.ip_address = str(body["ip_address"]).strip() if body["ip_address"] else None
    if "group_name" in body:
        server.group_name = str(body["group_name"]).strip() if body["group_name"] else "Default"
    if "environment" in body:
        from services.problem_helpers import VALID_ENVIRONMENTS, normalize_environment
        if str(body["environment"] or "").strip().lower() in VALID_ENVIRONMENTS:
            server.environment = normalize_environment(body["environment"])
    if "platform_override" in body:
        po = str(body["platform_override"]).strip().lower()
        server.platform_override = po if po in ("baremetal", "vm", "lxc") else None
    if "public_label" in body:
        server.public_label = str(body["public_label"]).strip()[:120] if body["public_label"] else None
    if "notes" in body:
        server.notes = str(body["notes"]).strip() if body["notes"] else None
    if "auto_fix_enabled" in body or "auto_heal_enabled" in body:
        val = body.get("auto_fix_enabled") if "auto_fix_enabled" in body else body.get("auto_heal_enabled")
        server.auto_fix_enabled = 1 if val else 0
    if "custom_thresholds" in body:
        raw_th = body["custom_thresholds"]
        if not raw_th or not isinstance(raw_th, dict):
            server.custom_thresholds = None
        else:
            cleaned_th = {}
            for k in DEFAULT_THRESHOLDS:
                v = raw_th.get(k)
                if v is not None and str(v).strip() != "":
                    try:
                        cleaned_th[k] = int(v) if "fail" in k else float(v)
                    except (ValueError, TypeError):
                        pass
            server.custom_thresholds = json.dumps(cleaned_th) if cleaned_th else None

    db.add(AuditLog(
        server_id=sid,
        username=username,
        action="update_server",
        target=f"{server.hostname} ({server.ip_address})",
        result="success",
        created_at=utcnow(),
    ))
    db.commit()
    db.refresh(server)
    return {"ok": True, "message": f"Updated settings for {server.hostname}", "server_id": sid}


def get_server_note_entry(db: Session, sid: int) -> dict | None:
    """Return persisted operator notes for a host."""
    server = db.query(Server).filter(Server.id == sid).first()
    if not server:
        return None
    return {"ok": True, "notes": server.notes or ""}


def update_server_note_entry(db: Session, sid: int, notes: str | None, username: str) -> dict | None:
    """Persist operator notes for a host and log the update."""
    server = db.query(Server).filter(Server.id == sid).first()
    if not server:
        return None

    server.notes = str(notes or "").strip() or None
    db.add(AuditLog(
        server_id=sid,
        username=username,
        action="update_server_note",
        target=server.hostname,
        result="success",
        created_at=utcnow(),
    ))
    db.commit()
    return {"ok": True, "notes": server.notes or "", "message": "Notes saved"}


def delete_server_entry(db: Session, sid: int, username: str) -> dict | None:
    """Soft-delete a host from active monitoring."""
    server = db.query(Server).filter(Server.id == sid).first()
    if not server:
        return None

    server.is_active = 0
    db.add(AuditLog(
        server_id=sid,
        username=username,
        action="delete_server",
        target=f"{server.hostname} ({server.ip_address})",
        result="success",
        created_at=utcnow(),
    ))
    db.commit()
    from core.security import invalidate_agent_key_cache
    invalidate_agent_key_cache(sid)
    return {"ok": True, "message": f"Host {server.hostname} removed from inventory"}


def regenerate_server_key_entry(db: Session, sid: int, username: str) -> dict | None:
    """Rotate the agent API key for an active host."""
    server = db.query(Server).filter(Server.id == sid, Server.is_active == 1).first()
    if not server:
        return None

    raw_key = secrets.token_hex(32)
    server.api_key = hash_api_key(raw_key)
    db.add(AuditLog(
        server_id=sid,
        username=username,
        action="regenerate_key",
        target=server.hostname,
        result="success",
        meta="Agent API key rotated",
        created_at=utcnow(),
    ))
    db.commit()
    from core.security import invalidate_agent_key_cache
    invalidate_agent_key_cache(sid)
    return {"ok": True, "api_key": raw_key, "hostname": server.hostname}
