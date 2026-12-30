"""Transport-only API router for monitored server inventory, workspace inspection, and actions."""

from fastapi import APIRouter, Body, Depends, HTTPException, status
from sqlalchemy.orm import Session
from core.database import get_db
from models.server import Server
from models.user import User
from routers.auth import get_current_user
from services.server_actions_service import (
    dispatch_server_action_entry,
    get_server_action_history_payload,
    get_server_problems_payload,
)
from services.server_fim_service import (
    ack_all_fim_events_entry,
    ack_fim_event_entry,
    get_server_fim_payload,
    unack_fim_event_entry,
)
from services.server_inventory_service import (
    create_server_entry,
    delete_server_entry,
    get_server_detail_payload,
    list_servers_payload,
    regenerate_server_key_entry,
    toggle_server_maintenance_entry,
    update_server_entry,
    get_server_note_entry,
    update_server_note_entry,
)
from services.server_provisioning_service import (
    inject_server_key_entry,
    test_server_connection_payload,
)
from services.server_workspace_inspect_service import (
    add_monitored_service_entry,
    clean_stale_monitored_services,
    delete_monitored_service_entry,
    get_monitored_service_history_payload,
    get_server_accounts_payload,
    get_server_cron_payload,
    get_server_firewall_payload,
    get_server_logs_payload,
    get_server_packages_payload,
    get_server_ports_payload,
    get_server_security_scan_payload,
    toggle_posture_ignore_entry,
    toggle_webshell_ignore_entry,
    get_server_processes_payload,
    get_server_ssl_payload,
    ignore_monitored_service_entry,
    unignore_monitored_service_entry,
)
from services.workspace_service import get_server_perf_history_payload, get_server_services_payload
from schemas.ai_advisor import AiLogAnalyzeRequest
from services.ai_advisor_service import analyze_host_health, analyze_host_logs, get_host_health_ai_status

router = APIRouter(prefix="/api/servers", tags=["Servers"])


def check_server_access(user: User, sid: int) -> None:
    """Validate operator scope authorization for the target server."""
    if not user.can_access_server(sid):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You do not have permission for this server.",
        )


