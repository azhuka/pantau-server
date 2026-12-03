"""HTTP endpoints for Sites inventory, Web Server vhost config, and Test Config."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from core.database import get_db
from routers.auth import get_current_user
from models.site_db import ServerSite
from models.user import User
from schemas.site_db import (
    SiteCreateRequest,
    SiteUpdateRequest,
    VhostSaveRequest,
    WebServerReloadRequest,
    WebServerTestRequest,
)
from core.time_utils import utcnow
from services.site_db_service import (
    check_site_db_access,
    dispatch_agent_rpc,
    map_webserver_to_systemd_unit,
    normalize_webserver_name,
    record_site_db_audit,
    require_site_manage,
    serialize_site,
    sync_detected_sites,
)

router = APIRouter(prefix="/api/servers/{sid}/sites", tags=["sites"])


@router.get("")
async def list_sites(sid: int, sync: bool = False, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    server = check_site_db_access(user, sid, db, require_online=False)
    config_files: list[dict] = []
    if sync:
        res = await dispatch_agent_rpc(user, sid, db, "detect_sites", {}, timeout=20)
        if not res.get("ok"):
            raise HTTPException(status_code=400, detail=res.get("error", "Failed to detect sites on host"))
        rows = sync_detected_sites(db, sid, res.get("sites") or [], prune_missing=True)
        config_files = res.get("config_files") or []
        return {"ok": True, "sites": [serialize_site(r) for r in rows], "config_files": config_files}

    rows = (
        db.query(ServerSite)
        .filter(ServerSite.server_id == sid, ServerSite.is_deleted == 0)
        .order_by(ServerSite.app_name.asc())
        .all()
    )
    is_online = bool(server.last_seen and (utcnow() - server.last_seen).total_seconds() <= 60)
    if not rows and is_online:
        res = await dispatch_agent_rpc(user, sid, db, "detect_sites", {}, timeout=20)
        if res.get("ok"):
            rows = sync_detected_sites(db, sid, res.get("sites") or [], prune_missing=False)
            config_files = res.get("config_files") or []
    return {"ok": True, "sites": [serialize_site(r) for r in rows], "config_files": config_files}


@router.post("")
def create_site(sid: int, req: SiteCreateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_site_manage(user)
    check_site_db_access(user, sid, db, require_online=False)
    ws = normalize_webserver_name(req.web_server)
    row = ServerSite(
        server_id=sid,
        app_name=req.app_name.strip(),
        site_url=req.site_url.strip(),
        web_server=ws,
        root_path=req.root_path.strip(),
        config_path=req.config_path.strip() if req.config_path else None,
        upstream_target=req.upstream_target.strip() if req.upstream_target else None,
        source="manual",
        is_overridden=1,
        is_deleted=0,
        notes=req.notes,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    record_site_db_audit(db, sid, user.username, "site_create", row.site_url, f"Added site '{row.app_name}' ({ws}) at {row.root_path}")
    return {"ok": True, "site": serialize_site(row)}


@router.put("/{site_id}")
def update_site(sid: int, site_id: int, req: SiteUpdateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_site_manage(user)
    check_site_db_access(user, sid, db, require_online=False)
    row = db.query(ServerSite).filter(ServerSite.id == site_id, ServerSite.server_id == sid, ServerSite.is_deleted == 0).first()
    if not row:
        raise HTTPException(status_code=404, detail="Site not found")

    if req.app_name is not None:
        row.app_name = req.app_name.strip()
    if req.site_url is not None:
        row.site_url = req.site_url.strip()
    if req.web_server is not None:
        row.web_server = normalize_webserver_name(req.web_server)
    if req.root_path is not None:
        row.root_path = req.root_path.strip()
    if req.config_path is not None:
        row.config_path = req.config_path.strip() or None
    if req.upstream_target is not None:
        row.upstream_target = req.upstream_target.strip() or None
    if req.notes is not None:
        row.notes = req.notes
    row.is_overridden = 1
    db.commit()
    db.refresh(row)
    record_site_db_audit(db, sid, user.username, "site_update", row.site_url, f"Updated site '{row.app_name}'")
    return {"ok": True, "site": serialize_site(row)}


@router.delete("/{site_id}")
def delete_site(sid: int, site_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_site_manage(user)
    check_site_db_access(user, sid, db, require_online=False)
    row = db.query(ServerSite).filter(ServerSite.id == site_id, ServerSite.server_id == sid, ServerSite.is_deleted == 0).first()
    if not row:
        raise HTTPException(status_code=404, detail="Site not found")
    label = f"{row.app_name} ({row.site_url})"
    if row.source == "auto":
        row.is_deleted = 1
        db.commit()
    else:
        db.delete(row)
        db.commit()
    record_site_db_audit(db, sid, user.username, "site_delete", label, "Removed site entry from inventory")
    return {"ok": True}


@router.get("/vhost/files")
async def list_vhost_files(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    res = await dispatch_agent_rpc(user, sid, db, "detect_sites", {}, timeout=20)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Failed to scan web server config files"))
    return {"ok": True, "config_files": res.get("config_files") or []}


@router.get("/vhost/content")
async def read_vhost_content(sid: int, path: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not path or not path.startswith("/"):
        raise HTTPException(status_code=400, detail="Valid absolute config path is required")
    res = await dispatch_agent_rpc(user, sid, db, "cat", {"path": path}, timeout=20)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Failed to read vhost config file"))
    return {"ok": True, "path": path, "content": res.get("content", "")}


@router.post("/vhost/save")
async def save_vhost_content(sid: int, req: VhostSaveRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_site_manage(user)
    if not req.config_path.startswith("/"):
        raise HTTPException(status_code=400, detail="Valid absolute config path is required")
    normalize_webserver_name(req.web_server)
    res = await dispatch_agent_rpc(
        user, sid, db, "write",
        {"path": req.config_path, "content": req.content, "make_backup": req.make_backup},
        timeout=25,
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Failed to write vhost config file"))
    record_site_db_audit(db, sid, user.username, "vhost_save", req.config_path, f"Saved {len(req.content)} bytes ({req.web_server})")
    return {"ok": True, "path": req.config_path, "backup_created": res.get("backup_created")}


@router.post("/webserver/test-config")
async def test_webserver_config(sid: int, req: WebServerTestRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ws = normalize_webserver_name(req.web_server)
    res = await dispatch_agent_rpc(user, sid, db, "test_webserver_config", {"web_server": ws}, timeout=20)
    return {
        "ok": bool(res.get("ok")),
        "web_server": ws,
        "command": res.get("command", ""),
        "output": res.get("output") or res.get("error") or "",
    }


@router.post("/webserver/reload")
async def reload_webserver_service(sid: int, req: WebServerReloadRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not (user.is_master_admin or user.has_perm("can_manage_sites") or user.has_perm("can_services")):
        raise HTTPException(status_code=403, detail="Permission 'can_manage_sites' or 'can_services' is required")
    ws = normalize_webserver_name(req.web_server)
    unit = map_webserver_to_systemd_unit(ws)
    res = await dispatch_agent_rpc(
        user, sid, db, "reload_webserver", {"web_server": ws, "action": req.action}, timeout=30
    )
    ok = bool(res.get("ok"))
    output = res.get("output") or res.get("error") or ""
    if ok:
        record_site_db_audit(db, sid, user.username, f"webserver_{req.action}", unit, f"{req.action} {ws}: {output[:200]}")
    return {"ok": ok, "web_server": ws, "unit": unit, "action": req.action, "output": output}
