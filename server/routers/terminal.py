"""Transport-only WebSocket & HTTP router for xterm.js Web Terminal and agent PTY RPC."""

import asyncio
import json
import logging
import time
from datetime import datetime
from fastapi import APIRouter, Body, Depends, Header, HTTPException, Query, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session
from core.database import SessionLocal, get_db
from core.security import _get_cached_server_id, is_terminal_unlocked
from models.user import User
from routers.auth import get_current_user
from services.terminal_bridge_service import (
    DA_QUERY_PATTERN,
    DA_RESP_PATTERN,
    authorize_ws_terminal_session,
    get_terminal_status_payload,
    lock_terminal_entry,
    record_terminal_disconnect,
    term_dispatcher,
    unlock_terminal_entry,
)

logger = logging.getLogger("pantau.terminal")
router = APIRouter(tags=["Terminal"])


@router.get("/api/servers/{sid}/terminal/status")
def api_terminal_status(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return get_terminal_status_payload(db, user, sid)


@router.post("/api/servers/{sid}/terminal/unlock")
def api_terminal_unlock(sid: int, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return unlock_terminal_entry(db, user, sid, body)


@router.post("/api/servers/{sid}/terminal/lock")
async def api_terminal_lock(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return await lock_terminal_entry(db, user, sid)


def _is_ws_origin_allowed(websocket: WebSocket) -> bool:
    origin = (websocket.headers.get("origin") or "").strip()
    if not origin:
        return True
    from urllib.parse import urlparse
    parsed = urlparse(origin)
    origin_netloc = (parsed.netloc or "").lower()
    if not origin_netloc:
        return False
    from config import settings
    if settings.allowed_origins_list and origin.rstrip("/") in [o.rstrip("/") for o in settings.allowed_origins_list]:
        return True
    req_host = (websocket.headers.get("x-forwarded-host") or websocket.headers.get("host") or "").split(",")[0].strip().lower()
    return bool(req_host and origin_netloc == req_host)


@router.websocket("/ws/servers/{sid}/terminal")
async def websocket_terminal(websocket: WebSocket, sid: int, token: str = Query(default=""), cwd: str = Query(default="")):
    if not _is_ws_origin_allowed(websocket):
        await websocket.close(code=4403)
        return
    await websocket.accept()
    ws_token = websocket.cookies.get("pantau_session") or token
    db = SessionLocal()
    try:
        meta, err_banner, err_code = authorize_ws_terminal_session(db, ws_token, sid)
    finally:
        db.close()

    if err_banner or not meta:
        await websocket.send_text(json.dumps({"type": "stdout", "data": err_banner}))
        await websocket.close(code=err_code)
        return

    bridge, is_reconnected = await term_dispatcher.open_or_attach_session(sid, meta["user_id"], websocket)
    if not is_reconnected:
        welcome = (
            f"\r\n\x1b[1;36mPANTAU WEB TERMINAL\x1b[0m\r\n"
            f"\x1b[32m● CONNECTED:\x1b[0m \x1b[1m{meta['hostname']}\x1b[0m ({meta['ip']})\r\n"
            f"\x1b[90mSession started at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Interactive Agent PTY Ready.\x1b[0m\r\n\r\n"
        )
        await websocket.send_text(json.dumps({"type": "stdout", "data": welcome}))
    else:
        buf = bridge.get_buffered_output()
        if buf:
            try:
                await websocket.send_text(json.dumps({"type": "stdout", "data": buf}))
            except Exception:
                logger.debug("Failed to flush buffered terminal output", exc_info=True)

    try:
        while not bridge.closed:
            if not is_terminal_unlocked(meta["user_id"], sid):
                try:
                    await websocket.send_text(json.dumps({
                        "type": "stdout",
                        "data": "\r\n\x1b[31;1m[SESSION EXPIRED] Terminal authorization lease has expired. Session closed for security.\x1b[0m\r\n",
                    }))
                    await websocket.close(code=4403, reason="Terminal lease expired")
                except Exception:
                    logger.debug("Failed to close expired terminal lease websocket", exc_info=True)
                break

            raw = await websocket.receive_text()
            bridge.last_active = time.time()
            try:
                msg = json.loads(raw)
            except Exception:
                msg = {"type": "input", "data": raw}

            if msg.get("type") == "close":
                await term_dispatcher.close_session(bridge.session_id)
                break

            if msg.get("type") == "input" and isinstance(msg.get("data", ""), str):
                cleaned = DA_RESP_PATTERN.sub("", msg["data"])
                if not cleaned:
                    continue
                msg["data"] = cleaned

            await bridge.stdin_queue.put(msg)
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.warning("[WS TERM] Session %s error: %s", bridge.session_id, exc)
    finally:
        async with term_dispatcher._get_lock():
            if bridge.browser_ws == websocket:
                bridge.browser_ws = None
                bridge.detached = True
                bridge.detached_at = time.time()

        db = SessionLocal()
        try:
            record_terminal_disconnect(db, sid, meta, bridge.session_id)
        finally:
            db.close()


async def _require_agent_bridge(session_id: str, x_api_key: str):
    server_id = await asyncio.to_thread(_get_cached_server_id, x_api_key)
    if not server_id:
        raise HTTPException(status_code=401, detail="Invalid API key")
    bridge = term_dispatcher.get_session(session_id)
    if not bridge or bridge.closed:
        raise HTTPException(status_code=410, detail="Terminal session has been closed")
    if bridge.server_id != server_id:
        raise HTTPException(status_code=403, detail="Access denied: Terminal session belongs to another host")
    return bridge


@router.get("/api/agent/terminal-requests")
async def api_agent_terminal_requests(x_api_key: str = Header(alias="X-Api-Key"), wait: bool = Query(default=True)):
    server_id = await asyncio.to_thread(_get_cached_server_id, x_api_key)
    if not server_id:
        raise HTTPException(status_code=401, detail="Invalid API key")
    sess_id = await term_dispatcher.pop_pending_open(server_id)
    if sess_id or not wait:
        return {"session_id": sess_id}
    event = await term_dispatcher.get_or_create_event(server_id)
    try:
        await asyncio.wait_for(event.wait(), timeout=15.0)
    except asyncio.TimeoutError:
        pass
    return {"session_id": await term_dispatcher.pop_pending_open(server_id)}


@router.get("/api/agent/terminal/{session_id}/stdin")
async def api_agent_terminal_stdin(session_id: str, x_api_key: str = Header(alias="X-Api-Key")):
    bridge = await _require_agent_bridge(session_id, x_api_key)
    try:
        while True:
            msg = await asyncio.wait_for(bridge.stdin_queue.get(), timeout=15.0)
            if msg.get("type") == "close":
                await term_dispatcher.close_session(bridge.session_id)
                break
            if msg.get("type") == "input" and isinstance(msg.get("data", ""), str):
                cleaned = DA_RESP_PATTERN.sub("", msg["data"])
                if not cleaned:
                    continue
                msg["data"] = cleaned
            return msg
    except asyncio.TimeoutError:
        return {"type": "ping"}


@router.post("/api/agent/terminal/{session_id}/stdout")
async def api_agent_terminal_stdout(session_id: str, body: dict = Body(...), x_api_key: str = Header(alias="X-Api-Key")):
    bridge = await _require_agent_bridge(session_id, x_api_key)
    chunk = body.get("chunk", "")
    busy = body.get("busy", None)
    if chunk or busy is not None:
        clean_chunk = DA_QUERY_PATTERN.sub("", chunk) if chunk else ""
        if clean_chunk:
            bridge.append_output(clean_chunk)
            bridge.last_active = time.time()
        if bridge.browser_ws:
            payload = {"type": "stdout", "data": clean_chunk}
            if busy is not None:
                payload["busy"] = bool(busy)
            try:
                await bridge.browser_ws.send_text(json.dumps(payload))
            except Exception:
                bridge.browser_ws = None
                bridge.detached = True
                bridge.detached_at = time.time()
    return {"ok": True}


@router.post("/api/agent/terminal/{session_id}/close")
async def api_agent_terminal_close(session_id: str, x_api_key: str = Header(alias="X-Api-Key")):
    server_id = await asyncio.to_thread(_get_cached_server_id, x_api_key)
    if not server_id:
        raise HTTPException(status_code=401, detail="Invalid API key")
    bridge = term_dispatcher.get_session(session_id)
    if bridge:
        if bridge.server_id != server_id:
            raise HTTPException(status_code=403, detail="Access denied: Terminal session belongs to another host")
        if bridge.browser_ws:
            try:
                await bridge.browser_ws.send_text(json.dumps({"type": "stdout", "data": "\r\n\x1b[90m[Shell session terminated]\x1b[0m\r\n"}))
                await bridge.browser_ws.close()
            except Exception:
                logger.debug("Failed to close terminated terminal websocket", exc_info=True)
        await term_dispatcher.close_session(session_id)
    return {"ok": True}
