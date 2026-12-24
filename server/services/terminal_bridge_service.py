"""Domain service for xterm.js WebSocket terminal bridge, step-up lease auth, and agent PTY RPC."""

import asyncio
import json
import logging
import re
import secrets
import time
from datetime import datetime
from core.time_utils import is_agent_online, utcnow
from fastapi import HTTPException, WebSocket
from sqlalchemy.orm import Session
import jwt
import security_auth
from config import settings
from core.security import (
    get_terminal_lease_remaining,
    is_terminal_unlocked,
    revoke_terminal_unlock,
    set_terminal_unlock,
    verify_password,
)
from models.misc import AuditLog
from models.server import Server
from models.user import User

logger = logging.getLogger("pantau.terminal_bridge")

DA_QUERY_PATTERN = re.compile(
    r"\x1b\[c|\x1b\[0c|\x1b\[>c|\x1b\[>0c|\x1b\[>q|\x1b\]1[01];\?(?:\x07|\x1b\\)"
)
DA_RESP_PATTERN = re.compile(
    r"\x1b\[[?>!][0-9;]*c|\x1b\[\??[0-9]+;[0-9]+R|\x1b\[[0-9]+n|\x1b\](?:10|11);[^\x07\x1b]*(?:\x07|\x1b\\)"
)


class TerminalSessionBridge:
    def __init__(self, session_id: str, server_id: int, owner_user_id: int):
        self.session_id = session_id
        self.server_id = server_id
        self.owner_user_id = owner_user_id
        self.browser_ws: WebSocket | None = None
        self.stdin_queue: asyncio.Queue = asyncio.Queue()
        self.created_at = time.time()
        self.last_active = time.time()
        self.closed = False
        self.detached = False
        self.detached_at = 0.0
        self.output_buffer: list[str] = []
        self.buffer_len = 0
        self.MAX_BUFFER_CHARS = 250000

    def append_output(self, chunk: str):
        if not chunk:
            return
        cleaned = DA_QUERY_PATTERN.sub("", chunk)
        if not cleaned:
            return
        self.output_buffer.append(cleaned)
        self.buffer_len += len(cleaned)
        while self.buffer_len > self.MAX_BUFFER_CHARS and self.output_buffer:
            removed = self.output_buffer.pop(0)
            self.buffer_len -= len(removed)

    def get_buffered_output(self) -> str:
        return DA_QUERY_PATTERN.sub("", "".join(self.output_buffer))


