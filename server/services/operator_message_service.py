"""Service layer for the shared operator Message Box (early warnings & critical incidents)."""

from datetime import timedelta
import logging
from fastapi import HTTPException
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from core.time_utils import utcnow
from core.utils import get_masked_master_names, mask_master_actor
from models.network_device import NetworkDevice
from models.probe import ProbeTarget
from models.problem import EarlyWarningDismissal, OperatorMessage, ServerProblem
from models.server import Server
from models.user import User
from services.problem_query_service import get_potential_risks_payload

logger = logging.getLogger("pantau")

MAX_ACTIVE_MESSAGES = 150
MESSAGE_RETENTION_DAYS = 30


def _infer_workspace_tab(problem_key: str | None) -> str:
    k = problem_key or ""
    if k.startswith(("service_down", "service_flapping:")):
        return "services"
    if k.startswith("ssh_") or k == "failed_logins":
        return "ssh"
    if k.startswith(("high_cpu", "high_ram", "cpu_usage", "ram_usage", "swap_usage")):
        return "processes"
    if k.startswith(("disk_", "mount_")):
        return "storage"
    if k.startswith("ssl_"):
        return "ssl"
    return "overview"


def record_web_login_notice(db: Session, username: str, ip: str) -> None:
    """Record a non-master-admin Dashboard Web login as an Info notification."""
    now = utcnow()
    db.add(OperatorMessage(
        source_type="auth",
        priority="normal",
        asset_type="server",
        asset_id=None,
        asset_name="Pantau Server",
        dedup_key=f"web_login:{username}:{ip}:{int(now.timestamp())}"[:200],
        title=f"Dashboard Web Login: {username} from {ip}"[:255],
        summary=f"Operator '{username}' signed in to the Pantau Server web console from {ip}."[:500],
        recommendation=None,
        workspace_tab=None,
        status="active",
        is_read=0,
        is_deleted=0,
    ))


def _sync_early_warning_messages(db: Session, now) -> None:
    payload = get_potential_risks_payload(db, user=None)
    risks = payload.get("risks") or []

    dismissed_pairs: set[tuple[int, str]] = {
        (d.server_id, d.risk_key)
        for d in db.query(EarlyWarningDismissal)
        .filter(EarlyWarningDismissal.expires_at > now)
        .all()
    }

    existing_open = {
        m.dedup_key: m
        for m in db.query(OperatorMessage)
        .filter(
            OperatorMessage.source_type == "early_warning",
            OperatorMessage.status != "resolved",
        )
        .all()
    }

    active_keys: set[str] = set()
    for r in risks:
        sid = r.get("server_id")
        rkey = r.get("risk_key") or r.get("risk_type") or ""
        if not sid or not rkey:
            continue
        dedup_key = f"ew:{sid}:{rkey}"[:200]
        active_keys.add(dedup_key)

        msg = existing_open.get(dedup_key)
        if msg is None:
            db.add(OperatorMessage(
                source_type="early_warning",
                priority="normal",
                asset_type="server",
                asset_id=sid,
                asset_name=str(r.get("hostname") or "Host")[:160],
                dedup_key=dedup_key,
                title=str(r.get("title") or "Early warning")[:255],
                summary=str(r.get("detail") or r.get("title") or "")[:500],
                recommendation=str(r.get("recommendation") or "")[:500] or None,
                workspace_tab=r.get("workspace_tab") or "overview",
                status="active",
                is_read=0,
                is_deleted=0,
            ))
        elif msg.is_deleted == 0:
            if msg.status != "active":
                msg.status = "active"
            new_title = str(r.get("title") or msg.title)[:255]
            new_summary = str(r.get("detail") or msg.summary)[:500]
            if msg.title != new_title:
                msg.title = new_title
            if msg.summary != new_summary:
                msg.summary = new_summary

    for dedup_key, msg in existing_open.items():
        if dedup_key in active_keys:
            continue
        parts = dedup_key.split(":", 2)
        rkey = parts[2] if len(parts) == 3 else ""
        if msg.asset_id and (msg.asset_id, rkey) in dismissed_pairs:
            msg.status = "dismissed"
        else:
            msg.status = "resolved"


