"""Domain service for managing approved/trusted remote SSH sources."""

from datetime import datetime, timedelta
import ipaddress
import json
import re
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from core.time_utils import utcnow
from models.misc import AuditLog
from models.problem import ServerProblem, TrustedSshSource
from models.server import Server
from models.user import User


def _normalize_ip_or_cidr(raw_ip: str) -> str:
    """Validate and normalize an IP address or CIDR block (or non-empty hostname)."""
    clean = (raw_ip or "").strip()
    if not clean:
        raise HTTPException(status_code=400, detail="Source IP or CIDR is required")
    try:
        if "/" in clean:
            return str(ipaddress.ip_network(clean, strict=False))
        return str(ipaddress.ip_address(clean))
    except ValueError:
        if len(clean) > 64 or any(c.isspace() for c in clean):
            raise HTTPException(status_code=400, detail="Invalid IP address or CIDR format")
        return clean


def _ip_matches(rule_ip: str, target_ip: str) -> bool:
    """Return True if target_ip matches rule_ip (exact IP, CIDR, or exact string)."""
    r_clean = (rule_ip or "").strip()
    t_clean = (target_ip or "").strip()
    if not r_clean or not t_clean:
        return False
    if r_clean == t_clean:
        return True
    try:
        net = ipaddress.ip_network(r_clean, strict=False)
        addr = ipaddress.ip_address(t_clean)
        return addr in net
    except ValueError:
        return False


def get_active_trusted_ssh_rules(db: Session, server_id: int, now: Optional[datetime] = None) -> list[TrustedSshSource]:
    """Fetch active (non-expired) trusted SSH rules applicable to a server."""
    now_dt = now or utcnow()
    return (
        db.query(TrustedSshSource)
        .filter(
            or_(TrustedSshSource.server_id == server_id, TrustedSshSource.server_id.is_(None)),
            or_(TrustedSshSource.expires_at.is_(None), TrustedSshSource.expires_at > now_dt),
        )
        .all()
    )


def find_matching_trusted_rule(
    rules: list[TrustedSshSource],
    server_id: int,
    ssh_user: str,
    source_ip: str,
    session_key: Optional[str] = None,
) -> Optional[TrustedSshSource]:
    """Return the first matching trusted SSH rule for a remote session, if any."""
    u_clean = (ssh_user or "").strip()
    ip_clean = (source_ip or "").strip()
    for r in rules:
        if r.scope == "session":
            if session_key and r.session_key == session_key:
                return r
            continue
        if r.server_id is not None and r.server_id != server_id:
            continue
        if r.ssh_user != "*" and r.ssh_user != u_clean:
            continue
        if _ip_matches(r.source_ip, ip_clean):
            return r
    return None


def cleanup_closed_session_trusts(db: Session, server_id: int, active_session_keys: set[str]) -> None:
    """Delete one-time session trust rules once the corresponding SSH session closes."""
    rows = (
        db.query(TrustedSshSource)
        .filter(TrustedSshSource.server_id == server_id, TrustedSshSource.scope == "session")
        .all()
    )
    for row in rows:
        if not row.session_key or row.session_key not in active_session_keys:
            db.delete(row)


def _extract_ssh_details_from_problem(prob: ServerProblem) -> tuple[str, str]:
    """Extract (ssh_user, source_ip) from ServerProblem context or key."""
    ctx = {}
    if prob.context:
        try:
            ctx = json.loads(prob.context) if isinstance(prob.context, str) else prob.context
        except Exception:
            ctx = {}
    tech = ctx.get("data_teknis") if isinstance(ctx, dict) else {}
    if isinstance(tech, dict) and tech.get("user") and tech.get("source_ip"):
        return str(tech["user"]).strip(), str(tech["source_ip"]).strip()
    parts = (prob.key or "").split(":", 3)
    if len(parts) >= 4:
        return parts[1].strip(), parts[3].strip()
    raise HTTPException(status_code=400, detail="Unable to extract SSH user and source IP from incident")


