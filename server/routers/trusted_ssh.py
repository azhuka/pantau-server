"""Transport-only API router for Trusted SSH Sources management."""

from fastapi import APIRouter, Body, Depends
from sqlalchemy.orm import Session

from core.database import get_db
from models.user import User
from routers.auth import get_current_user
from services.trusted_ssh_service import (
    create_trusted_ssh_rule,
    list_trusted_ssh_rules,
    revoke_trusted_ssh_rule,
)

router = APIRouter(prefix="/api/trusted-ssh", tags=["Trusted SSH"])


@router.get("")
def list_trusted_ssh_endpoint(
    server_id: int | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {"ok": True, "rules": list_trusted_ssh_rules(db, user, server_id=server_id)}


@router.post("")
def create_trusted_ssh_endpoint(
    body: dict = Body(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return create_trusted_ssh_rule(db, user, body)


@router.delete("/{tid}")
def revoke_trusted_ssh_endpoint(
    tid: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return revoke_trusted_ssh_rule(db, user, tid)