class TerminalBridgeDispatcher:
    def __init__(self):
        self._sessions: dict[str, TerminalSessionBridge] = {}
        self._server_to_session: dict[tuple[int, int], str] = {}
        self._events: dict[int, asyncio.Event] = {}
        self._pending_opens: dict[int, list[str]] = {}
        self._lock = None

    def _get_lock(self):
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    async def get_or_create_event(self, server_id: int) -> asyncio.Event:
        if server_id not in self._events:
            self._events[server_id] = asyncio.Event()
        return self._events[server_id]

    def _evict_stale_locked(self) -> None:
        now = time.time()
        stale_ids = [
            sid_key
            for sid_key, br in self._sessions.items()
            if br.closed or (br.detached and (now - br.last_active) > 1800)
        ]
        for sid_key in stale_ids:
            br = self._sessions.pop(sid_key, None)
            if br:
                br.closed = True
                owner_key = (br.owner_user_id, br.server_id)
                if self._server_to_session.get(owner_key) == sid_key:
                    self._server_to_session.pop(owner_key, None)
                pending = self._pending_opens.get(br.server_id)
                if pending and sid_key in pending:
                    pending.remove(sid_key)
                    if not pending:
                        self._pending_opens.pop(br.server_id, None)

    async def open_or_attach_session(self, server_id: int, user_id: int, ws: WebSocket) -> tuple[TerminalSessionBridge, bool]:
        async with self._get_lock():
            self._evict_stale_locked()
            owner_key = (user_id, server_id)
            old_sid = self._server_to_session.get(owner_key)
            if old_sid and old_sid in self._sessions:
                existing = self._sessions[old_sid]
                if not existing.closed:
                    if existing.browser_ws and existing.browser_ws != ws:
                        try:
                            await existing.browser_ws.close(code=4409, reason="Replaced by new browser connection")
                        except Exception:
                            logger.debug("Failed to close replaced terminal websocket", exc_info=True)
                    existing.browser_ws = ws
                    existing.detached = False
                    existing.last_active = time.time()
                    return existing, True

            sess_id = secrets.token_hex(16)
            bridge = TerminalSessionBridge(sess_id, server_id, user_id)
            bridge.browser_ws = ws
            self._sessions[sess_id] = bridge
            self._server_to_session[owner_key] = sess_id

            from services.agent_control_hub import agent_control_hub

            if not agent_control_hub.send_frame(server_id, {"type": "term_open", "session_id": sess_id}):
                self._pending_opens.setdefault(server_id, []).append(sess_id)
                if server_id not in self._events:
                    self._events[server_id] = asyncio.Event()
                self._events[server_id].set()
            return bridge, False

    async def pop_pending_open(self, server_id: int) -> str | None:
        async with self._get_lock():
            pending = self._pending_opens.get(server_id)
            if not pending:
                if server_id in self._events:
                    self._events[server_id].clear()
                return None
            sess_id = pending.pop(0)
            if not pending:
                self._pending_opens.pop(server_id, None)
                if server_id in self._events:
                    self._events[server_id].clear()
            return sess_id

    def get_session(self, sess_id: str) -> TerminalSessionBridge | None:
        return self._sessions.get(sess_id)

    async def close_session(self, sess_id: str):
        bridge: TerminalSessionBridge | None = None
        async with self._get_lock():
            bridge = self._sessions.pop(sess_id, None)
            if bridge:
                bridge.closed = True
                owner_key = (bridge.owner_user_id, bridge.server_id)
                if self._server_to_session.get(owner_key) == sess_id:
                    self._server_to_session.pop(owner_key, None)
        if bridge:
            from services.agent_control_hub import agent_control_hub

            agent_control_hub.send_frame(bridge.server_id, {"type": "term_close", "session_id": sess_id})

    async def forward_browser_message(self, bridge: TerminalSessionBridge, msg: dict) -> None:
        """Forward browser terminal input/resize/close to agent WS or legacy stdin queue."""
        mtype = msg.get("type")
        if mtype == "close":
            await self.close_session(bridge.session_id)
            return
        if mtype == "input" and isinstance(msg.get("data", ""), str):
            cleaned = DA_RESP_PATTERN.sub("", msg["data"])
            if not cleaned:
                return
            msg["data"] = cleaned

        from services.agent_control_hub import agent_control_hub

        if agent_control_hub.send_frame(
            bridge.server_id,
            {"type": "term_stdin", "session_id": bridge.session_id, "msg": msg},
        ):
            return
        await bridge.stdin_queue.put(msg)

    async def handle_agent_stdout(self, server_id: int, session_id: str, chunk: str = "", busy: bool | None = None) -> bool:
        """Deliver PTY stdout/busy state from agent to attached browser WebSocket."""
        bridge = self.get_session(session_id)
        if not bridge or bridge.closed or bridge.server_id != server_id:
            return False
        if chunk or busy is not None:
            clean_chunk = DA_QUERY_PATTERN.sub("", chunk) if chunk else ""
            if clean_chunk:
                bridge.append_output(clean_chunk)
                bridge.last_active = time.time()
            if bridge.browser_ws:
                payload: dict = {"type": "stdout", "data": clean_chunk}
                if busy is not None:
                    payload["busy"] = bool(busy)
                try:
                    await bridge.browser_ws.send_text(json.dumps(payload))
                except Exception:
                    bridge.browser_ws = None
                    bridge.detached = True
                    bridge.detached_at = time.time()
        return True

    async def handle_agent_close(self, server_id: int, session_id: str, notice: str | None = None) -> bool:
        """Close terminal session when agent PTY exits or agent disconnects."""
        bridge = self.get_session(session_id)
        if not bridge or bridge.server_id != server_id:
            return False
        banner = notice or "\r\n\x1b[90m[Shell session terminated]\x1b[0m\r\n"
        if bridge.browser_ws:
            try:
                await bridge.browser_ws.send_text(json.dumps({"type": "stdout", "data": banner}))
                await bridge.browser_ws.close()
            except Exception:
                logger.debug("Failed to close terminated terminal websocket", exc_info=True)
        await self.close_session(session_id)
        return True

    async def handle_agent_disconnect(self, server_id: int) -> int:
        """Notify and close active terminal sessions when agent control WS drops."""
        target_ids = [
            sid_key for sid_key, br in list(self._sessions.items()) if br.server_id == server_id and not br.closed
        ]
        closed_count = 0
        for sess_id in target_ids:
            if await self.handle_agent_close(
                server_id,
                sess_id,
                notice="\r\n\x1b[33;1m[AGENT DISCONNECTED] Control WebSocket connection lost.\x1b[0m\r\n",
            ):
                closed_count += 1
        return closed_count

    async def close_session_by_server(self, server_id: int, user_id: int | None = None):
        async with self._get_lock():
            if user_id is not None:
                targets = [self._server_to_session.pop((user_id, server_id), None)]
            else:
                keys = [k for k in self._server_to_session if k[1] == server_id]
                targets = [self._server_to_session.pop(k, None) for k in keys]
            for sess_id in targets:
                if not sess_id:
                    continue
                bridge = self._sessions.pop(sess_id, None)
                if bridge:
                    bridge.closed = True
                    from services.agent_control_hub import agent_control_hub

                    agent_control_hub.send_frame(server_id, {"type": "term_close", "session_id": sess_id})
                    if bridge.browser_ws:
                        try:
                            await bridge.browser_ws.send_text(
                                json.dumps({
                                    "type": "stdout",
                                    "data": "\r\n\x1b[33;1m[TERMINAL LOCKED] Operator locked this terminal session.\x1b[0m\r\n",
                                })
                            )
                            await bridge.browser_ws.close(code=4403, reason="Terminal locked by operator")
                        except Exception:
                            logger.debug("Failed to close locked terminal websocket", exc_info=True)


