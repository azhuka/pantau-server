"""Domain service for Remote File Manager RPC dispatch, step-up lease auth, and audited file ops."""

import asyncio
import base64
from datetime import datetime
from core.time_utils import utcnow, is_agent_online
import os
import secrets
import time
from urllib.parse import quote
from fastapi import HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session
import security_auth
from core.security import (
    get_file_manager_lease_remaining,
    is_file_manager_unlocked,
    revoke_file_manager_unlock,
    set_file_manager_unlock,
    verify_password,
)
from models.misc import AuditLog
from models.server import Server
from models.user import User

DEFAULT_BOOKMARKS = [
    {"label": "/ Root", "path": "/", "title": "Root Filesystem (/)"},
    {"label": "/var/log", "path": "/var/log", "title": "System Logs (/var/log)"},
    {"label": "/etc", "path": "/etc", "title": "System Config (/etc)"},
    {"label": "/opt", "path": "/opt", "title": "Optional Software (/opt)"},
    {"label": "/var/www", "path": "/var/www", "title": "Web Data (/var/www)"},
    {"label": "/tmp", "path": "/tmp", "title": "Temporary Directory (/tmp)"},
]

PROTECTED_SYSTEM_PATHS = {
    "/", "/root", "/home", "/etc", "/var", "/usr", "/bin", "/sbin", "/boot",
    "/dev", "/sys", "/proc", "/lib", "/lib64", "/run",
}


class FileManagerDispatcher:
    """In-memory RPC dispatcher between control-plane API requests and remote agents."""

    def __init__(self) -> None:
        self._pending: dict[int, list[dict]] = {}
        self._events: dict[int, asyncio.Event] = {}
        self._waiters: dict[str, tuple[int, asyncio.AbstractEventLoop, asyncio.Future]] = {}
        self._lock: asyncio.Lock | None = None

    def _get_lock(self) -> asyncio.Lock:
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    async def get_or_create_event(self, server_id: int) -> asyncio.Event:
        async with self._get_lock():
            if server_id not in self._events:
                self._events[server_id] = asyncio.Event()
            return self._events[server_id]

    async def dispatch(self, server_id: int, action: str, params: dict, timeout: float = 25.0) -> dict:
        req_id = secrets.token_hex(16)
        loop = asyncio.get_running_loop()
        fut = loop.create_future()
        self._waiters[req_id] = (server_id, loop, fut)
        req_item = {"id": req_id, "action": action, "params": params, "created_at": time.time()}

        from services.agent_control_hub import agent_control_hub

        sent_ws = agent_control_hub.send_frame(
            server_id,
            {"type": "file_req", "id": req_id, "action": action, "params": params},
        )
        if not sent_ws:
            async with self._get_lock():
                self._pending.setdefault(server_id, []).append(req_item)
                if server_id not in self._events:
                    self._events[server_id] = asyncio.Event()
                self._events[server_id].set()

        try:
            return await asyncio.wait_for(fut, timeout=timeout)
        except asyncio.TimeoutError:
            raise HTTPException(
                status_code=504,
                detail="Remote agent did not respond to file request (timeout). Ensure agent_pantau is running.",
            )
        finally:
            self._waiters.pop(req_id, None)
            async with self._get_lock():
                pending = self._pending.get(server_id)
                if pending:
                    self._pending[server_id] = [item for item in pending if item.get("id") != req_id]
                    if not self._pending[server_id] and server_id in self._events:
                        self._events[server_id].clear()

    async def pop_pending(self, server_id: int) -> list[dict]:
        async with self._get_lock():
            reqs = self._pending.pop(server_id, [])
            if server_id in self._events:
                self._events[server_id].clear()
            return reqs

    def resolve(self, req_id: str, result: dict, server_id: int | None = None) -> bool:
        entry = self._waiters.get(req_id)
        if not entry:
            return False
        owner_sid, loop, fut = entry
        if server_id is not None and owner_sid != server_id:
            return False
        if not fut.done():
            loop.call_soon_threadsafe(lambda: fut.set_result(result) if not fut.done() else None)
            return True
        return False

    def fail_server_waiters(self, server_id: int, error_msg: str) -> int:
        """Fail all in-flight file requests for a disconnected agent immediately."""
        failed = 0
        for req_id, (owner_sid, loop, fut) in list(self._waiters.items()):
            if owner_sid != server_id or fut.done():
                continue
            payload = {"ok": False, "error": error_msg}
            loop.call_soon_threadsafe(lambda f=fut, p=payload: f.set_result(p) if not f.done() else None)
            failed += 1
        return failed


file_dispatcher = FileManagerDispatcher()


def check_access_and_online_server(user: User, sid: int, db: Session, require_unlock: bool = True) -> Server:
    if not user.can_access_server(sid):
        raise HTTPException(status_code=403, detail="Access denied: You do not have permission for this server.")
    if not (user.is_master_admin or user.has_perm("can_file_manager")):
        raise HTTPException(status_code=403, detail="Access denied: File Manager permission (can_file_manager) is required.")
    if require_unlock and not is_file_manager_unlocked(user.id, sid):
        raise HTTPException(
            status_code=423,
            detail="File Manager session is locked. Please unlock with your password to continue.",
        )

    server = db.query(Server).filter(Server.id == sid, Server.is_active == 1).first()
    if not server:
        raise HTTPException(status_code=404, detail="Server not found.")

    now = utcnow()
    if not is_agent_online(server.last_seen, now):
        raise HTTPException(
            status_code=409,
            detail="Server is offline. Remote file operations are disabled until agent_pantau reconnects.",
        )
    return server


