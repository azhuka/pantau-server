import json
import secrets
import uuid
from datetime import datetime, timedelta
from core.time_utils import utcnow
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from config import settings
import security_auth
from core.database import get_db
from core.security import verify_password, create_access_token, decode_access_token, oauth2_scheme
from models.user import User, LoginAttempt, AppSession
from models.misc import AuditLog

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

LOGIN_MAX_FAILS = 5
LOGIN_LOCK_DURATIONS = [60, 300, 1800, 7200]
SESSION_COOKIE_NAME = "pantau_session"
CSRF_COOKIE_NAME = "pantau_csrf"


def _is_https_request(request: Request) -> bool:
    peer = request.client.host if request.client else ""
    if peer in ("127.0.0.1", "::1", "localhost"):
        xfp = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
        if xfp == "https":
            return True
    return request.url.scheme == "https"


def _set_auth_cookies(response: Response, request: Request, token: str) -> None:
    max_age = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    secure = _is_https_request(request)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=secure,
        path="/",
        max_age=max_age,
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=secrets.token_urlsafe(32),
        httponly=False,
        samesite="lax",
        secure=secure,
        path="/",
        max_age=max_age,
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    response.delete_cookie(key=CSRF_COOKIE_NAME, path="/")


def get_request_token(request: Request, bearer_token: Optional[str] = Depends(oauth2_scheme)) -> Optional[str]:
    """Read session JWT from Authorization Bearer header first (when sent), else HttpOnly cookie."""
    return bearer_token or request.cookies.get(SESSION_COOKIE_NAME)

def _client_ip(request: Request) -> str:
    peer = request.client.host if request.client else "127.0.0.1"
    # Only trust X-Forwarded-For when the direct connection comes from a local reverse proxy.
    if peer in ("127.0.0.1", "::1", "localhost"):
        fwd = request.headers.get("x-forwarded-for")
        if fwd:
            return fwd.split(",")[0].strip()
    return peer

def _login_trial(db: Session, ip: str) -> LoginAttempt:
    row = db.query(LoginAttempt).filter(LoginAttempt.ip_address == ip).first()
    if row is None:
        row = LoginAttempt(ip_address=ip, fails=0, updated_at=utcnow())
        db.add(row)
        db.flush()
    return row

def _lock_remaining(row: LoginAttempt) -> int:
    if row.lock_until is None:
        return 0
    rem = int((row.lock_until - utcnow()).total_seconds())
    return max(0, rem)

class LoginRequest(BaseModel):
    username: str
    password: str

class Login2faRequest(BaseModel):
    preauth_token: str
    code: str

class TokenResponse(BaseModel):
    access_token: Optional[str] = None
    token_type: str = "bearer"
    user: Optional[dict] = None
    requires_2fa: bool = False
    preauth_token: Optional[str] = None
    username: Optional[str] = None

def get_current_user(token: Optional[str] = Depends(get_request_token), db: Session = Depends(get_db)) -> User:
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid token")
    username = payload.get("sub")
    if not username:
        raise HTTPException(status_code=401, detail="Invalid token payload")
    user = db.query(User).filter(User.username == username, User.is_active == 1).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found or inactive")
    jti = payload.get("jti")
    if not jti:
        raise HTTPException(status_code=401, detail="Session required")
    session = db.query(AppSession).filter(AppSession.sid == jti).first()
    if not session or session.user_id != user.id or session.expires_at < utcnow():
        raise HTTPException(status_code=401, detail="Session expired or revoked")
    return user


def get_current_session_id(token: Optional[str] = Depends(get_request_token)) -> Optional[str]:
    """Return the server-side session id carried by the current token, if any."""
    payload = decode_access_token(token or "") or {}
    return payload.get("jti")


def _issue_session_token(db: Session, user: User, request: Request, ip: str) -> str:
    """Create an access token bound to a revocable server-side session."""
    ttl = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    sid = uuid.uuid4().hex
    token = create_access_token(
        data={"sub": user.username, "role": user.role, "uid": user.id, "jti": sid},
        expires_delta=ttl,
    )
    db.add(AppSession(
        sid=sid,
        user_id=user.id,
        ip_address=ip,
        user_agent=(request.headers.get("user-agent") or "")[:255] or None,
        expires_at=utcnow() + ttl,
    ))
    return token

def _serialize_auth_user(user: User) -> dict:
    """Serialize authenticated user profile and RBAC matrix."""
    return {
        "id": user.id,
        "username": user.username,
        "role": user.role,
        "is_master_admin": user.is_master_admin,
        "is_operator": user.is_operator,
        "is_viewer": user.is_viewer,
        "totp_enabled": bool(user.totp_enabled),
        "permissions": user.get_permissions(),
        "allowed_server_ids": user.get_allowed_server_ids(),
    }


def _record_login_failure(db: Session, trial: LoginAttempt) -> None:
    """Increment failed login/2FA attempt counter and apply exponential lockout."""
    trial.fails = (trial.fails or 0) + 1
    trial.updated_at = utcnow()
    if trial.fails >= LOGIN_MAX_FAILS:
        lock_secs = LOGIN_LOCK_DURATIONS[min(trial.fails - LOGIN_MAX_FAILS, len(LOGIN_LOCK_DURATIONS) - 1)]
        trial.lock_until = utcnow() + timedelta(seconds=lock_secs)
    db.commit()


