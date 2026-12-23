"""Domain service for user management, RBAC scope isolation, password policy, and 2FA."""

import json
import re
from datetime import datetime
from core.time_utils import utcnow
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
import security_auth
from core.security import get_password_hash, verify_password
from models.misc import AuditLog
from models.server import Server
from models.user import User, AppSession
from security_auth import OPERATOR_PERMISSIONS


def enforce_password_strength(password: str) -> None:
    """Enforce NIST SP 800-63B password complexity via canonical security_auth."""
    ok, err_msg = security_auth.validate_password_strength(password)
    if not ok:
        raise HTTPException(status_code=400, detail=err_msg)


def _revoke_user_sessions(db: Session, user_id: int, keep_sid: str | None = None) -> int:
    """Delete server-side sessions and step-up leases for a user."""
    from core.security import revoke_user_terminal_leases, revoke_user_file_manager_leases
    revoke_user_terminal_leases(user_id)
    revoke_user_file_manager_leases(user_id)
    q = db.query(AppSession).filter(AppSession.user_id == user_id)
    if keep_sid:
        q = q.filter(AppSession.sid != keep_sid)
    return q.delete(synchronize_session=False)


def _master_admin_usernames(db: Session, actor: User) -> set[str] | None:
    """Return lowercased master-admin usernames to mask when actor is not master-admin."""
    if actor.is_master_admin:
        return None
    masters = db.query(User.username).filter(User.role.in_(["master_admin", "master-admin"])).all()
    return {m[0].strip().lower() for m in masters if m[0]}


def serialize_user(u: User, mask_usernames: set[str] | None = None) -> dict:
    """Serialize User ORM object to UserResponse dictionary."""
    created_by = u.created_by
    if mask_usernames and created_by and created_by.strip().lower() in mask_usernames:
        created_by = "System"
    return {
        "id": u.id,
        "username": u.username,
        "role": u.role,
        "is_active": u.is_active,
        "totp_enabled": int(u.totp_enabled or 0),
        "created_at": u.created_at,
        "last_login_at": u.last_login_at,
        "last_login_ip": getattr(u, "last_login_ip", None),
        "password_changed_at": getattr(u, "password_changed_at", None),
        "created_by": created_by,
        "permissions": u.get_permissions(),
        "allowed_server_ids": u.get_allowed_server_ids(),
    }


def get_authorized_target_user(db: Session, actor: User, user_id: int) -> User:
    """Fetch target user enforcing RBAC permissions and Zero-Knowledge 404 masking."""
    can_manage_users = actor.is_master_admin or actor.has_perm("can_manage_users")
    can_manage_viewers = can_manage_users or actor.has_perm("can_manage_viewers")
    if not can_manage_viewers:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You do not have user management permissions.",
        )

    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    if target.is_master_admin and not actor.is_master_admin:
        raise HTTPException(status_code=404, detail="User not found.")
    if not can_manage_users and target.role != "viewer":
        raise HTTPException(status_code=404, detail="User not found.")
    actor_scope = actor.get_allowed_server_ids()
    if actor_scope is not None:
        if target.role in ("operator_utama", "operator-utama"):
            raise HTTPException(status_code=404, detail="User not found.")
        target_scope = target.get_allowed_server_ids()
        if target_scope is None or not set(target_scope).issubset(set(actor_scope)):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Scoped operators can only manage users within their own asset scope.",
            )
    return target


def get_user_metadata_payload(db: Session, user: User | None = None) -> dict:
    """Return granular permission definitions and active host list scoped to actor."""
    q = db.query(Server.id, Server.hostname, Server.ip_address).filter(Server.is_active == 1)
    allowed = user.get_allowed_server_ids() if user is not None else None
    if allowed is not None:
        if not allowed:
            return {"permissions": OPERATOR_PERMISSIONS, "servers": []}
        q = q.filter(Server.id.in_(allowed))
    servers = q.order_by(Server.hostname.asc()).all()
    return {
        "permissions": OPERATOR_PERMISSIONS,
        "servers": [{"id": s.id, "hostname": s.hostname, "ip_address": s.ip_address} for s in servers],
    }


def get_user_profile_payload(user: User) -> dict:
    """Return current authenticated user profile including 2FA recovery code count."""
    rec_count = 0
    if user.recovery_codes:
        try:
            codes = json.loads(user.recovery_codes)
            rec_count = len(codes) if isinstance(codes, list) else 0
        except Exception:
            rec_count = 0
    return {
        "id": user.id,
        "username": user.username,
        "role": user.role,
        "is_master_admin": user.is_master_admin,
        "is_active": user.is_active,
        "totp_enabled": int(user.totp_enabled or 0),
        "recovery_codes_count": rec_count,
        "created_at": user.created_at,
        "last_login_at": user.last_login_at,
        "last_login_ip": getattr(user, "last_login_ip", None),
        "password_changed_at": getattr(user, "password_changed_at", None),
        "permissions": user.get_permissions(),
        "allowed_server_ids": user.get_allowed_server_ids(),
    }


