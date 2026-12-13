"""Transport-only API router for the shared operator Message Box."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from core.database import get_db
from models.user import User
from routers.auth import get_current_user
from services.operator_message_service import (
    clear_all_messages,
    delete_message_entry,
    list_messages_payload,
    mark_all_messages_read,
    mark_message_read,
)

router = APIRouter(prefix="/api/messages", tags=["Operator Messages"])


@router.get("")
def list_messages(
    limit: int = 100,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return list_messages_payload(db=db, user=user, limit=limit)


@router.post("/read-all")
def read_all_messages(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.is_viewer:
        raise HTTPException(status_code=403, detail="Access denied: Viewer accounts cannot modify messages")
    return mark_all_messages_read(db=db, user=user)


@router.post("/{message_id}/read")
def read_single_message(
    message_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.is_viewer:
        raise HTTPException(status_code=403, detail="Access denied: Viewer accounts cannot modify messages")
    return mark_message_read(db=db, user=user, message_id=message_id)


@router.delete("/clear")
def clear_messages(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.is_viewer:
        raise HTTPException(status_code=403, detail="Access denied: Viewer accounts cannot delete messages")
    return clear_all_messages(db=db, user=user)


@router.delete("/{message_id}")
def delete_single_message(
    message_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.is_viewer:
        raise HTTPException(status_code=403, detail="Access denied: Viewer accounts cannot delete messages")
    return delete_message_entry(db=db, user=user, message_id=message_id)