@router.post("/login", response_model=TokenResponse)
def login(req: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    ip = _client_ip(request)
    trial = _login_trial(db, ip)
    remaining = _lock_remaining(trial)
    if remaining > 0:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed login attempts. Please wait {remaining} seconds."
        )

    clean_username = req.username.strip()
    user = db.query(User).filter(User.username == clean_username).first()
    if not user or not verify_password(req.password, user.password_hash):
        _record_login_failure(db, trial)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password"
        )
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")

    # If 2FA is active, issue short-lived pre-auth token (300 seconds)
    if user.totp_enabled and user.totp_secret:
        preauth_tok = security_auth.create_preauth_token(user.id, settings.effective_secret_key, ttl_seconds=300)
        return {
            "requires_2fa": True,
            "preauth_token": preauth_tok,
            "username": user.username,
            "token_type": "bearer",
        }

    trial.fails = 0
    trial.lock_until = None
    trial.updated_at = utcnow()
    user.last_login_at = utcnow()
    user.last_login_ip = ip

    audit = AuditLog(
        username=user.username,
        action="login",
        target=user.username,
        result="success",
        meta=json.dumps({"ip": ip}),
        created_at=utcnow()
    )
    db.add(audit)
    if user.role != "master_admin":
        from services.operator_message_service import record_web_login_notice
        record_web_login_notice(db, user.username, ip)
    token = _issue_session_token(db, user, request, ip)
    db.commit()
    _set_auth_cookies(response, request, token)

    return {
        "access_token": token,
        "token_type": "bearer",
        "requires_2fa": False,
        "user": _serialize_auth_user(user),
    }

@router.post("/login-2fa", response_model=TokenResponse)
def login_2fa(req: Login2faRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    ip = _client_ip(request)
    trial = _login_trial(db, ip)
    remaining = _lock_remaining(trial)
    if remaining > 0:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed 2FA attempts. Please wait {remaining} seconds."
        )

    uid = security_auth.verify_preauth_token(req.preauth_token, settings.effective_secret_key)
    if not uid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="2FA session has expired or is invalid. Please sign in again."
        )

    user = db.query(User).filter(User.id == uid).first()
    if not user or not user.is_active or not user.totp_enabled or not user.totp_secret:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is invalid or 2FA is not enabled."
        )

    clean_code = req.code.strip()
    is_valid = False

    # 1. Try 6-digit TOTP code
    totp_clean = clean_code.replace(" ", "").replace("-", "")
    if len(totp_clean) == 6 and totp_clean.isdigit():
        if security_auth.verify_totp(user.totp_secret, totp_clean):
            is_valid = True

    # 2. Try Emergency Recovery Code if TOTP didn't match
    if not is_valid and user.recovery_codes:
        ok_rec, next_hashes_json = security_auth.verify_and_consume_recovery_code(clean_code, user.recovery_codes)
        if ok_rec:
            is_valid = True
            user.recovery_codes = next_hashes_json

    if not is_valid:
        _record_login_failure(db, trial)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid 2FA authenticator code or emergency recovery code."
        )

    trial.fails = 0
    trial.lock_until = None
    trial.updated_at = utcnow()
    user.last_login_at = utcnow()
    user.last_login_ip = ip

    audit = AuditLog(
        username=user.username,
        action="login_2fa",
        target=user.username,
        result="success",
        meta=json.dumps({"ip": ip}),
        created_at=utcnow()
    )
    db.add(audit)
    if user.role != "master_admin":
        from services.operator_message_service import record_web_login_notice
        record_web_login_notice(db, user.username, ip)
    token = _issue_session_token(db, user, request, ip)
    db.commit()
    _set_auth_cookies(response, request, token)

    return {
        "access_token": token,
        "token_type": "bearer",
        "requires_2fa": False,
        "user": _serialize_auth_user(user),
    }

@router.post("/logout")
def logout(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db), token: Optional[str] = Depends(get_request_token)):
    payload = decode_access_token(token or "") or {}
    jti = payload.get("jti")
    if jti:
        db.query(AppSession).filter(AppSession.sid == jti).delete(synchronize_session=False)
    audit = AuditLog(
        username=user.username,
        action="logout",
        target=user.username,
        result="success",
        created_at=utcnow()
    )
    db.add(audit)
    db.commit()
    from core.security import revoke_user_terminal_leases, revoke_user_file_manager_leases
    revoke_user_terminal_leases(user.id)
    revoke_user_file_manager_leases(user.id)
    _clear_auth_cookies(response)
    return {"ok": True, "message": "Logged out successfully"}

@router.post("/logout-all")
def logout_all_devices(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Revoke every active session belonging to the current user across all devices."""
    revoked = db.query(AppSession).filter(AppSession.user_id == user.id).delete(synchronize_session=False)
    db.add(AuditLog(
        username=user.username,
        action="logout_all",
        target=user.username,
        result="success",
        meta=json.dumps({"revoked_sessions": int(revoked or 0)}),
        created_at=utcnow(),
    ))
    db.commit()
    from core.security import revoke_user_terminal_leases, revoke_user_file_manager_leases
    revoke_user_terminal_leases(user.id)
    revoke_user_file_manager_leases(user.id)
    _clear_auth_cookies(response)
    return {"ok": True, "revoked_sessions": int(revoked or 0), "message": "All active sessions revoked"}

@router.get("/me")
def get_me(user: User = Depends(get_current_user)):
    return _serialize_auth_user(user)
