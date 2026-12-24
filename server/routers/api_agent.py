"""Transport-only API router for agent telemetry, command polling, file RPC, and log/APT task requests."""

import asyncio
import json
import logging
import time
from fastapi import APIRouter, Body, Depends, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, PlainTextResponse
from sqlalchemy.orm import Session
from core.database import get_db
from core.security import _get_cached_server_id
from models.server import Server
from models.user import User
from routers.auth import get_current_user
from services.agent_dispatch_service import (
    append_log_progress_entry,
    create_log_request_entry,
    get_active_apt_task_payload,
    get_go_agent_binary_meta,
    get_pending_commands_payload,
    get_pending_logs_payload,
    poll_log_request_payload,
    pop_log_input_payload,
    render_go_install_script,
    save_command_result_entry,
    save_log_result_entry,
    send_log_input_entry,
    update_command_status_entry,
    update_log_status_entry,
)
from services.agent_control_hub import agent_control_hub
from services.file_manager_service import file_dispatcher
from services.terminal_bridge_service import term_dispatcher
from services.telemetry_service import get_active_server_by_key, process_telemetry_report

logger = logging.getLogger("pantau.api_agent")
router = APIRouter(tags=["Agent API"])


def get_server_by_agent_key(x_api_key: str = Header(alias="X-Api-Key"), db: Session = Depends(get_db)) -> Server:
    if not x_api_key:
        raise HTTPException(status_code=401, detail="Header X-Api-Key is missing")
    server = get_active_server_by_key(db, x_api_key)
    if not server:
        raise HTTPException(status_code=401, detail="Invalid API Key")
    return server


@router.post("/api/report")
def agent_report(request: Request, body: dict = Body(...), x_api_key: str = Header(alias="X-Api-Key"), db: Session = Depends(get_db)):
    client_host = request.client.host if request.client else "127.0.0.1"
    if not body.get("ip_address") or body.get("ip_address") == "127.0.0.1":
        body["ip_address"] = client_host
    res = process_telemetry_report(db, x_api_key, body)
    if not res.get("ok"):
        raise HTTPException(status_code=401, detail=res.get("error"))
    return {"ok": True}


@router.get("/install")
def api_agent_install_script(request: Request):
    import re
    raw_proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "http").split(",")[0].strip().lower()
    proto = raw_proto if raw_proto in ("http", "https") else "http"
    raw_host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc or "").split(",")[0].strip()
    if not raw_host or not re.fullmatch(r"[A-Za-z0-9.\-:\[\]]{1,255}", raw_host):
        raise HTTPException(status_code=400, detail="Invalid Host header for install script")
    server_url = f"{proto}://{raw_host}".rstrip("/")
    return PlainTextResponse(content=render_go_install_script(server_url), media_type="text/x-shellscript")


@router.get("/api/agent/binary")
def api_agent_binary(arch: str = "amd64"):
    bin_path, ver, sha = get_go_agent_binary_meta(arch)
    if not bin_path:
        raise HTTPException(status_code=404, detail=f"Agent binary not found for arch={arch}")
    return FileResponse(
        path=bin_path,
        media_type="application/octet-stream",
        filename="pantau-agent",
        headers={"X-Agent-Version": ver, "X-Agent-SHA256": sha},
    )


@router.get("/api/agent/binary/sha256")
def api_agent_binary_sha256(arch: str = "amd64"):
    bin_path, _, sha = get_go_agent_binary_meta(arch)
    if not bin_path or not sha:
        raise HTTPException(status_code=404, detail=f"Agent binary not found for arch={arch}")
    return PlainTextResponse(content=f"{sha}  pantau-agent\n")


@router.get("/api/commands")
def api_commands_pending(
    request: Request,
    server: Server = Depends(get_server_by_agent_key),
    db: Session = Depends(get_db),
):
    is_go = (request.headers.get("x-agent-runtime") or "").strip().lower() == "go"
    return get_pending_commands_payload(db, server, is_go_agent=is_go)


@router.post("/api/commands/{cmd_id}/status")
def api_command_status(cmd_id: int, body: dict = Body(...), server: Server = Depends(get_server_by_agent_key), db: Session = Depends(get_db)):
    return update_command_status_entry(db, server, cmd_id, body.get("status", "executing"))


@router.post("/api/commands/{cmd_id}/result")
def api_command_result(cmd_id: int, body: dict = Body(...), server: Server = Depends(get_server_by_agent_key), db: Session = Depends(get_db)):
    return save_command_result_entry(db, server, cmd_id, body)


@router.get("/api/logs/pending")
def api_logs_pending(server: Server = Depends(get_server_by_agent_key), db: Session = Depends(get_db)):
    return get_pending_logs_payload(db, server)


@router.post("/api/logs/{req_id}/status")
def api_log_status(req_id: int, body: dict = Body(...), server: Server = Depends(get_server_by_agent_key), db: Session = Depends(get_db)):
    return update_log_status_entry(db, server, req_id, body.get("status", "executing"))


@router.post("/api/logs/{req_id}/progress")
def api_log_progress(req_id: int, body: dict = Body(default={}), server: Server = Depends(get_server_by_agent_key), db: Session = Depends(get_db)):
    return append_log_progress_entry(db, server, req_id, body)