term_dispatcher = TerminalBridgeDispatcher()


def get_user_from_token(token: str, db: Session) -> User | None:
    if not token:
        return None
    try:
        payload = jwt.decode(token, settings.effective_secret_key, algorithms=["HS256"])
        username = payload.get("sub")
        jti = payload.get("jti")
        if not username or not jti:
            return None
        user = db.query(User).filter(User.username == username, User.is_active == 1).first()
        if not user:
            return None
        from models.user import AppSession
        session = db.query(AppSession).filter(
            AppSession.sid == jti,
            AppSession.user_id == user.id,
            AppSession.expires_at >= utcnow(),
        ).first()
        return user if session else None
    except Exception:
        logger.debug("WebSocket token validation failed", exc_info=True)
        return None


def get_terminal_status_payload(db: Session, user: User, sid: int) -> dict:
    if not user.can_access_server(sid):
        raise HTTPException(status_code=403, detail="Access denied")
    server = db.query(Server).filter(Server.id == sid, Server.is_active == 1).first()
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")
    if not is_agent_online(server.last_seen):
        raise HTTPException(status_code=409, detail="Host agent is offline or stale; Web Terminal requires an online agent.")
    remaining = get_terminal_lease_remaining(user.id, sid)
    return {
        "server_id": sid,
        "allow_web_terminal": bool(getattr(server, "allow_web_terminal", 1)),
        "can_terminal": user.has_perm("can_terminal"),
        "is_unlocked": remaining > 0,
        "remaining_seconds": remaining,
        "user_has_totp": bool(user.totp_enabled and user.totp_secret),
    }


def unlock_terminal_entry(db: Session, user: User, sid: int, body: dict) -> dict:
    if not user.has_perm("can_terminal"):
        raise HTTPException(status_code=403, detail="Access denied: You do not have Web Terminal permission")
    if not user.can_access_server(sid):
        raise HTTPException(status_code=403, detail="Access denied")
    server = db.query(Server).filter(Server.id == sid, Server.is_active == 1).first()
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")
    if not is_agent_online(server.last_seen):
        raise HTTPException(status_code=409, detail="Host agent is offline or stale; Web Terminal requires an online agent.")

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
            server_id=sid, username=user.username, action="terminal_unlock_fail",
            target=server.hostname, result="failed",
            meta="Invalid password during terminal unlock challenge", created_at=utcnow(),
        ))
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid account password. Terminal access denied.")

    if user.totp_enabled and user.totp_secret:
        if not totp_code or not security_auth.verify_totp(user.totp_secret, totp_code):
            db.add(AuditLog(
                server_id=sid, username=user.username, action="terminal_unlock_fail",
                target=server.hostname, result="failed",
                meta="Invalid 2FA code during terminal unlock challenge", created_at=utcnow(),
            ))
            db.commit()
            raise HTTPException(status_code=401, detail="Invalid or expired 2FA / TOTP code")

    set_terminal_unlock(user.id, sid, duration_minutes)
    db.add(AuditLog(
        server_id=sid, username=user.username, action="terminal_unlock",
        target=server.hostname, result="success",
        meta=f"Duration: {duration_minutes}m, reason: {reason}" if reason else f"Duration: {duration_minutes}m",
        created_at=utcnow(),
    ))
    db.commit()
    return {"ok": True, "remaining_seconds": duration_minutes * 60, "message": f"Terminal unlocked for {duration_minutes} minutes"}