def change_own_password_entry(db: Session, user: User, current_password: str, new_password: str, keep_sid: str | None = None) -> dict:
    """Update password for the current non-viewer user."""
    if user.is_viewer:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Viewers cannot change credentials directly. Managed by administrator.",
        )
    if not verify_password(current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    enforce_password_strength(new_password)
    if current_password == new_password:
        raise HTTPException(status_code=400, detail="New password cannot be the same as the current password.")

    now = utcnow()
    user.password_hash = get_password_hash(new_password)
    user.password_changed_at = now
    _revoke_user_sessions(db, user.id, keep_sid)
    db.add(AuditLog(
        username=user.username,
        action="user_password_change",
        target=user.username,
        result="success",
        created_at=now,
    ))
    db.commit()
    return {"ok": True, "message": "Password updated successfully."}


def list_users_payload(db: Session, actor: User) -> list[dict]:
    """List authorized users with Zero-Knowledge filtering of master-admin."""
    if actor.is_viewer:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Viewers do not have user management permissions.",
        )

    if actor.is_master_admin:
        query = db.query(User)
    elif actor.has_perm("can_manage_users"):
        query = db.query(User).filter(~User.role.in_(["master_admin", "master-admin"]))
    elif actor.has_perm("can_manage_viewers"):
        query = db.query(User).filter(User.role.in_(["viewer", "guest", "tamu"]))
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You do not have user management permissions.",
        )

    mask_names = _master_admin_usernames(db, actor)
    rows = query.order_by(User.id.asc()).all()
    actor_scope = actor.get_allowed_server_ids()
    if actor_scope is not None:
        actor_set = set(actor_scope)
        filtered = []
        for u in rows:
            if u.id == actor.id:
                filtered.append(u)
                continue
            u_scope = u.get_allowed_server_ids()
            if u_scope is not None and set(u_scope).issubset(actor_set):
                filtered.append(u)
        rows = filtered
    return [serialize_user(u, mask_usernames=mask_names) for u in rows]


def create_user_entry(db: Session, actor: User, req) -> dict:
    """Create an operator or viewer account honoring RBAC and server-scope constraints."""
    if actor.is_viewer:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Viewers do not have user management permissions.")

    can_manage_users = actor.is_master_admin or actor.has_perm("can_manage_users")
    can_manage_viewers = can_manage_users or actor.has_perm("can_manage_viewers")
    if not can_manage_viewers:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: You do not have permission to create users.")

    if not actor.is_master_admin and req.role in ("master_admin", "master-admin"):
        raise HTTPException(status_code=400, detail="Cannot create master-admin account.")

    clean_username = req.username.strip()
    existing_user = db.query(User).filter(User.username == clean_username).first()
    if existing_user:
        if existing_user.is_master_admin and not actor.is_master_admin:
            raise HTTPException(status_code=400, detail="Username is reserved or unavailable.")
        raise HTTPException(status_code=400, detail=f"Username '{clean_username}' already exists.")

    enforce_password_strength(req.password)

    assigned_role = "viewer" if not can_manage_users else (req.role if req.role in ("operator", "viewer") else "viewer")
    perms_json = None
    allowed_servers_json = None
    if assigned_role == "operator":
        if req.permissions is not None:
            if not actor.is_master_admin:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only master-admin can assign operator permissions.")
            perms_json = json.dumps(req.permissions)
        creator_scope = actor.get_allowed_server_ids()
        if creator_scope is not None:
            requested = sorted(req.allowed_server_ids or [])
            if not requested or not set(requested).issubset(set(creator_scope)):
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Scoped operators can only assign assets within their own scope.")
            allowed_servers_json = json.dumps(requested)
        elif req.allowed_server_ids is not None:
            allowed_servers_json = json.dumps(sorted(req.allowed_server_ids)) if req.allowed_server_ids else None

    now = utcnow()
    new_user = User(
        username=clean_username,
        password_hash=get_password_hash(req.password),
        role=assigned_role,
        is_active=1,
        created_by=actor.username,
        password_changed_at=now,
        permissions=perms_json,
        allowed_server_ids=allowed_servers_json,
    )
    db.add(new_user)
    db.add(AuditLog(
        username=actor.username,
        action="user_add",
        target=f"{clean_username} ({assigned_role})",
        result="success",
        created_at=now,
    ))
    db.commit()
    db.refresh(new_user)
    return serialize_user(new_user)