def record_file_audit(db: Session, sid: int, username: str, action: str, target: str, meta: str) -> None:
    try:
        db.add(AuditLog(
            server_id=sid,
            username=username,
            action=action,
            target=target[:255],
            result="success",
            meta=meta,
            created_at=utcnow(),
        ))
        db.commit()
    except Exception:
        db.rollback()
        raise


def get_file_manager_status_payload(db: Session, user: User, sid: int) -> dict:
    if not user.can_access_server(sid):
        raise HTTPException(status_code=403, detail="Access denied")
    server = db.query(Server).filter(Server.id == sid, Server.is_active == 1).first()
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")
    remaining = get_file_manager_lease_remaining(user.id, sid)
    return {
        "server_id": sid,
        "can_file_manager": bool(user.is_master_admin or user.has_perm("can_file_manager")),
        "is_unlocked": remaining > 0,
        "remaining_seconds": remaining,
        "user_has_totp": bool(user.totp_enabled and user.totp_secret),
    }


def unlock_file_manager_entry(db: Session, user: User, sid: int, body: dict) -> dict:
    if not (user.is_master_admin or user.has_perm("can_file_manager")):
        raise HTTPException(status_code=403, detail="Access denied: File Manager permission is required")
    if not user.can_access_server(sid):
        raise HTTPException(status_code=403, detail="Access denied")

    server = db.query(Server).filter(Server.id == sid, Server.is_active == 1).first()
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")

    password = str(body.get("password") or "").strip()
    totp_code = str(body.get("totp") or "").strip()
    try:
        duration_minutes = max(5, min(120, int(body.get("duration_minutes") or 15)))
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Invalid duration_minutes value")
    reason = str(body.get("reason") or "").strip()[:255]

    if not password:
        raise HTTPException(status_code=400, detail="User account password is required")

    if not verify_password(password, user.password_hash):
        db.add(AuditLog(
            server_id=sid, username=user.username, action="file_manager_unlock_fail",
            target=server.hostname, result="failed",
            meta="Invalid password during File Manager unlock challenge", created_at=utcnow(),
        ))
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid account password. File Manager access denied.")

    if user.totp_enabled and user.totp_secret:
        if not totp_code or not security_auth.verify_totp(user.totp_secret, totp_code):
            db.add(AuditLog(
                server_id=sid, username=user.username, action="file_manager_unlock_fail",
                target=server.hostname, result="failed",
                meta="Invalid 2FA code during File Manager unlock challenge", created_at=utcnow(),
            ))
            db.commit()
            raise HTTPException(status_code=401, detail="Invalid or expired 2FA / TOTP code")

    set_file_manager_unlock(user.id, sid, duration_minutes)
    meta = f"Duration: {duration_minutes}m, reason: {reason}" if reason else f"Duration: {duration_minutes}m"
    record_file_audit(db, sid, user.username, "file_manager_unlock", server.hostname, meta)
    return {"ok": True, "remaining_seconds": duration_minutes * 60, "message": f"File Manager unlocked for {duration_minutes} minutes"}


def lock_file_manager_entry(db: Session, user: User, sid: int) -> dict:
    if not user.can_access_server(sid):
        raise HTTPException(status_code=403, detail="Access denied")
    revoke_file_manager_unlock(user.id, sid)
    server = db.query(Server).filter(Server.id == sid, Server.is_active == 1).first()
    hostname = server.hostname if server else f"sid={sid}"
    record_file_audit(db, sid, user.username, "file_manager_lock", hostname, "File Manager session locked by operator")
    return {"ok": True, "message": "File Manager locked successfully"}


async def dispatch_checked(
    db: Session, user: User, sid: int, action: str, params: dict, err_detail: str, timeout: float = 25.0, require_unlock: bool = True
) -> dict:
    check_access_and_online_server(user, sid, db, require_unlock=require_unlock)
    res = await file_dispatcher.dispatch(sid, action, params, timeout=timeout)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", err_detail))
    return res


def assert_unprotected_paths(paths: list[str], verb: str) -> None:
    for p in paths:
        norm = os.path.normpath(p)
        if norm in PROTECTED_SYSTEM_PATHS:
            raise HTTPException(status_code=403, detail=f"Protected critical system directory cannot be {verb}: {p}")
        if (
            norm == "/etc/pantau"
            or norm.startswith("/etc/pantau/")
            or norm == "/opt/pantau"
            or norm.startswith("/opt/pantau/")
            or norm == "/usr/local/sbin"
            or norm.startswith("/usr/local/sbin/pantau-")
            or norm == "/etc/systemd/system/agent_pantau.service"
            or norm == "/etc/sudoers.d/pantau-agent"
        ):
            raise HTTPException(status_code=403, detail=f"Protected Pantau agent path cannot be {verb}: {p}")


async def download_remote_file_response(db: Session, user: User, sid: int, path: str) -> Response:
    assert_unprotected_paths([path], "downloaded")
    res = await dispatch_checked(db, user, sid, "read_binary", {"path": path}, "Failed to read remote file", timeout=35.0)
    try:
        raw_bytes = base64.b64decode(res.get("data_b64", ""))
    except Exception:
        raise HTTPException(status_code=500, detail="Failed to decode binary file data from remote agent")
    filename = os.path.basename(path) or "download.bin"
    safe_name = quote(filename)
    return Response(
        content=raw_bytes,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f"attachment; filename=\"{safe_name}\"; filename*=UTF-8''{safe_name}",
            "Content-Length": str(len(raw_bytes)),
        },
    )
