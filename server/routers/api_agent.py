"""Transport-only API router for agent telemetry, command polling, file RPC, and log/APT task requests."""

import asyncio
from fastapi import APIRouter, Body, Depends, Header, HTTPException, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session
from core.database import get_db
from core.security import _get_cached_server_id
from core.utils import hash_api_key
from models.server import Server
from models.user import User
from routers.auth import get_current_user
from services.agent_dispatch_service import (
    append_log_progress_entry,
    create_log_request_entry,
    get_active_apt_task_payload,
    get_latest_agent_meta,
    get_pending_commands_payload,
    get_pending_logs_payload,
    poll_log_request_payload,
    pop_log_input_payload,
    save_command_result_entry,
    save_log_result_entry,
    send_log_input_entry,
    update_command_status_entry,
    update_log_status_entry,
)
from services.file_manager_service import file_dispatcher
from services.telemetry_service import process_telemetry_report

router = APIRouter(tags=["Agent API"])

# Backward-compatible alias for services.server_actions_service
_get_latest_agent_meta = get_latest_agent_meta


def get_server_by_agent_key(x_api_key: str = Header(alias="X-Api-Key"), db: Session = Depends(get_db)) -> Server:
    if not x_api_key:
        raise HTTPException(status_code=401, detail="Header X-Api-Key is missing")
    hashed = hash_api_key(x_api_key)
    server = db.query(Server).filter(Server.is_active == 1, Server.api_key == hashed).first()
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


@router.get("/api/agent/latest-code")
def api_agent_latest_code(server: Server = Depends(get_server_by_agent_key)):
    _, _, code = get_latest_agent_meta()
    if not code:
        raise HTTPException(status_code=404, detail="Agent source not found")
    return PlainTextResponse(content=code, media_type="text/x-python")


@router.get("/api/commands")
def api_commands_pending(server: Server = Depends(get_server_by_agent_key), db: Session = Depends(get_db)):
    return get_pending_commands_payload(db, server)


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
    return {"ok": file_dispatcher.resolve(req_id, body)}


@router.post("/api/logs/request")
def api_logs_request_create(body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return create_log_request_entry(db, user, body)


@router.get("/api/servers/{sid}/apt/active")
def api_server_apt_active(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return get_active_apt_task_payload(db, user, sid)


@router.get("/api/logs/request/{rid}")
def api_logs_request_poll(rid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return poll_log_request_payload(db, user, rid)