async def lock_terminal_entry(db: Session, user: User, sid: int) -> dict:
    if user.is_viewer or not (user.is_master_admin or user.has_perm("can_terminal")):
        raise HTTPException(status_code=403, detail="Access denied: Terminal permission is required")
    if not user.can_access_server(sid):
        raise HTTPException(status_code=403, detail="Access denied")
    revoke_terminal_unlock(user.id, sid)
    await term_dispatcher.close_session_by_server(sid, user_id=user.id)
    server = db.query(Server).filter(Server.id == sid, Server.is_active == 1).first()
    hostname = server.hostname if server else f"sid={sid}"
    db.add(AuditLog(
        server_id=sid, username=user.username, action="terminal_lock",
        target=hostname, result="success", meta="Terminal session locked by operator",
        created_at=utcnow(),
    ))
    db.commit()
    return {"ok": True, "message": "Terminal locked successfully"}


def authorize_ws_terminal_session(db: Session, token: str, sid: int) -> tuple[dict | None, str | None, int]:
    """Validate token, RBAC, host availability, and terminal lease; return session meta or error banner + close code."""
    user = get_user_from_token(token, db)
    if not user:
        return None, "\r\n\x1b[31;1m[ACCESS DENIED] Valid authentication token is required to access Web Terminal.\x1b[0m\r\n", 4401
    if not user.can_access_server(sid):
        return None, "\r\n\x1b[31;1m[ACCESS DENIED] You do not have permission to access terminal on this host.\x1b[0m\r\n", 4403
    if not user.has_perm("can_terminal"):
        return None, "\r\n\x1b[31;1m[ACCESS DENIED] Web Terminal permission (can_terminal) is not enabled for your account.\x1b[0m\r\n", 4403

    server = db.query(Server).filter(Server.id == sid, Server.is_active == 1).first()
    if not server:
        return None, "\r\n\x1b[31;1m[HOST NOT FOUND] Invalid host ID or server is inactive.\x1b[0m\r\n", 4404
    if getattr(server, "allow_web_terminal", 1) == 0:
        return None, "\r\n\x1b[31;1m[ACCESS DENIED] Web Terminal is disabled for this server in system configuration.\x1b[0m\r\n", 4403
    if not is_agent_online(server.last_seen):
        return None, "\r\n\x1b[31;1m[AGENT OFFLINE] Host agent is offline or stale. Web Terminal cannot connect.\x1b[0m\r\n", 4409
    if not is_terminal_unlocked(user.id, sid):
        return None, "\r\n\x1b[31;1m[TERMINAL LOCKED] Step-up authentication is required to access terminal.\x1b[0m\r\n", 4403

    server_hostname = str(server.hostname)
    server_ip = str(server.ip_address or "127.0.0.1")
    username = str(user.username)
    db.add(AuditLog(
        server_id=sid, username=username, action="terminal_connect",
        target=f"{server_hostname}:{server_ip}", result="success",
        meta=f"Operator {username} initiated Web Terminal session", created_at=utcnow(),
    ))
    db.commit()
    return {"user_id": int(user.id), "username": username, "hostname": server_hostname, "ip": server_ip}, None, 0


def record_terminal_disconnect(db: Session, sid: int, meta: dict, session_id: str) -> None:
    db.add(AuditLog(
        server_id=sid, username=meta["username"], action="terminal_disconnect",
        target=f"{meta['hostname']}:{meta['ip']}", result="closed",
        meta=f"Web Terminal PTY session {session_id} detached", created_at=utcnow(),
    ))
    db.commit()