def update_user_entry(db: Session, actor: User, user_id: int, req, keep_sid: str | None = None) -> dict:
    """Update user profile, credentials, role, permissions, and allowed server scope."""
    pwd_changed = False
    deactivated = False
    if user_id == actor.id:
        if actor.is_viewer:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Viewers cannot edit account credentials directly.")
        target = actor
    else:
        target = get_authorized_target_user(db, actor, user_id)

    if req.username and req.username.strip():
        clean_user = req.username.strip()
        if not re.match(r"^[a-zA-Z0-9_\-\.]{3,50}$", clean_user):
            raise HTTPException(status_code=400, detail="Username must be 3-50 alphanumeric characters (letters, numbers, _, -, .).")
        if clean_user != target.username:
            if user_id == actor.id:
                cur_pwd = (req.current_password or "").strip()
                if not cur_pwd or not verify_password(cur_pwd, target.password_hash):
                    raise HTTPException(status_code=400, detail="Current password is incorrect.")
            if db.query(User).filter(User.username == clean_user, User.id != target.id).first():
                raise HTTPException(status_code=400, detail=f"Username '{clean_user}' is already taken.")
            target.username = clean_user

    if req.password and req.password.strip():
        pwd_clean = req.password.strip()
        if user_id == actor.id:
            cur_pwd = (req.current_password or "").strip()
            if not cur_pwd or not verify_password(cur_pwd, target.password_hash):
                raise HTTPException(status_code=400, detail="Current password is incorrect.")
        if req.confirm_password and pwd_clean != req.confirm_password.strip():
            raise HTTPException(status_code=400, detail="New password and confirmation do not match.")
        enforce_password_strength(pwd_clean)
        target.password_hash = get_password_hash(pwd_clean)
        target.password_changed_at = utcnow()
        pwd_changed = True

    if user_id != actor.id:
        if target.is_master_admin:
            if req.role and req.role not in ("master_admin", "master-admin"):
                raise HTTPException(status_code=400, detail="Cannot change role of master-admin account.")
        elif req.role is not None:
            if req.role in ("master_admin", "master-admin"):
                raise HTTPException(status_code=400, detail="Cannot promote user to master-admin.")
            if not (actor.is_master_admin or actor.has_perm("can_manage_users")):
                req.role = "viewer"
            target.role = req.role

        if req.is_active is not None:
            if target.is_master_admin and req.is_active == 0:
                raise HTTPException(status_code=400, detail="The master-admin account cannot be deactivated.")
            target.is_active = req.is_active
            deactivated = req.is_active == 0

        if req.permissions is not None:
            if not actor.is_master_admin:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only master-admin can edit operator permissions.")
            if target.role in ("operator", "operator_utama", "operator-utama", "operator_pembantu", "operator-pembantu"):
                target.permissions = json.dumps(req.permissions)

        if req.allowed_server_ids is not None:
            if target.role in ("operator", "operator_utama", "operator-utama", "operator_pembantu", "operator-pembantu"):
                creator_scope = actor.get_allowed_server_ids()
                if creator_scope is not None:
                    requested = sorted(req.allowed_server_ids or [])
                    if not requested or not set(requested).issubset(set(creator_scope)):
                        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Scoped operators can only assign assets within their own scope.")
                    target.allowed_server_ids = json.dumps(requested)
                else:
                    target.allowed_server_ids = json.dumps(sorted(req.allowed_server_ids)) if req.allowed_server_ids else ("[]" if actor.is_master_admin else target.allowed_server_ids)
            else:
                target.allowed_server_ids = None

        if target.role == "viewer":
            target.permissions = None
            target.allowed_server_ids = None

    if pwd_changed:
        _revoke_user_sessions(db, target.id, keep_sid if target.id == actor.id else None)
    if deactivated:
        _revoke_user_sessions(db, target.id)

    db.add(AuditLog(
        username=actor.username,
        action="user_update",
        target=f"{target.username} ({target.role})",
        result="success",
        meta=json.dumps({"target_id": target.id}),
        created_at=utcnow(),
    ))
    db.commit()
    db.refresh(target)
    return serialize_user(target, mask_usernames=_master_admin_usernames(db, actor))


def toggle_user_status_entry(db: Session, actor: User, user_id: int, is_active: int) -> dict:
    """Activate or deactivate a target user account."""
    target = get_authorized_target_user(db, actor, user_id)
    if target.id == actor.id:
        raise HTTPException(status_code=400, detail="You cannot change the active status of your own account.")
    if target.is_master_admin:
        raise HTTPException(status_code=400, detail="The master-admin account cannot be disabled.")

    target.is_active = is_active
    if not is_active:
        _revoke_user_sessions(db, target.id)
    status_label = "activated" if is_active else "disabled"
    db.add(AuditLog(
        username=actor.username,
        action="user_update",
        target=target.username,
        result="success",
        meta=f"Account {status_label}",
        created_at=utcnow(),
    ))
    db.commit()
    return {"ok": True, "message": f"User '{target.username}' has been {status_label}."}


