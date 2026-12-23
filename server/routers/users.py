"""Transport-only API router for user administration, profile self-service, and 2FA."""

from datetime import datetime
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
import security_auth
from core.database import get_db
from models.user import User
from routers.auth import get_current_user, get_current_session_id
from services.user_service import (
    admin_reset_user_2fa_entry,
    change_own_password_entry,
    confirm_user_2fa_entry,
    create_user_entry,
    delete_user_entry,
    disable_user_2fa_entry,
    get_user_metadata_payload,
    get_user_profile_payload,
    list_users_payload,
    regenerate_user_recovery_entry,
    reset_user_password_entry,
    toggle_user_status_entry,
    update_user_entry,
)

router = APIRouter(prefix="/api/users", tags=["User Management"])


class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str


class AdminResetPasswordRequest(BaseModel):
    new_password: str


class UserCreateRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=12)
    role: str = Field("operator", pattern="^(operator|viewer)$")
    permissions: Optional[Dict[str, bool]] = None
    allowed_server_ids: Optional[List[int]] = None


class UserUpdateRequest(BaseModel):
    username: Optional[str] = None
    password: Optional[str] = None
    confirm_password: Optional[str] = None
    current_password: Optional[str] = None
    role: Optional[str] = Field(None, pattern="^(master_admin|operator|viewer)$")
    is_active: Optional[int] = Field(None, ge=0, le=1)
    permissions: Optional[Dict[str, bool]] = None
    allowed_server_ids: Optional[List[int]] = None


class UserStatusUpdateRequest(BaseModel):
    is_active: int = Field(..., ge=0, le=1)


class TotpConfirmRequest(BaseModel):
    secret: str
    code: str
    current_password: str
    current_totp_code: Optional[str] = None


class TotpDisableRequest(BaseModel):
    password: str


class UserResponse(BaseModel):
    id: int
    username: str
    role: str
    is_active: int
    totp_enabled: int = 0
    created_at: Optional[datetime] = None
    last_login_at: Optional[datetime] = None
    last_login_ip: Optional[str] = None
    password_changed_at: Optional[datetime] = None
    created_by: Optional[str] = None
    permissions: Optional[Dict[str, bool]] = None
    allowed_server_ids: Optional[List[int]] = None

    class Config:
        from_attributes = True


class UserProfileResponse(BaseModel):
    id: int
    username: str
    role: str
    is_master_admin: bool
    is_active: int
    totp_enabled: int = 0
    recovery_codes_count: int = 0
    created_at: Optional[datetime] = None
    last_login_at: Optional[datetime] = None
    last_login_ip: Optional[str] = None
    password_changed_at: Optional[datetime] = None
    permissions: Optional[dict] = None
    allowed_server_ids: Optional[list] = None


@router.get("/metadata")
@router.get("/meta/metadata")
def get_user_metadata(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not (user.is_master_admin or user.has_perm("can_manage_users") or user.has_perm("can_manage_viewers")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    return get_user_metadata_payload(db, user)


@router.get("/profile", response_model=UserProfileResponse)
@router.get("/me", response_model=UserProfileResponse)
def get_user_profile(user: User = Depends(get_current_user)):
    return get_user_profile_payload(user)


@router.put("/me/password")
def change_own_password(req: PasswordChangeRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db), sid: Optional[str] = Depends(get_current_session_id)):
    return change_own_password_entry(db, user, req.current_password, req.new_password, keep_sid=sid)


@router.get("", response_model=List[UserResponse])
def list_users(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return list_users_payload(db, user)


@router.post("", response_model=UserResponse)
def create_user(req: UserCreateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return create_user_entry(db, user, req)


@router.put("/{user_id}", response_model=UserResponse)
def update_user(user_id: int, req: UserUpdateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db), sid: Optional[str] = Depends(get_current_session_id)):
    return update_user_entry(db, user, user_id, req, keep_sid=sid)


@router.put("/{user_id}/status")
def toggle_user_status(user_id: int, req: UserStatusUpdateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return toggle_user_status_entry(db, user, user_id, req.is_active)


@router.put("/{user_id}/reset-password")
def reset_user_password(user_id: int, req: AdminResetPasswordRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return reset_user_password_entry(db, user, user_id, req.new_password)


@router.delete("/{user_id}")
def delete_user(user_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return delete_user_entry(db, user, user_id)


@router.post("/2fa/init")
def api_user_2fa_init(user: User = Depends(get_current_user)):
    if user.is_viewer:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Viewers cannot configure 2FA. Managed by administrator.")
    raw_secret = security_auth.generate_totp_secret()
    totp_uri = security_auth.generate_totp_uri(raw_secret, user.username)
    return {
        "ok": True,
        "raw_secret": raw_secret,
        "formatted_secret": security_auth.format_secret_display(raw_secret),
        "totp_uri": totp_uri,
        "qr_data_url": security_auth.generate_qr_data_url(totp_uri),
    }


@router.post("/2fa/confirm")
def api_user_2fa_confirm(req: TotpConfirmRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return confirm_user_2fa_entry(db, user, req.secret, req.code, req.current_password, req.current_totp_code)


@router.post("/2fa/disable")
def api_user_2fa_disable(req: TotpDisableRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return disable_user_2fa_entry(db, user, req.password)


@router.post("/2fa/regenerate-recovery")
def api_user_2fa_regenerate_recovery(req: TotpDisableRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return regenerate_user_recovery_entry(db, user, req.password)


@router.post("/{user_id}/reset-2fa")
def api_admin_reset_user_2fa(user_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return admin_reset_user_2fa_entry(db, user, user_id)