def _sync_incident_messages(db: Session) -> None:
    active_incidents = (
        db.query(ServerProblem)
        .filter(
            ServerProblem.resolved_at.is_(None),
            ServerProblem.is_ignored == 0,
            or_(
                ServerProblem.severity.in_(("high", "average")),
                and_(
                    ServerProblem.severity == "info",
                    ServerProblem.key.like("ssh_active_session:%"),
                ),
            ),
        )
        .all()
    )

    existing_open = {
        m.dedup_key: m
        for m in db.query(OperatorMessage)
        .filter(
            OperatorMessage.source_type == "incident",
            OperatorMessage.status != "resolved",
        )
        .all()
    }

    srv_ids = {p.server_id for p in active_incidents if p.server_id}
    probe_ids = {p.probe_id for p in active_incidents if p.probe_id}
    nd_ids = {p.network_device_id for p in active_incidents if p.network_device_id}

    srv_names = {
        s.id: s.hostname
        for s in db.query(Server.id, Server.hostname).filter(Server.id.in_(srv_ids)).all()
    } if srv_ids else {}
    probe_names = {
        t.id: t.name
        for t in db.query(ProbeTarget.id, ProbeTarget.name).filter(ProbeTarget.id.in_(probe_ids)).all()
    } if probe_ids else {}
    nd_names = {
        d.id: d.name
        for d in db.query(NetworkDevice.id, NetworkDevice.name).filter(NetworkDevice.id.in_(nd_ids)).all()
    } if nd_ids else {}

    for p in active_incidents:
        dedup_key = f"inc:{p.id}"
        sev_label = (p.severity or "average").upper()
        new_title = f"{sev_label}: {p.message}"[:255]
        new_summary = str(p.tip or p.message or "")[:500]
        new_rec = str(p.tip or "")[:500] or None
        existing = existing_open.get(dedup_key)
        if existing is not None:
            if existing.is_deleted == 0:
                if existing.title != new_title:
                    existing.title = new_title
                if existing.summary != new_summary:
                    existing.summary = new_summary
                if existing.recommendation != new_rec:
                    existing.recommendation = new_rec
            continue
        if p.probe_id:
            asset_type = "endpoint"
            asset_id = p.probe_id
            asset_name = probe_names.get(p.probe_id, f"Endpoint #{p.probe_id}")
            ws_tab = None
        elif p.network_device_id:
            asset_type = "network_device"
            asset_id = p.network_device_id
            asset_name = nd_names.get(p.network_device_id, f"Network Device #{p.network_device_id}")
            ws_tab = None
        else:
            asset_type = "server"
            asset_id = p.server_id
            asset_name = srv_names.get(p.server_id, f"Host #{p.server_id}") if p.server_id else "Host"
            ws_tab = _infer_workspace_tab(p.key)

        db.add(OperatorMessage(
            source_type="incident",
            priority="normal" if (p.severity or "").lower() == "info" else "important",
            asset_type=asset_type,
            asset_id=asset_id,
            asset_name=str(asset_name)[:160],
            dedup_key=dedup_key,
            title=new_title,
            summary=new_summary,
            recommendation=new_rec,
            workspace_tab=ws_tab,
            status="active",
            is_read=0,
            is_deleted=0,
        ))

    open_prob_ids = []
    for dedup_key in existing_open:
        try:
            open_prob_ids.append(int(dedup_key.split(":", 1)[1]))
        except (IndexError, ValueError):
            continue

    if not open_prob_ids:
        return

    prob_map = {
        p.id: p
        for p in db.query(ServerProblem).filter(ServerProblem.id.in_(open_prob_ids)).all()
    }
    for dedup_key, msg in existing_open.items():
        try:
            pid = int(dedup_key.split(":", 1)[1])
        except (IndexError, ValueError):
            msg.status = "resolved"
            continue
        prob = prob_map.get(pid)
        if prob is None or prob.resolved_at is not None:
            msg.status = "resolved"
        elif prob.is_ignored == 1:
            msg.status = "dismissed"
        else:
            msg.status = "active"


def sync_operator_messages(db: Session) -> None:
    """Synchronize active early warnings and average/high incidents into operator_messages."""
    now = utcnow()
    try:
        _sync_early_warning_messages(db, now)
        _sync_incident_messages(db)
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Failed to synchronize operator messages")


