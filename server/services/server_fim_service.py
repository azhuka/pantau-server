"""Domain service for File Integrity Monitoring (FIM) queries and event acknowledgments."""

import json
from datetime import datetime
from core.time_utils import utcnow
from core.utils import get_masked_master_names, mask_master_actor
from fastapi import HTTPException
from sqlalchemy import desc
from sqlalchemy.orm import Session
from models.fim import FIMEvent, FIMPath
from models.misc import AuditLog


def get_server_fim_payload(db: Session, sid: int, user=None) -> dict:
    """Return active FIM monitored paths and recent change events for a host."""
    masked_names = get_masked_master_names(db, user)
    paths = (
        db.query(FIMPath)
        .filter(FIMPath.server_id == sid, FIMPath.is_active == 1)
        .order_by(FIMPath.category.asc(), FIMPath.path.asc())
        .all()
    )
    events = (
        db.query(FIMEvent)
        .filter(FIMEvent.server_id == sid)
        .order_by(desc(FIMEvent.detected_at))
        .limit(200)
        .all()
    )
    return {
        "ok": True,
        "paths": [
            {
                "id": fp.id,
                "path": fp.path,
                "category": fp.category,
                "status": fp.status,
                "size_bytes": fp.size_bytes,
                "size_human": fp.size_human,
                "size_detail": fp.size_detail,
                "sha256_hash": fp.sha256_hash,
                "permissions": fp.permissions,
                "owner_group": fp.owner_group,
                "excludes": json.loads(fp.excludes) if getattr(fp, "excludes", None) else [],
                "last_checked_at": fp.last_checked_at.isoformat() if fp.last_checked_at else None,
            }
            for fp in paths
        ],
        "events": [
            {
                "id": ev.id,
                "path": ev.path,
                "event_type": ev.event_type,
                "severity": ev.severity,
                "details": ev.details,
                "detected_at": ev.detected_at.isoformat() if ev.detected_at else None,
                "acknowledged": bool(ev.acknowledged),
                "acknowledged_by": mask_master_actor(ev.acknowledged_by, masked_names),
            }
            for ev in events
        ],
    }


def ack_fim_event_entry(db: Session, sid: int, event_id: int, username: str, with_audit: bool = False) -> dict:
    """Acknowledge a single FIM change event."""
    ev = db.query(FIMEvent).filter(FIMEvent.id == event_id, FIMEvent.server_id == sid).first()
    if not ev:
        raise HTTPException(status_code=404, detail="FIM event not found")
    now = utcnow()
    ev.acknowledged = 1
    ev.acknowledged_at = now
    ev.acknowledged_by = username
    if with_audit:
        db.add(AuditLog(
            server_id=sid,
            username=username,
            action="fim_ack",
            target=ev.path[:255],
            result="success",
            created_at=now,
        ))
    db.commit()
    return {"ok": True, "message": "FIM event acknowledged."}


def unack_fim_event_entry(db: Session, sid: int, event_id: int) -> dict:
    """Revert acknowledgment on a single FIM change event."""
    ev = db.query(FIMEvent).filter(FIMEvent.id == event_id, FIMEvent.server_id == sid).first()
    if not ev:
        raise HTTPException(status_code=404, detail="FIM event not found")
    ev.acknowledged = 0
    ev.acknowledged_at = None
    ev.acknowledged_by = None
    db.commit()
    return {"ok": True, "message": "FIM event acknowledgment reverted."}


def ack_all_fim_events_entry(db: Session, sid: int, username: str, with_audit: bool = False) -> dict:
    """Acknowledge all pending FIM events for a host."""
    now = utcnow()
    updated = (
        db.query(FIMEvent)
        .filter(FIMEvent.server_id == sid, FIMEvent.acknowledged == 0)
        .update(
            {FIMEvent.acknowledged: 1, FIMEvent.acknowledged_at: now, FIMEvent.acknowledged_by: username},
            synchronize_session=False,
        )
    )
    if with_audit:
        db.add(AuditLog(
            server_id=sid,
            username=username,
            action="fim_ack_all",
            target=f"Server #{sid} ({updated} events)",
            result="success",
            created_at=now,
        ))
    db.commit()
    return {"ok": True, "acknowledged_count": updated, "message": f"Acknowledged {updated} FIM events."}
