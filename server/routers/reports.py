"""Transport router for executive SLA and asset health report endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from core.database import get_db
from routers.auth import get_current_user
from models.user import User
from services.report_service import build_sla_report_payload, build_server_full_report_payload

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/server/{sid}")
def get_server_full_report(
    sid: int,
    range: str = Query("30d"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return comprehensive per-server report (identity, hardware, performance, storage, network, services, security, incidents)."""
    if not user.can_access_server(sid):
        raise HTTPException(status_code=403, detail="Access denied")
    gen_by = "System" if user.is_master_admin else user.username
    try:
        payload = build_server_full_report_payload(db, sid=sid, range_key=range, generated_by=gen_by, user_actor=user)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not payload:
        raise HTTPException(status_code=404, detail="Server not found")
    return payload


@router.get("/sla")
def get_sla_report(
    range: str = Query("30d"),
    server_id: Optional[int] = Query(None),
    group_name: Optional[str] = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return aggregated SLA, asset health, incident, and endpoint summary report."""
    gen_by = "System" if user.is_master_admin else user.username
    try:
        return build_sla_report_payload(
            db,
            range_key=range,
            server_id=server_id,
            group_name=group_name,
            generated_by=gen_by,
            allowed_server_ids=user.get_allowed_server_ids(),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
