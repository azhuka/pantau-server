"""Transport-only Synthetic Probing HTTP API router (HTTP/HTTPS, TCP, ICMP)."""

from typing import Optional
from fastapi import APIRouter, Body, Depends, HTTPException, status
from sqlalchemy.orm import Session
from core.database import get_db
from models.user import User
from routers.auth import get_current_user
from services.probe_crud_service import (
    create_probe_entry,
    delete_probe_entry,
    get_probe_history_payload,
    list_probes_payload,
    test_probe_adhoc_entry,
    test_probe_now_entry,
    toggle_probe_entry,
    update_probe_entry,
)

router = APIRouter(tags=["Synthetic Probing"])


def _require_probing_perm(user: User) -> None:
    if not (user.is_master_admin or user.has_perm("can_probing")):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Synthetic Probing permission (can_probing) is required",
        )


@router.get("/api/probes")
def list_probes(
    probe_type: Optional[str] = None,
    status_filter: Optional[str] = None,
    server_id: Optional[str] = None,
    search: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return list_probes_payload(db, user, probe_type, status_filter, server_id, search)


@router.post("/api/probes")
async def create_probe(body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _require_probing_perm(user)
    return await create_probe_entry(db, user, body)


@router.put("/api/probes/{pid}")
async def update_probe(pid: int, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _require_probing_perm(user)
    return await update_probe_entry(db, user, pid, body)


@router.delete("/api/probes/{pid}")
def delete_probe(pid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _require_probing_perm(user)
    return delete_probe_entry(db, user, pid)


@router.post("/api/probes/{pid}/toggle")
def toggle_probe(pid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _require_probing_perm(user)
    return toggle_probe_entry(db, user, pid)


@router.post("/api/probes/test-adhoc")
async def test_probe_adhoc(body: dict = Body(...), user: User = Depends(get_current_user)):
    _require_probing_perm(user)
    return await test_probe_adhoc_entry(user, body)


@router.post("/api/probes/{pid}/test")
async def test_probe_now(pid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _require_probing_perm(user)
    return await test_probe_now_entry(db, user, pid)


@router.get("/api/probes/{pid}/history")
def probe_history(pid: int, limit: int = 50, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return get_probe_history_payload(db, user, pid, limit)
