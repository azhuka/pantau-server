"""Router Audit Log & Jejak Aktivitas Operasional Pantau Server."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from core.database import SessionLocal, get_db
from models.user import User
from routers.auth import get_current_user, get_request_token
from services.activity_stream import get_recent_activities, subscribe_activities
from services.audit_service import get_audit_metadata, query_audit_entries_with_meta

router = APIRouter(tags=["Audit & Logs"])


@router.get("/api/audit/meta")
def api_get_audit_meta(
    user_actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Metadata dropdown filter Audit Trail (Users, Assets, Action Categories)."""
    if not (user_actor.is_master_admin or user_actor.has_perm("can_audit")):
        raise HTTPException(status_code=403, detail="Access denied: can_audit permission required.")
    return get_audit_metadata(db, user_actor)


@router.get("/api/audit")
def api_get_audit_logs(
    response: Response,
    q: str = Query("", description="Search keyword"),
    action: str = Query("", description="Action key or cat:* category filter"),
    user: str = Query("", description="Operator username filter"),
    period: str = Query("24h", description="Timeframe preset: 24h, today, 7d, 30d, all, custom"),
    start_date: str = Query("", description="Custom start date YYYY-MM-DD"),
    end_date: str = Query("", description="Custom end date YYYY-MM-DD"),
    server_id: Optional[int] = Query(None, description="Target Server ID"),
    status: str = Query("", description="Execution status: SUCCESS, FAILED, EXECUTING, PENDING"),
    limit: int = Query(200, ge=1, le=500, description="Max rows returned"),
    user_actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Fetch chronological audit trail with multi-criteria filtering."""
    if not (user_actor.is_master_admin or user_actor.has_perm("can_audit")):
        raise HTTPException(status_code=403, detail="Access denied: can_audit permission required.")

    rows, total_count, truncated = query_audit_entries_with_meta(
        db=db,
        user_actor=user_actor,
        q=q,
        action=action,
        user_filter=user,
        period=period,
        start_date=start_date,
        end_date=end_date,
        server_id=server_id,
        status_filter=status,
        limit=limit,
    )
    response.headers["X-Total-Count"] = str(total_count)
    response.headers["X-Truncated"] = "true" if truncated else "false"
    return rows


def _master_usernames_for_actor(db: Session, user_actor: User) -> set[str] | None:
    if user_actor.is_master_admin:
        return None
    from models.user import User as UserModel
    rows = db.query(UserModel.username).filter(UserModel.role.in_(["master_admin", "master-admin"])).all()
    return {r[0].strip() for r in rows if r[0]}


@router.get("/api/activity/recent")
def api_activity_recent(
    limit: int = Query(50, ge=5, le=100),
    user_actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return recent in-memory runtime activity stream entries."""
    if not (user_actor.is_master_admin or user_actor.has_perm("can_audit")):
        raise HTTPException(status_code=403, detail="Access denied: can_audit permission required.")
    mask_names = _master_usernames_for_actor(db, user_actor)
    return {"items": get_recent_activities(limit=limit, mask_usernames=mask_names)}


@router.get("/api/activity/stream")
async def api_activity_stream(
    token: Optional[str] = Depends(get_request_token),
):
    """Stream live runtime activity events via Server-Sent Events (SSE)."""
    # Release DB session before StreamingResponse starts so long-lived SSE clients never exhaust QueuePool.
    with SessionLocal() as db:
        user_actor = get_current_user(token=token, db=db)
        if not (user_actor.is_master_admin or user_actor.has_perm("can_audit")):
            raise HTTPException(status_code=403, detail="Access denied: can_audit permission required.")
        mask_names = _master_usernames_for_actor(db, user_actor)
    return StreamingResponse(
        subscribe_activities(mask_usernames=mask_names),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