def _resolve_matching_ssh_problems(
    db: Session,
    rule: TrustedSshSource,
    now: datetime,
) -> int:
    """Resolve active ssh_active_session incidents that match a newly created trust rule."""
    q = db.query(ServerProblem).filter(
        ServerProblem.resolved_at.is_(None),
        ServerProblem.key.like("ssh_active_session:%"),
    )
    if rule.server_id is not None:
        q = q.filter(ServerProblem.server_id == rule.server_id)
    resolved_count = 0
    for prob in q.all():
        try:
            u_name, src_ip = _extract_ssh_details_from_problem(prob)
        except HTTPException:
            continue
        if find_matching_trusted_rule([rule], prob.server_id or 0, u_name, src_ip, prob.key):
            prob.resolved_at = now
            prob.updated_at = now
            prob.resolved_note = "trusted_ssh"
            resolved_count += 1
    return resolved_count


def _can_manage_global(user: User) -> bool:
    return bool(user.is_master_admin or (user.get_allowed_server_ids() is None and user.has_perm("can_manage_servers")))


def _serialize_rule(r: TrustedSshSource, server_map: dict[int, str], master_names: set[str]) -> dict:
    creator = "System" if (r.created_by or "").lower() in master_names else r.created_by
    return {
        "id": r.id,
        "server_id": r.server_id,
        "hostname": server_map.get(r.server_id, f"Server #{r.server_id}") if r.server_id else "All Assets (Global)",
        "is_global": r.server_id is None,
        "ssh_user": r.ssh_user,
        "source_ip": r.source_ip,
        "scope": r.scope,
        "session_key": r.session_key,
        "expires_at": r.expires_at.isoformat() + "Z" if r.expires_at else None,
        "reason": r.reason or "",
        "created_by": creator,
        "created_at": r.created_at.isoformat() + "Z" if r.created_at else None,
    }


def _upsert_trusted_ssh_rule(
    db: Session,
    *,
    server_id: Optional[int],
    ssh_user: str,
    source_ip: str,
    scope: str,
    session_key: Optional[str],
    expires_at: Optional[datetime],
    reason: Optional[str],
    created_by: str,
    now: datetime,
) -> tuple[TrustedSshSource, bool]:
    """Update an existing active rule for the same (server_id, ssh_user, source_ip) or insert a new one."""
    q = db.query(TrustedSshSource).filter(
        TrustedSshSource.ssh_user == ssh_user,
        TrustedSshSource.source_ip == source_ip,
        or_(TrustedSshSource.expires_at.is_(None), TrustedSshSource.expires_at > now),
    )
    q = q.filter(TrustedSshSource.server_id.is_(None)) if server_id is None else q.filter(TrustedSshSource.server_id == server_id)
    existing = q.order_by(TrustedSshSource.id.desc()).first()
    if existing:
        if existing.scope == "permanent" and scope in ("session", "temporary"):
            return existing, True
        if existing.scope == "session" and scope == "session" and existing.session_key and session_key and existing.session_key != session_key:
            existing = None
    if existing:
        existing.scope = scope
        existing.session_key = session_key
        existing.expires_at = expires_at
        if reason is not None:
            existing.reason = reason
        existing.created_by = created_by
        existing.created_at = now
        return existing, True

    rule = TrustedSshSource(
        server_id=server_id,
        ssh_user=ssh_user,
        source_ip=source_ip,
        scope=scope,
        session_key=session_key,
        expires_at=expires_at,
        reason=reason,
        created_by=created_by,
        created_at=now,
    )
    db.add(rule)
    return rule, False


