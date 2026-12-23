"""Transport-only API router for NOC incident queries, MTTR stats, thresholds, and triage."""

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy.orm import Session
from core.database import get_db
from models.user import User
from routers.auth import get_current_user
from services.problem_query_service import (
    acknowledge_problem_entry,
    dismiss_early_warning_entry,
    get_incident_stats_payload,
    get_potential_risks_payload,
    ignore_problem_entry,
    list_problems_payload,
    terminate_ssh_session_entry,
    unacknowledge_problem_entry,
    unignore_problem_entry,
)
from services.auto_fix_service import (
    DEFAULT_AUTO_FIX_POLICY,
    execute_manual_auto_fix,
    get_auto_fix_policy,
    save_auto_fix_policy,
)
from schemas.ai_advisor import AiAdvisorAskRequest
from services.ai_advisor_service import (
    analyze_incident,
    ask_incident_question,
    generate_assets_briefing,
    get_assets_briefing_ai_status,
    get_incident_ai_status,
)
from services.problem_service import DEFAULT_THRESHOLDS, get_global_thresholds

router = APIRouter(prefix="/api/problems", tags=["Problems & Alerts"])


@router.get("")
def list_problems(
    active_only: bool = True,
    server_id: int | None = None,
    group_name: str | None = None,
    severity: str | None = None,
    res_type: str | None = None,
    period: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int = 150,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return list_problems_payload(
        db=db,
        user=user,
        active_only=active_only,
        server_id=server_id,
        group_name=group_name,
        severity=severity,
        res_type=res_type,
        period=period,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
    )


@router.get("/stats")
def get_incident_stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return get_incident_stats_payload(db, user)


@router.get("/risks")
def get_potential_risks(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return get_potential_risks_payload(db, user)


@router.post("/risks/dismiss")
def dismiss_potential_risk(
    body: dict = Body(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.is_viewer:
        raise HTTPException(status_code=403, detail="Access denied: Viewer accounts cannot dismiss early warnings")
    try:
        server_id = int(body.get("server_id"))
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Valid server_id is required")
    return dismiss_early_warning_entry(
        db=db,
        user=user,
        server_id=server_id,
        risk_key=str(body.get("risk_key") or ""),
        hours=int(body.get("hours") or 24),
        reason=body.get("reason"),
    )


@router.get("/thresholds")
def get_thresholds_endpoint(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"ok": True, "thresholds": get_global_thresholds(db), "defaults": DEFAULT_THRESHOLDS}


@router.post("/thresholds")
def update_thresholds_endpoint(body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.is_viewer:
        raise HTTPException(status_code=403, detail="Access denied: Viewer accounts cannot edit thresholds")
    if not (user.is_master_admin or (user.get_allowed_server_ids() is None and user.has_perm("can_manage_servers"))):
        raise HTTPException(status_code=403, detail="Access denied: Global server management permission is required")

    from services.problem_helpers import validate_and_save_thresholds
    merged = validate_and_save_thresholds(db, body, user.username)
    return {"ok": True, "thresholds": merged, "message": "Global incident thresholds updated successfully"}


@router.post("/{pid}/ack")
def acknowledge_problem_action(pid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.is_viewer:
        raise HTTPException(status_code=403, detail="Access denied: Viewer accounts cannot acknowledge incidents")
    return acknowledge_problem_entry(db, user, pid)


@router.post("/{pid}/unack")
def unacknowledge_problem_action(pid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.is_viewer:
        raise HTTPException(status_code=403, detail="Access denied: Viewer accounts cannot unacknowledge incidents")
    return unacknowledge_problem_entry(db, user, pid)


@router.post("/{pid}/ignore")
def ignore_problem_action(pid: int, body: dict = Body(default={}), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.is_viewer:
        raise HTTPException(status_code=403, detail="Access denied: Viewer accounts cannot ignore incidents")
    return ignore_problem_entry(db, user, pid, body)


@router.post("/{pid}/unignore")
def unignore_problem_action(pid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.is_viewer:
        raise HTTPException(status_code=403, detail="Access denied: Viewer accounts cannot unignore incidents")
    return unignore_problem_entry(db, user, pid)


@router.post("/{pid}/terminate-ssh")
def terminate_ssh_session_action(pid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.is_viewer:
        raise HTTPException(status_code=403, detail="Access denied: Viewer accounts cannot terminate sessions")
    return terminate_ssh_session_entry(db, user, pid)


@router.post("/{pid}/approve-ssh")
def approve_ssh_session_action(
    pid: int,
    body: dict = Body(default={}),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from services.trusted_ssh_service import approve_ssh_from_problem

    return approve_ssh_from_problem(db, user, pid, body)


@router.get("/auto-fix-policy")
def get_auto_fix_policy_endpoint(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"ok": True, "policy": get_auto_fix_policy(db), "defaults": DEFAULT_AUTO_FIX_POLICY}


@router.post("/auto-fix-policy")
def update_auto_fix_policy_endpoint(body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.is_viewer:
        raise HTTPException(status_code=403, detail="Access denied: Viewer accounts cannot edit Auto-Fix policy")
    if not (user.is_master_admin or (user.get_allowed_server_ids() is None and user.has_perm("can_manage_servers"))):
        raise HTTPException(status_code=403, detail="Access denied: Global server management permission is required")
    saved = save_auto_fix_policy(db, body, user.username)
    return {"ok": True, "policy": saved, "message": "Global Auto-Fix policy updated successfully"}


@router.post("/{pid}/auto-fix")
def run_manual_auto_fix_action(pid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return execute_manual_auto_fix(db, user, pid)


@router.get("/ai-briefing")
def get_ai_assets_briefing_status(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Fetch persisted AI assets briefing and status for the current user scope (read-only)."""
    return get_assets_briefing_ai_status(db=db, user=user)


@router.post("/ai-briefing")
def ai_assets_briefing_action(
    force_refresh: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generate a read-only AI executive briefing across visible assets and active incidents."""
    return generate_assets_briefing(db=db, user=user, force_refresh=force_refresh)


@router.get("/{pid}/ai-analysis")
def get_problem_ai_analysis_action(
    pid: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Fetch persisted AI analysis and current AI status for an incident (read-only)."""
    return get_incident_ai_status(db=db, problem_id=pid, user=user)


@router.post("/{pid}/ai-analyze")
def ai_analyze_problem_action(
    pid: int,
    force_refresh: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Run read-only AI analysis for an incident."""
    return analyze_incident(db=db, problem_id=pid, user=user, force_refresh=force_refresh)


@router.post("/{pid}/ai-ask")
def ai_ask_problem_action(
    pid: int,
    payload: AiAdvisorAskRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Ask a read-only follow-up question about an incident."""
    return ask_incident_question(db=db, problem_id=pid, question=payload.question, user=user)