def _require_server_manage(user: User, detail: str) -> None:
    if not (user.is_master_admin or user.has_perm("can_manage_servers") or user.has_perm("can_server_control")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


def _require_services_write(user: User) -> None:
    if user.is_viewer or not (user.is_master_admin or user.has_perm("can_services")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Service Control permission (can_services) is required")


@router.get("")
def list_servers(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return list_servers_payload(db, user)


@router.get("/{sid}")
def get_server_detail(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    payload = get_server_detail_payload(db, sid)
    if not payload:
        raise HTTPException(status_code=404, detail="Server not found")
    return payload


@router.get("/{sid}/services")
def get_server_services(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    if not (user.is_master_admin or user.is_viewer or user.has_perm("can_services")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Service Control permission (can_services) is required")
    return get_server_services_payload(db, sid, user)


@router.post("/{sid}/services/add")
def add_monitored_service(sid: int, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    _require_services_write(user)
    return add_monitored_service_entry(db, sid, body, user.username)


@router.post("/{sid}/services/clean-stale")
def clean_stale_services(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    _require_services_write(user)
    return clean_stale_monitored_services(db, sid, user.username)


@router.get("/{sid}/commands/{cmd_id}")
def get_command_status(sid: int, cmd_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    from models.command import Command
    cmd = db.query(Command).filter(Command.id == cmd_id, Command.server_id == sid).first()
    if not cmd:
        raise HTTPException(status_code=404, detail="Command not found")
    return {
        "ok": True,
        "id": cmd.id,
        "action": cmd.action,
        "status": cmd.status,
        "result": cmd.result,
        "executed_at": cmd.executed_at.isoformat() if cmd.executed_at else None,
    }


@router.delete("/{sid}/services/{svc_id}")
def delete_monitored_service(sid: int, svc_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    _require_services_write(user)
    return delete_monitored_service_entry(db, sid, svc_id, user.username)


@router.post("/{sid}/services/{svc_id}/ignore")
def ignore_monitored_service(sid: int, svc_id: int, body: dict = Body(default={}), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    _require_services_write(user)
    return ignore_monitored_service_entry(db, sid, svc_id, body, user.username)


@router.post("/{sid}/services/{svc_id}/unignore")
def unignore_monitored_service(sid: int, svc_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    _require_services_write(user)
    return unignore_monitored_service_entry(db, sid, svc_id, user.username)


@router.get("/{sid}/services/{svc_id}/history")
def get_monitored_service_history(sid: int, svc_id: int, range: str = "24h", user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    if not (user.is_master_admin or user.is_viewer or user.has_perm("can_services")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Service Control permission (can_services) is required")
    return get_monitored_service_history_payload(db, sid, svc_id, range)


@router.get("/{sid}/processes")
def get_server_processes(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    if not (user.is_master_admin or user.has_perm("can_processes")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Process Manager permission (can_processes) is required")
    return get_server_processes_payload(db, sid)


@router.get("/{sid}/ports")
def get_server_ports(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    if not (user.is_master_admin or user.is_viewer or user.has_perm("can_services") or user.has_perm("can_processes") or user.has_perm("can_firewall")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Services, Processes, or Firewall permission is required")
    return get_server_ports_payload(db, sid)


@router.get("/{sid}/accounts")
def get_server_accounts(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    if not (user.is_master_admin or user.is_viewer or user.has_perm("can_users_sys")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: System Users permission (can_users_sys) is required")
    return get_server_accounts_payload(db, sid)


@router.get("/{sid}/firewall")
def get_server_firewall(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    if not (user.is_master_admin or user.has_perm("can_firewall")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Firewall Control permission (can_firewall) is required")
    return get_server_firewall_payload(db, sid)


@router.get("/{sid}/cron")
def get_server_cron(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    if not (user.is_master_admin or user.is_viewer or user.has_perm("can_cron")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Cron Jobs permission (can_cron) is required")
    return get_server_cron_payload(db, sid)


@router.get("/{sid}/problems")
def get_server_problems(sid: int, include_resolved: bool = True, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    return get_server_problems_payload(db, sid, user, include_resolved)


@router.get("/{sid}/actions")
def get_server_action_history(sid: int, limit: int = 100, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    return get_server_action_history_payload(db, sid, user, limit)


@router.post("/{sid}/actions")
def dispatch_server_action(sid: int, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    return dispatch_server_action_entry(db, sid, body, user)


@router.post("/{sid}/terminal/exec")
def execute_terminal_command(sid: int):
    raise HTTPException(status_code=410, detail="Localhost terminal/exec is disabled. Use the WebSocket remote agent terminal.")


@router.post("/{sid}/maintenance")
def toggle_server_maintenance(sid: int, body: dict = Body(default={}), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    _require_server_manage(user, "Access denied: Manage Servers permission is required")
    res = toggle_server_maintenance_entry(db, sid, body, user.username)
    if not res:
        raise HTTPException(status_code=404, detail="Server not found")
    return res


@router.get("/{sid}/packages")
def get_server_packages(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    if not (user.is_master_admin or user.is_viewer or user.has_perm("can_apt")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Package Manager permission (can_apt) is required")
    return get_server_packages_payload(db, sid)


@router.get("/{sid}/ssl")
def get_server_ssl(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    if not (user.is_master_admin or user.is_viewer or user.has_perm("can_ssl")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: SSL Certificates permission (can_ssl) is required")
    return get_server_ssl_payload(db, sid)


@router.get("/{sid}/logs")
def get_server_logs(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    if not (user.is_master_admin or user.has_perm("can_audit") or user.has_perm("can_services")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Logs audit permission is required")
    return get_server_logs_payload(db, sid)


@router.get("/{sid}/fim")
def get_server_fim(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    if not (user.is_master_admin or user.is_viewer or user.has_perm("can_audit")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Security/FIM audit permission is required")
    return get_server_fim_payload(db, sid, user)


@router.get("/{sid}/security-scan")
def get_server_security_scan(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    if not (user.is_master_admin or user.is_viewer or user.has_perm("can_audit")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Security audit permission is required")
    return get_server_security_scan_payload(db, sid)


@router.post("/{sid}/security-scan/ignore")
def toggle_security_posture_ignore(sid: int, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    if user.is_viewer or not (user.is_master_admin or user.has_perm("can_audit")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Security audit permission is required")
    return toggle_posture_ignore_entry(
        db,
        sid,
        str(body.get("check_id") or ""),
        bool(body.get("ignore", True)),
        user.username,
    )


@router.post("/{sid}/security-scan/webshell-ignore")
def toggle_security_webshell_ignore(sid: int, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    if user.is_viewer or not (user.is_master_admin or user.has_perm("can_audit")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Security audit permission is required")
    return toggle_webshell_ignore_entry(
        db,
        sid,
        str(body.get("sha256") or ""),
        bool(body.get("ignore", True)),
        user.username,
    )


@router.post("/{sid}/fim/{event_id}/ack")
def acknowledge_fim_event(sid: int, event_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    if user.is_viewer or not (user.is_master_admin or user.has_perm("can_audit")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Security/FIM audit permission is required")
    return ack_fim_event_entry(db, sid, event_id, user.username, with_audit=False)


@router.post("/{sid}/fim/{event_id}/unack")
def unacknowledge_fim_event(sid: int, event_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    if user.is_viewer or not (user.is_master_admin or user.has_perm("can_audit")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Security/FIM audit permission is required")
    return unack_fim_event_entry(db, sid, event_id)


@router.post("/{sid}/fim/ack-all")
def acknowledge_all_fim_events(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    if user.is_viewer or not (user.is_master_admin or user.has_perm("can_audit")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Security/FIM audit permission is required")
    return ack_all_fim_events_entry(db, sid, user.username, with_audit=False)


@router.post("")
def create_server(body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _require_server_manage(user, "Access denied: Server management permission is required")
    if not user.is_master_admin and user.get_allowed_server_ids() is not None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Scoped operators cannot register global servers")
    try:
        return create_server_entry(db, body, user.username)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/{sid}")
def update_server(sid: int, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    _require_server_manage(user, "Access denied: Host Control permission (can_server_control) is required")
    res = update_server_entry(db, sid, body, user.username)
    if not res:
        raise HTTPException(status_code=404, detail="Server not found")
    return res


@router.get("/{sid}/note")
def get_server_note(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    res = get_server_note_entry(db, sid)
    if not res:
        raise HTTPException(status_code=404, detail="Server not found")
    return res


@router.put("/{sid}/note")
def update_server_note(sid: int, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    _require_server_manage(user, "Access denied: Manage Servers permission is required")
    res = update_server_note_entry(db, sid, body.get("notes"), user.username)
    if not res:
        raise HTTPException(status_code=404, detail="Server not found")
    return res


@router.post("/{sid}/test-connection")
def test_server_connection(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    if user.is_viewer or not (user.is_master_admin or user.has_perm("can_manage_servers") or user.has_perm("can_server_control")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Asset management or host control permission is required")
    res = test_server_connection_payload(db, sid)
    if not res:
        raise HTTPException(status_code=404, detail="Server not found")
    return res


@router.post("/{sid}/inject-key")
def inject_server_key(sid: int, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    if not (user.is_master_admin or user.has_perm("can_server_control")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Host Control permission (can_server_control) is required")
    pwd = str(body.get("password") or "")
    if not pwd:
        raise HTTPException(status_code=400, detail="Password is required for key injection")
    from core.security import verify_password
    if not verify_password(pwd, user.password_hash):
        raise HTTPException(status_code=403, detail="Incorrect account password")
    res = inject_server_key_entry(db, sid, user.username)
    if not res:
        raise HTTPException(status_code=404, detail="Server not found")
    return res


@router.delete("/{sid}")
def delete_server(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    if not (user.is_master_admin or user.has_perm("can_server_control")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Host Control permission (can_server_control) is required")
    res = delete_server_entry(db, sid, user.username)
    if not res:
        raise HTTPException(status_code=404, detail="Server not found")
    return res


@router.post("/{sid}/regenerate-key")
def regenerate_server_key(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not user.is_master_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only master-admin can regenerate API keys")
    res = regenerate_server_key_entry(db, sid, user.username)
    if not res:
        raise HTTPException(status_code=404, detail="Server not found")
    return res


@router.post("/{sid}/fim/events/{event_id}/ack")
def ack_fim_event(sid: int, event_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    if user.is_viewer or not (user.is_master_admin or user.has_perm("can_audit")):
        raise HTTPException(status_code=403, detail="Access denied: Audit permission is required to acknowledge FIM events")
    return ack_fim_event_entry(db, sid, event_id, user.username, with_audit=True)


@router.post("/{sid}/fim/events/ack-all")
def ack_all_fim_events(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    if user.is_viewer or not (user.is_master_admin or user.has_perm("can_audit")):
        raise HTTPException(status_code=403, detail="Access denied: Audit permission is required to acknowledge FIM events")
    return ack_all_fim_events_entry(db, sid, user.username, with_audit=True)


@router.get("/{sid}/perf")
def get_server_perf_history(sid: int, range: str = "24h", user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_server_access(user, sid)
    try:
        payload = get_server_perf_history_payload(db, sid, range)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if payload is None:
        raise HTTPException(status_code=404, detail="Server not found")
    return payload


@router.get("/{sid}/ai-health-summary")
def get_ai_host_health_summary(
    sid: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Fetch persisted AI health summary and status for a monitored host (read-only)."""
    check_server_access(user, sid)
    return get_host_health_ai_status(db=db, server_id=sid, user=user)


@router.post("/{sid}/ai-health-summary")
def ai_host_health_summary(
    sid: int,
    force_refresh: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Run read-only AI health summary for a monitored host."""
    check_server_access(user, sid)
    return analyze_host_health(db=db, server_id=sid, user=user, force_refresh=force_refresh)


@router.post("/{sid}/ai-log-analyze")
def ai_host_log_analyze(
    sid: int,
    payload: AiLogAnalyzeRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Analyze a redacted log snippet from a monitored host."""
    check_server_access(user, sid)
    return analyze_host_logs(
        db=db,
        server_id=sid,
        source=payload.source,
        log_text=payload.log_text,
        user=user,
    )