def approve_ssh_from_problem(db: Session, user: User, pid: int, body: dict) -> dict:
    """Approve an active remote SSH session incident and mark it as trusted."""
    if user.is_viewer:
        raise HTTPException(status_code=403, detail="Access denied: Viewer accounts cannot approve SSH access")
    if not (user.is_master_admin or user.has_perm("can_manage_servers") or user.has_perm("can_users_sys") or user.has_perm("can_firewall")):
        raise HTTPException(status_code=403, detail="Access denied: Server, user, or firewall management permission is required")
    prob = db.query(ServerProblem).filter(ServerProblem.id == pid).first()
    if not prob or not prob.is_active:
        raise HTTPException(status_code=404, detail="Active problem not found")
    if prob.server_id and not user.can_access_server(prob.server_id):
        raise HTTPException(status_code=403, detail="Access denied: You do not have permission for this server")
    if not prob.key.startswith("ssh_active_session:"):
        raise HTTPException(status_code=400, detail="Target incident is not an active SSH session")

    ssh_user, detected_ip = _extract_ssh_details_from_problem(prob)
    scope = str(body.get("scope") or "temporary").strip().lower()
    if scope not in {"session", "temporary", "permanent"}:
        raise HTTPException(status_code=400, detail="Invalid scope. Must be session, temporary, or permanent")

    global_scope = bool(body.get("global_scope")) and scope != "session"
    if global_scope and not _can_manage_global(user):
        raise HTTPException(status_code=403, detail="Access denied: Global server management permission is required")

    target_ip = _normalize_ip_or_cidr(str(body.get("source_ip") or detected_ip))
    reason = str(body.get("reason") or "").strip()[:255] or None
    now = utcnow()
    expires_at = None
    if scope == "temporary":
        try:
            hours = int(body.get("duration_hours") or 24)
        except (TypeError, ValueError):
            hours = 24
        hours = max(1, min(hours, 24 * 365))
        expires_at = now + timedelta(hours=hours)
    elif scope == "session":
        expires_at = now + timedelta(hours=24)

    rule, updated = _upsert_trusted_ssh_rule(
        db,
        server_id=None if global_scope else prob.server_id,
        ssh_user=ssh_user,
        source_ip=target_ip,
        scope=scope,
        session_key=prob.key if scope == "session" else None,
        expires_at=expires_at,
        reason=reason,
        created_by=user.username,
        now=now,
    )
    db.flush()

    resolved_count = _resolve_matching_ssh_problems(db, rule, now)
    scope_label = "Global" if global_scope else f"Server #{prob.server_id}"
    verb = "updated" if updated else "approved"
    db.add(AuditLog(
        server_id=prob.server_id,
        username=user.username,
        action="approve_ssh_source",
        target=f"{ssh_user}@{target_ip}",
        result="success",
        meta=f"{user.username} {verb} SSH source {ssh_user}@{target_ip} ({scope}, {scope_label}){f': {reason}' if reason else ''}",
        created_at=now,
    ))
    db.commit()
    return {
        "ok": True,
        "rule_id": rule.id,
        "resolved_count": resolved_count,
        "message": f"SSH access {verb} for {ssh_user} from {target_ip} ({scope})",
    }


def list_trusted_ssh_rules(db: Session, user: User, server_id: Optional[int] = None) -> list[dict]:
    """List active trusted SSH rules filtered by server_id and user RBAC."""
    if server_id is not None and not user.can_access_server(server_id):
        raise HTTPException(status_code=403, detail="Access denied: You do not have permission for this server")
    now = utcnow()
    q = db.query(TrustedSshSource).filter(
        or_(TrustedSshSource.expires_at.is_(None), TrustedSshSource.expires_at > now)
    )
    if server_id is not None:
        q = q.filter(or_(TrustedSshSource.server_id == server_id, TrustedSshSource.server_id.is_(None)))
    rules = q.order_by(TrustedSshSource.id.desc()).all()

    server_map = {s.id: s.hostname for s in db.query(Server.id, Server.hostname).all()}
    master_names: set[str] = set()
    if not user.is_master_admin:
        master_names = {
            u.username.lower()
            for u in db.query(User.username).filter(User.role.in_(["master_admin", "master-admin"])).all()
            if u.username
        }

    out = []
    for r in rules:
        if r.server_id is not None and not user.can_access_server(r.server_id):
            continue
        if r.server_id is None and server_id is None and not _can_manage_global(user):
            continue
        out.append(_serialize_rule(r, server_map, master_names))
    return out