@router.post("/api/logs/{req_id}/input")
def api_log_input_send(req_id: int, body: dict = Body(default={}), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return send_log_input_entry(db, user, req_id, body)


@router.get("/api/logs/{req_id}/input")
def api_log_input(req_id: int, server: Server = Depends(get_server_by_agent_key), db: Session = Depends(get_db)):
    return pop_log_input_payload(db, server, req_id)


@router.post("/api/logs/{req_id}/result")
def api_log_result(req_id: int, body: dict = Body(...), server: Server = Depends(get_server_by_agent_key), db: Session = Depends(get_db)):
    return save_log_result_entry(db, server, req_id, body)


@router.get("/api/agent/file-requests")
async def api_agent_file_requests(x_api_key: str = Header(alias="X-Api-Key")):
    server_id = await asyncio.to_thread(_get_cached_server_id, x_api_key)
    if not server_id:
        raise HTTPException(status_code=401, detail="Invalid API key")

    reqs = await file_dispatcher.pop_pending(server_id)
    if reqs:
        return {"requests": reqs}

    event = await file_dispatcher.get_or_create_event(server_id)
    try:
        await asyncio.wait_for(event.wait(), timeout=15.0)
    except asyncio.TimeoutError:
        pass

    return {"requests": await file_dispatcher.pop_pending(server_id)}


@router.post("/api/agent/file-requests/{req_id}/result")
def api_agent_file_result(req_id: str, body: dict = Body(...), server: Server = Depends(get_server_by_agent_key)):
    return {"ok": file_dispatcher.resolve(req_id, body, server_id=server.id)}


@router.post("/api/logs/request")
def api_logs_request_create(body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return create_log_request_entry(db, user, body)


@router.get("/api/servers/{sid}/apt/active")
def api_server_apt_active(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return get_active_apt_task_payload(db, user, sid)


@router.get("/api/logs/request/{rid}")
def api_logs_request_poll(rid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return poll_log_request_payload(db, user, rid)


async def _agent_ws_writer(websocket: WebSocket, conn) -> None:
    """Drain outbound control frames and emit periodic ping heartbeats."""
    try:
        while not conn.closed:
            try:
                frame = await asyncio.wait_for(conn.send_queue.get(), timeout=20.0)
            except asyncio.TimeoutError:
                frame = {"type": "ping", "ts": time.time()}
            await websocket.send_text(json.dumps(frame))
    except (WebSocketDisconnect, asyncio.CancelledError):
        return


async def _agent_ws_reader(websocket: WebSocket, server_id: int, conn) -> None:
    """Receive multiplexed control responses and PTY output frames from agent."""
    try:
        while not conn.closed:
            raw = await websocket.receive_text()
            try:
                frame = json.loads(raw)
            except Exception:
                logger.warning("[AGENT WS] Malformed JSON frame from server_id=%s", server_id)
                continue
            if not isinstance(frame, dict):
                continue

            ftype = frame.get("type")
            if ftype == "ping":
                conn.enqueue({"type": "pong", "ts": frame.get("ts")})
            elif ftype == "pong":
                conn.last_pong = time.time()
            elif ftype == "file_res":
                req_id = str(frame.get("id") or "")
                result = frame.get("result")
                if req_id and isinstance(result, dict):
                    file_dispatcher.resolve(req_id, result, server_id=server_id)
            elif ftype == "term_stdout":
                sess_id = str(frame.get("session_id") or "")
                if sess_id:
                    await term_dispatcher.handle_agent_stdout(
                        server_id,
                        sess_id,
                        chunk=str(frame.get("chunk") or ""),
                        busy=frame.get("busy", None),
                    )
            elif ftype == "term_closed":
                sess_id = str(frame.get("session_id") or "")
                if sess_id:
                    await term_dispatcher.handle_agent_close(server_id, sess_id)
    except (WebSocketDisconnect, asyncio.CancelledError):
        return


@router.websocket("/api/agent/control/ws")
async def api_agent_control_ws(websocket: WebSocket):
    """Persistent multiplexed WebSocket control tunnel for Go Agent File Manager and Terminal PTY."""
    api_key = (websocket.headers.get("x-api-key") or "").strip()
    server_id = await asyncio.to_thread(_get_cached_server_id, api_key) if api_key else None
    if not server_id:
        await websocket.close(code=4401, reason="Invalid API key")
        return

    await websocket.accept()
    conn = await agent_control_hub.register(server_id, websocket)
    writer_task = asyncio.create_task(_agent_ws_writer(websocket, conn))
    reader_task = asyncio.create_task(_agent_ws_reader(websocket, server_id, conn))
    try:
        done, pending = await asyncio.wait(
            {writer_task, reader_task},
            return_when=asyncio.FIRST_COMPLETED,
        )
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        for task in done:
            exc = task.exception()
            if exc and not isinstance(exc, (WebSocketDisconnect, asyncio.CancelledError)):
                logger.debug("[AGENT WS] Control tunnel closed for server_id=%s: %s", server_id, exc)
    except asyncio.CancelledError:
        pass
    finally:
        for task in (writer_task, reader_task):
            if not task.done():
                task.cancel()
        await asyncio.gather(writer_task, reader_task, return_exceptions=True)
        removed = await agent_control_hub.unregister(server_id, conn)
        if removed:
            file_dispatcher.fail_server_waiters(server_id, "Remote agent control connection disconnected.")
            await term_dispatcher.handle_agent_disconnect(server_id)
