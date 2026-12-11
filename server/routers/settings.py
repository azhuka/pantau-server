"""Router Pengaturan Sistem & Master Control Center Pantau Server.
Menyediakan portal manajemen Master Control untuk Master Administrator:
inspeksi dan optimasi database MySQL (reclaim fragmented storage, ukuran tabel),
telemetri resource host pusat, threshold insiden global (thresholds),
serta manajemen sistem berdensitas tinggi.
"""

from core.time_utils import utcnow
import json
import logging

from fastapi import APIRouter, Body, Depends, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from config import settings
from core.database import get_db
from routers.auth import get_current_user
from models.user import User
from models.misc import SystemSetting, AuditLog
from schemas.ai_advisor import AiAdvisorConfigUpdate
from services.ai_advisor_service import (
    get_ai_advisor_config,
    list_provider_models,
    save_ai_advisor_config,
    test_ai_advisor_connection,
)
from services.problem_helpers import validate_and_save_thresholds
from services.problem_service import (
    DEFAULT_THRESHOLDS,
    get_global_thresholds,
    _RETENTION_LIMITS,
)
from services.system_service import (
    _proc_uptime,
    _proc_cpu,
    _proc_memory,
    _proc_disks,
    get_database_status,
    get_master_control_counts,
)

logger = logging.getLogger("pantau.settings")

router = APIRouter(tags=["Settings & Master Control"])


def record_audit(
    db: Session,
    username: str,
    action: str,
    target: str = None,
    result: str = None,
    server_id: int = None,
) -> None:
    try:
        log = AuditLog(
            username=username,
            action=action,
            target=target,
            result=result,
            server_id=server_id,
        )
        db.add(log)
    except Exception as e:
        logger.warning("Failed to record audit log: %s", e)


# Global thresholds API
@router.get("/api/settings/thresholds")
def api_get_thresholds(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Ambil threshold insiden global saat ini."""
    return {
        "ok": True,
        "thresholds": get_global_thresholds(db),
        "defaults": DEFAULT_THRESHOLDS,
    }


@router.post("/api/settings/thresholds")
def api_update_thresholds(
    request: Request,
    body: dict = Body(default={}),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update global incident alert thresholds."""
    if not (user.is_master_admin or (user.allowed_server_ids is None and user.has_perm("can_manage_servers"))):
        raise HTTPException(
            status_code=403,
            detail="Access denied: Master Admin or Global Operator permission is required to modify global thresholds.",
        )
    merged = validate_and_save_thresholds(db, body, user.username)
    return {"ok": True, "thresholds": merged}


@router.post("/api/settings/thresholds/reset")
def api_reset_thresholds(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Reset global incident thresholds to factory defaults."""
    if not (user.is_master_admin or (user.allowed_server_ids is None and user.has_perm("can_manage_servers"))):
        raise HTTPException(
            status_code=403,
            detail="Access denied: Master Admin or Global Operator permission is required to reset global thresholds.",
        )

    row = db.query(SystemSetting).filter(SystemSetting.key == "thresholds").first()
    if row:
        db.delete(row)
        record_audit(
            db,
            user.username,
            "settings_reset",
            target="Global Incident Thresholds",
            result="success",
        )
        db.commit()

    return {"ok": True, "thresholds": dict(DEFAULT_THRESHOLDS)}


# Master Control Center API
@router.get("/api/master-control/status")
def api_master_control_status(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Real-time database and control host telemetry for Master Control."""
    if not user.is_master_admin:
        raise HTTPException(status_code=403, detail="Access denied: Master Admin only.")
    db_status = get_database_status(db)
    servers_count, users_count = get_master_control_counts(db)

    mem_data = _proc_memory()
    return {
        "ok": True,
        "database": db_status,
        "servers_count": servers_count,
        "users_count": users_count,
        "cpu": _proc_cpu(),
        "memory": mem_data,
        "disks": _proc_disks(),
        "uptime": _proc_uptime(),
        "retention_limits": _RETENTION_LIMITS,
    }


@router.post("/api/master-control/optimize-db")
def api_master_control_optimize_db(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Jalankan perintah SQL OPTIMIZE TABLE untuk defragmentasi dan reklamasi ruang disk."""
    if not user.is_master_admin:
        raise HTTPException(status_code=403, detail="Access denied: Master Admin only.")
    tables_to_optimize = [
        "metrics",
        "sys_snapshots",
        "sys_snapshots_hourly",
        "audit_logs",
        "commands",
        "server_problems",
        "servers",
        "users",
    ]
    results = []
    try:
        for tbl_name in tables_to_optimize:
            try:
                db.execute(text(f"OPTIMIZE TABLE `{tbl_name}`"))
                results.append({"table": tbl_name, "status": "optimized"})
            except Exception as e:
                results.append({"table": tbl_name, "status": f"skipped: {e}"})

        record_audit(
            db,
            user.username,
            "db_optimize",
            target=f"MySQL Database ({settings.DB_NAME})",
            result="success",
        )
        db.commit()
        return {"ok": True, "message": "Database table optimization completed successfully", "details": results}
    except Exception as exc:
        db.rollback()
        logger.error("[Master Control] Database optimization failed: %s", exc)
        raise HTTPException(status_code=500, detail=f"Database optimization failed: {exc}")


# AI Incident Advisor Settings (Master Admin only for full config; status for all authenticated users)
@router.get("/api/settings/ai-advisor/status")
def api_get_ai_advisor_status(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return whether AI Incident Advisor is enabled and ready (no secrets)."""
    cfg = get_ai_advisor_config(db, include_secret=False)
    ready = bool(cfg["enabled"] and (cfg["provider"] == "ollama" or cfg["has_api_key"]))
    return {
        "ok": True,
        "enabled": cfg["enabled"],
        "ready": ready,
        "provider": cfg["provider"],
        "model": cfg["model"],
    }


@router.get("/api/settings/ai-advisor")
def api_get_ai_advisor_config(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get AI Advisor configuration (Master Admin only; API key is masked)."""
    if not user.is_master_admin:
        raise HTTPException(status_code=403, detail="Access denied: Master Admin only.")
    return {"ok": True, "config": get_ai_advisor_config(db, include_secret=False)}


@router.post("/api/settings/ai-advisor")
def api_update_ai_advisor_config(
    payload: AiAdvisorConfigUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Save AI Advisor configuration (Master Admin only)."""
    if not user.is_master_admin:
        raise HTTPException(status_code=403, detail="Access denied: Master Admin only.")
    cfg = save_ai_advisor_config(db, payload, user.username)
    return {"ok": True, "config": cfg}


@router.post("/api/settings/ai-advisor/test")
def api_test_ai_advisor_connection(
    payload: AiAdvisorConfigUpdate | None = Body(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Test AI Advisor provider connectivity (Master Admin only)."""
    if not user.is_master_admin:
        raise HTTPException(status_code=403, detail="Access denied: Master Admin only.")
    return test_ai_advisor_connection(db, override=payload)


@router.post("/api/settings/ai-advisor/models")
def api_list_ai_advisor_models(
    payload: AiAdvisorConfigUpdate | None = Body(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Fetch available models from the selected AI provider (Master Admin only)."""
    if not user.is_master_admin:
        raise HTTPException(status_code=403, detail="Access denied: Master Admin only.")
    return list_provider_models(db, override=payload)