def prune_operator_messages(db: Session) -> None:
    """Prune expired messages (>30d) and keep at most MAX_ACTIVE_MESSAGES visible rows."""
    cutoff = utcnow() - timedelta(days=MESSAGE_RETENTION_DAYS)
    try:
        db.query(OperatorMessage).filter(OperatorMessage.created_at < cutoff).delete(synchronize_session=False)
        visible_ids = [
            row[0]
            for row in db.query(OperatorMessage.id)
            .filter(OperatorMessage.is_deleted == 0)
            .order_by(OperatorMessage.id.desc())
            .offset(MAX_ACTIVE_MESSAGES)
            .all()
        ]
        if visible_ids:
            db.query(OperatorMessage).filter(OperatorMessage.id.in_(visible_ids)).delete(synchronize_session=False)
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Failed to prune operator messages")


def _serialize_message(m: OperatorMessage, masked_names: set[str] | None = None) -> dict:
    return {
        "id": m.id,
        "source_type": m.source_type,
        "priority": m.priority,
        "asset_type": m.asset_type,
        "asset_id": m.asset_id,
        "asset_name": m.asset_name,
        "title": m.title,
        "summary": m.summary,
        "recommendation": m.recommendation,
        "workspace_tab": m.workspace_tab,
        "status": m.status,
        "is_read": bool(m.is_read),
        "read_by": mask_master_actor(m.read_by, masked_names or set()),
        "created_at": m.created_at.isoformat() if m.created_at else None,
    }


def _can_access_message(user: User, msg: OperatorMessage) -> bool:
    if msg.asset_type == "server" and msg.asset_id:
        return user.can_access_server(msg.asset_id)
    return user.get_allowed_server_ids() is None


def list_messages_payload(db: Session, user: User, limit: int = 100) -> dict:
    masked_names = get_masked_master_names(db, user)
    allowed_sids = user.get_allowed_server_ids()
    q = db.query(OperatorMessage).filter(OperatorMessage.is_deleted == 0)
    if allowed_sids is not None:
        if not allowed_sids:
            return {"ok": True, "messages": [], "unread_count": 0, "total": 0}
        q = q.filter(OperatorMessage.asset_type == "server", OperatorMessage.asset_id.in_(allowed_sids))
    rows = (
        q.order_by(OperatorMessage.id.desc())
        .limit(min(max(limit, 1), 200))
        .all()
    )
    visible = [
        _serialize_message(m, masked_names)
        for m in rows
        if _can_access_message(user, m)
    ]
    unread_count = sum(1 for m in visible if not m["is_read"])
    return {
        "ok": True,
        "messages": visible,
        "unread_count": unread_count,
        "total": len(visible),
    }


def mark_message_read(db: Session, user: User, message_id: int) -> dict:
    msg = db.query(OperatorMessage).filter(OperatorMessage.id == message_id, OperatorMessage.is_deleted == 0).first()
    if not msg:
        raise HTTPException(status_code=404, detail="Message not found")
    if not _can_access_message(user, msg):
        raise HTTPException(status_code=403, detail="Access denied")
    if not msg.is_read:
        msg.is_read = 1
        msg.read_by = user.username
        msg.read_at = utcnow()
        db.commit()
    return {"ok": True, "id": msg.id, "is_read": True}


def mark_all_messages_read(db: Session, user: User) -> dict:
    rows = db.query(OperatorMessage).filter(OperatorMessage.is_deleted == 0, OperatorMessage.is_read == 0).all()
    now = utcnow()
    updated = 0
    for m in rows:
        if not _can_access_message(user, m):
            continue
        m.is_read = 1
        m.read_by = user.username
        m.read_at = now
        updated += 1
    db.commit()
    return {"ok": True, "updated": updated}


def delete_message_entry(db: Session, user: User, message_id: int) -> dict:
    msg = db.query(OperatorMessage).filter(OperatorMessage.id == message_id, OperatorMessage.is_deleted == 0).first()
    if not msg:
        raise HTTPException(status_code=404, detail="Message not found")
    if not _can_access_message(user, msg):
        raise HTTPException(status_code=403, detail="Access denied")
    msg.is_deleted = 1
    db.commit()
    return {"ok": True, "id": msg.id}


def clear_all_messages(db: Session, user: User) -> dict:
    rows = db.query(OperatorMessage).filter(OperatorMessage.is_deleted == 0).all()
    cleared = 0
    for m in rows:
        if not _can_access_message(user, m):
            continue
        m.is_deleted = 1
        cleared += 1
    db.commit()
    return {"ok": True, "cleared": cleared}