def reset_user_password_entry(db: Session, actor: User, user_id: int, new_password: str) -> dict:
    """Reset another user's password by an authorized administrator."""
    target = get_authorized_target_user(db, actor, user_id)
    if target.id == actor.id:
        raise HTTPException(status_code=400, detail="Use your profile settings with your current password to change your own password.")
    enforce_password_strength(new_password)

    now = utcnow()
    target.password_hash = get_password_hash(new_password)
    target.password_changed_at = now
    _revoke_user_sessions(db, target.id)
    db.add(AuditLog(
        username=actor.username,
        action="user_password_reset",
        target=target.username,
        result="success",
        created_at=now,
    ))
    db.commit()
    return {"ok": True, "message": f"Password for user '{target.username}' has been reset successfully."}


def delete_user_entry(db: Session, actor: User, user_id: int) -> dict:
    """Delete a target user account with self and master-admin protection."""
    target = get_authorized_target_user(db, actor, user_id)
    if target.id == actor.id:
        raise HTTPException(status_code=400, detail="You cannot delete your own account.")
    if target.is_master_admin:
        raise HTTPException(status_code=400, detail="The master-admin account cannot be deleted.")

    username_deleted = target.username
    _revoke_user_sessions(db, target.id)
    db.delete(target)
    db.add(AuditLog(
        username=actor.username,
        action="user_delete",
        target=username_deleted,
        result="success",
        created_at=utcnow(),
    ))
    db.commit()
    return {"ok": True, "message": f"User '{username_deleted}' has been deleted."}


def confirm_user_2fa_entry(db: Session, user: User, secret: str, code: str, current_password: str, current_totp_code: str | None = None) -> dict:
    """Confirm TOTP code and enable 2FA after verifying current password (and active 2FA if replacing)."""
    if user.is_viewer:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Viewers cannot configure 2FA. Managed by administrator.")
    if not current_password or not verify_password(current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Incorrect account password.")
    if user.totp_enabled and user.totp_secret:
        if not current_totp_code or not security_auth.verify_totp(user.totp_secret, current_totp_code):
            raise HTTPException(status_code=400, detail="Valid current 2FA code is required to replace 2FA.")
    if not security_auth.verify_totp(secret, code):
        raise HTTPException(status_code=400, detail="Invalid or expired 2FA authentication code.")

    plain_codes, hashed_codes = security_auth.generate_recovery_codes(8)
    user.totp_secret = secret
    user.totp_enabled = 1
    user.recovery_codes = json.dumps(hashed_codes)
    db.commit()
    return {"ok": True, "message": "Two-factor authentication (2FA) enabled successfully.", "recovery_codes": plain_codes}


def disable_user_2fa_entry(db: Session, user: User, password: str) -> dict:
    """Disable 2FA after verifying current password."""
    if user.is_viewer:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Viewers cannot configure 2FA. Managed by administrator.")
    if not verify_password(password, user.password_hash):
        raise HTTPException(status_code=400, detail="Incorrect account password.")

    user.totp_secret = None
    user.totp_enabled = 0
    user.recovery_codes = None
    db.commit()
    return {"ok": True, "message": "2FA has been disabled successfully."}


def regenerate_user_recovery_entry(db: Session, user: User, password: str) -> dict:
    """Regenerate 2FA recovery codes after verifying current password."""
    if user.is_viewer:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Viewers cannot configure 2FA. Managed by administrator.")
    if not user.totp_enabled:
        raise HTTPException(status_code=400, detail="2FA is not active for this account.")
    if not password or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=400, detail="Incorrect account password.")
    plain_codes, hashed_codes = security_auth.generate_recovery_codes(8)
    user.recovery_codes = json.dumps(hashed_codes)
    db.commit()
    return {"ok": True, "recovery_codes": plain_codes}


def admin_reset_user_2fa_entry(db: Session, actor: User, user_id: int) -> dict:
    """Emergency 2FA reset for an operator by Master Admin."""
    if not actor.is_master_admin:
        raise HTTPException(status_code=403, detail="Only master-admin can reset user 2FA.")
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    target.totp_secret = None
    target.totp_enabled = 0
    target.recovery_codes = None
    db.add(AuditLog(
        username=actor.username,
        action="user_2fa_reset",
        target=target.username,
        result="success",
        created_at=utcnow(),
    ))
    db.commit()
    return {"ok": True, "message": f"2FA for user '{target.username}' has been disabled."}