def create_trusted_ssh_rule(db: Session, user: User, body: dict) -> dict:
    """Manually create a trusted SSH source rule from Host Workspace or Settings."""
    if user.is_viewer:
        raise HTTPException(status_code=403, detail="Access denied: Viewer accounts cannot add trusted SSH sources")
    if not (user.is_master_admin or user.has_perm("can_manage_servers") or user.has_perm("can_users_sys") or user.has_perm("can_firewall")):
        raise HTTPException(status_code=403, detail="Access denied: Server, user, or firewall management permission is required")

    raw_sid = body.get("server_id")
    server_id = int(raw_sid) if raw_sid not in (None, "", 0, "0") else None
    if server_id is None:
        if not _can_manage_global(user):
            raise HTTPException(status_code=403, detail="Access denied: Global server management permission is required")
    elif not user.can_access_server(server_id):
        raise HTTPException(status_code=403, detail="Access denied: You do not have permission for this server")

    ssh_user = str(body.get("ssh_user") or "").strip()
    if not ssh_user or len(ssh_user) > 100 or any(c.isspace() for c in ssh_user):
        raise HTTPException(status_code=400, detail="Valid SSH username (or *) is required")

    source_ip = _normalize_ip_or_cidr(str(body.get("source_ip") or ""))
    scope = str(body.get("scope") or "permanent").strip().lower()
    if scope not in {"session", "temporary", "permanent"}:
        raise HTTPException(status_code=400, detail="Invalid scope. Must be session, temporary, or permanent")
    if scope == "session" and server_id is None:
        raise HTTPException(status_code=400, detail="Session-only approval requires a specific host")

    now = utcnow()
    expires_at = None
    session_key = None
    if scope == "temporary":
        try:
            hours = int(body.get("duration_hours") or 24)
        except (TypeError, ValueError):
            hours = 24
        hours = max(1, min(hours, 24 * 365))
        expires_at = now + timedelta(hours=hours)
    elif scope == "session":
        raw_tty = str(body.get("tty") or "").strip()
        clean_tty = raw_tty.replace("/", "_") if raw_tty else "ssh"
        clean_from = re.sub(r"[^a-zA-Z0-9_.:-]", "_", source_ip)
        session_key = f"ssh_active_session:{ssh_user}:{clean_tty}:{clean_from}"[:150]
        expires_at = now + timedelta(hours=24)

    reason = str(body.get("reason") or "").strip()[:255] or None
    rule, updated = _upsert_trusted_ssh_rule(
        db,
        server_id=server_id,
        ssh_user=ssh_user,
        source_ip=source_ip,
        scope=scope,
        session_key=session_key,
        expires_at=expires_at,
        reason=reason,
        created_by=user.username,
        now=now,
    )
    db.flush()
    resolved_count = _resolve_matching_ssh_problems(db, rule, now)
    verb = "updated" if updated else "added"
    db.add(AuditLog(
        server_id=server_id,
        username=user.username,
        action="approve_ssh_source",
        target=f"{ssh_user}@{source_ip}",
        result="success",
        meta=f"{user.username} {verb} trusted SSH rule {ssh_user}@{source_ip} ({scope}){f': {reason}' if reason else ''}",
        created_at=now,
    ))
    db.commit()
    return {"ok": True, "id": rule.id, "resolved_count": resolved_count, "message": f"Trusted SSH rule {verb} for {ssh_user}@{source_ip}"}


def revoke_trusted_ssh_rule(db: Session, user: User, tid: int) -> dict:
    """Revoke (delete) a trusted SSH source rule."""
    if user.is_viewer:
        raise HTTPException(status_code=403, detail="Access denied: Viewer accounts cannot revoke trusted SSH rules")
    if not (user.is_master_admin or user.has_perm("can_manage_servers") or user.has_perm("can_users_sys") or user.has_perm("can_firewall")):
        raise HTTPException(status_code=403, detail="Access denied: Server, user, or firewall management permission is required")
    rule = db.query(TrustedSshSource).filter(TrustedSshSource.id == tid).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Trusted SSH rule not found")
    if rule.server_id is None:
        if not _can_manage_global(user):
            raise HTTPException(status_code=403, detail="Access denied: Global server management permission is required")
    elif not user.can_access_server(rule.server_id):
        raise HTTPException(status_code=403, detail="Access denied: You do not have permission for this server")

    target = f"{rule.ssh_user}@{rule.source_ip}"
    sid = rule.server_id
    db.delete(rule)
    db.add(AuditLog(
        server_id=sid,
        username=user.username,
        action="revoke_ssh_source",
        target=target,
        result="success",
        meta=f"{user.username} revoked trusted SSH rule {target}",
        created_at=utcnow(),
    ))
    db.commit()
    return {"ok": True, "message": f"Revoked trusted SSH rule for {target}"}
