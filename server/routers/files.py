"""Transport-only Remote File Manager API router (delegates RPC dispatch & auth to file_manager_service)."""

import base64
import os
from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session
from core.database import get_db
from models.user import User
from routers.auth import get_current_user
from services.file_manager_service import (
    DEFAULT_BOOKMARKS,
    PROTECTED_SYSTEM_PATHS,
    assert_unprotected_paths,
    check_access_and_online_server,
    dispatch_checked,
    download_remote_file_response,
    file_dispatcher,
    get_file_manager_status_payload,
    lock_file_manager_entry,
    record_file_audit,
    unlock_file_manager_entry,
)

router = APIRouter(prefix="/api/servers/{sid}/files", tags=["Files"])


@router.get("/status")
def get_file_manager_status(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return get_file_manager_status_payload(db, user, sid)


@router.post("/unlock")
def unlock_file_manager(sid: int, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return unlock_file_manager_entry(db, user, sid, body)


@router.post("/lock")
def lock_file_manager(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return lock_file_manager_entry(db, user, sid)


@router.get("")
async def list_server_files(sid: int, path: str = "/", user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    res = await dispatch_checked(db, user, sid, "ls", {"path": path}, "Failed to read remote directory")
    if not res.get("path"):
        res["path"] = res.get("cwd") or path
    if "items" not in res and "entries" in res:
        res["items"] = res["entries"]
    if "bookmarks" not in res:
        res["bookmarks"] = DEFAULT_BOOKMARKS
    return res


@router.get("/content")
async def read_file_content(sid: int, path: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_access_and_online_server(user, sid, db)
    assert_unprotected_paths([path], "read")
    res = await file_dispatcher.dispatch(sid, "cat", {"path": path})
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Failed to read remote file"), headers={"X-Is-Binary": "1" if res.get("is_binary") else "0"})
    return res


@router.post("/save")
async def save_file_content(sid: int, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    path = str(body.get("path") or "").strip()
    content = str(body.get("content") or "")
    if not path:
        raise HTTPException(status_code=400, detail="File path is required")
    assert_unprotected_paths([path], "modified")
    res = await dispatch_checked(db, user, sid, "write", {"path": path, "content": content, "make_backup": bool(body.get("make_backup", True))}, "Failed to save remote file")
    record_file_audit(db, sid, user.username, "file_save", path, f"Saved {len(content)} bytes via Remote File Manager")
    return {"ok": True, "path": path, "size": len(content), "backup_created": res.get("backup_created")}


@router.post("/touch")
async def touch_server_file(sid: int, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    path = str(body.get("path") or "").strip()
    if not path:
        raise HTTPException(status_code=400, detail="File path is required")
    assert_unprotected_paths([path], "created")
    await dispatch_checked(db, user, sid, "touch", {"path": path}, "Failed to create remote file")
    record_file_audit(db, sid, user.username, "file_touch", path, "Created empty file via Remote File Manager")
    return {"ok": True, "path": path}


@router.post("/mkdir")
async def mkdir_server_dir(sid: int, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    path = str(body.get("path") or "").strip()
    if not path:
        raise HTTPException(status_code=400, detail="Directory path is required")
    assert_unprotected_paths([path], "created")
    await dispatch_checked(db, user, sid, "mkdir", {"path": path, "mode": str(body.get("mode") or "0755").strip()}, "Failed to create remote directory")
    record_file_audit(db, sid, user.username, "file_mkdir", path, "Created directory via Remote File Manager")
    return {"ok": True, "path": path}


@router.post("/rm")
async def remove_server_file(sid: int, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    path = str(body.get("path") or "").strip()
    if not path:
        raise HTTPException(status_code=400, detail="Path is required")
    assert_unprotected_paths([path], "deleted")
    await dispatch_checked(db, user, sid, "rm", {"path": path}, "Failed to delete remote path")
    record_file_audit(db, sid, user.username, "file_rm", path, "Deleted via Remote File Manager")
    return {"ok": True, "path": path}


@router.get("/download")
async def download_server_file(sid: int, path: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return await download_remote_file_response(db, user, sid, path)


@router.post("/rename")
async def rename_server_file(sid: int, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    old_path = str(body.get("old_path") or "").strip()
    new_path = str(body.get("new_path") or "").strip()
    if not old_path or not new_path:
        raise HTTPException(status_code=400, detail="Both old_path and new_path are required")
    assert_unprotected_paths([old_path, new_path], "renamed")
    await dispatch_checked(db, user, sid, "rename", {"old_path": old_path, "new_path": new_path}, "Failed to rename remote path")
    record_file_audit(db, sid, user.username, "file_rename", f"{old_path} -> {new_path}", "Renamed via Remote File Manager")
    return {"ok": True, "old_path": old_path, "new_path": new_path}


@router.post("/chmod")
async def chmod_server_file(sid: int, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    path = str(body.get("path") or "").strip()
    mode = str(body.get("mode") or "").strip()
    if not path or not mode:
        raise HTTPException(status_code=400, detail="Path and octal mode are required")
    assert_unprotected_paths([path], "modified")
    await dispatch_checked(db, user, sid, "chmod", {"path": path, "mode": mode}, "Failed to change permissions")
    record_file_audit(db, sid, user.username, "file_chmod", f"{path} ({mode})", "Changed permissions via Remote File Manager")
    return {"ok": True, "path": path, "mode": mode}


@router.post("/chown")
async def chown_server_file(sid: int, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    path = str(body.get("path") or "").strip()
    owner = str(body.get("owner") or "").strip()
    group = str(body.get("group") or "").strip() or None
    if not path or not owner:
        raise HTTPException(status_code=400, detail="Path and owner are required")
    assert_unprotected_paths([path], "modified")
    await dispatch_checked(db, user, sid, "chown", {"path": path, "owner": owner, "group": group}, "Failed to change ownership")
    record_file_audit(db, sid, user.username, "file_chown", f"{path} ({f'{owner}:{group}' if group else owner})", "Changed ownership via Remote File Manager")
    return {"ok": True, "path": path, "owner": owner, "group": group}


@router.post("/batch-rm")
async def batch_remove_server_files(sid: int, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    paths = body.get("paths") or []
    clean_paths = [str(p).strip() for p in paths if str(p).strip()] if isinstance(paths, list) else []
    if not clean_paths:
        raise HTTPException(status_code=400, detail="Paths list cannot be empty")
    assert_unprotected_paths(clean_paths, "deleted")
    res = await dispatch_checked(db, user, sid, "batch_rm", {"paths": clean_paths}, "Failed to batch delete items", timeout=60.0)
    record_file_audit(db, sid, user.username, "file_batch_rm", f"{len(clean_paths)} items", f"Deleted {clean_paths}")
    return res


@router.post("/batch-chmod")
async def batch_chmod_server_files(sid: int, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    paths = body.get("paths") or []
    mode = str(body.get("mode") or "").strip()
    clean_paths = [str(p).strip() for p in paths if str(p).strip()] if isinstance(paths, list) else []
    if not clean_paths or not mode:
        raise HTTPException(status_code=400, detail="Paths list and octal mode are required")
    assert_unprotected_paths(clean_paths, "modified")
    res = await dispatch_checked(db, user, sid, "batch_chmod", {"paths": clean_paths, "mode": mode}, "Failed to batch change permissions", timeout=60.0)
    record_file_audit(db, sid, user.username, "file_batch_chmod", f"{len(clean_paths)} items ({mode})", f"Chmod {mode} on {clean_paths}")
    return res


@router.post("/copy")
async def copy_server_files(sid: int, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sources = body.get("sources") or []
    destination = str(body.get("destination") or "").strip()
    if not sources or not isinstance(sources, list) or not destination:
        raise HTTPException(status_code=400, detail="Sources and destination are required")
    assert_unprotected_paths([str(s) for s in sources] + [destination], "copied")
    res = await dispatch_checked(db, user, sid, "copy", {"sources": sources, "destination": destination}, "Failed to copy remote items", timeout=60.0)
    record_file_audit(db, sid, user.username, "file_copy", f"{len(sources)} items -> {destination}", f"Copied {sources}")
    return res


@router.post("/move")
async def move_server_files(sid: int, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sources = body.get("sources") or []
    destination = str(body.get("destination") or "").strip()
    if not sources or not isinstance(sources, list) or not destination:
        raise HTTPException(status_code=400, detail="Sources and destination are required")
    assert_unprotected_paths([str(s) for s in sources] + [destination], "moved")
    res = await dispatch_checked(db, user, sid, "move", {"sources": sources, "destination": destination}, "Failed to move remote items", timeout=60.0)
    record_file_audit(db, sid, user.username, "file_move", f"{len(sources)} items -> {destination}", f"Moved {sources}")
    return res


@router.post("/duplicate")
async def duplicate_server_file(sid: int, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_access_and_online_server(user, sid, db)
    source = str(body.get("source") or "").strip()
    raw_target = str(body.get("target_name") or "").strip()
    target_name = os.path.basename(raw_target) if raw_target else ""
    if not source:
        raise HTTPException(status_code=400, detail="Source path is required")
    assert_unprotected_paths([source], "duplicated")
    res = await file_dispatcher.dispatch(sid, "duplicate", {"source_path": source, "target_name": target_name}, timeout=60.0)
    if not res.get("ok"):
        err_msg = res.get("error", "Failed to duplicate item")
        status_c = 507 if "insufficient" in err_msg.lower() else (409 if "exists" in err_msg.lower() else 400)
        raise HTTPException(status_code=status_c, detail=err_msg)
    record_file_audit(db, sid, user.username, "file_duplicate", f"{source} -> {res.get('target_name', target_name)}", "Duplicated via Remote File Manager")
    return res


@router.post("/upload")
async def upload_server_file(sid: int, destination: str = Form(...), file: UploadFile = File(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_access_and_online_server(user, sid, db)
    max_bytes = 50 * 1024 * 1024
    chunks = []
    total = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(status_code=400, detail="File too large (max 50 MB)")
        chunks.append(chunk)
    raw = b"".join(chunks)
    filename = os.path.basename(file.filename or "uploaded_file")
    dest_clean = destination.rstrip("/") or "/"
    target_path = f"{dest_clean}/{filename}" if dest_clean != "/" else f"/{filename}"
    assert_unprotected_paths([target_path], "uploaded")
    await dispatch_checked(db, user, sid, "write_binary", {"path": target_path, "data_b64": base64.b64encode(raw).decode("ascii")}, "Failed to upload file to remote host", timeout=35.0)
    record_file_audit(db, sid, user.username, "file_upload", f"{target_path} ({len(raw)} bytes)", "Uploaded via Remote File Manager")
    return {"ok": True, "path": target_path, "size": len(raw)}


@router.get("/storage-triage")
async def storage_triage_server(sid: int, mount: str = "/", user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    mount_clean = (mount or "/").strip() or "/"
    return await dispatch_checked(db, user, sid, "storage_triage", {"mount_path": mount_clean}, "Storage analysis failed", timeout=40.0, require_unlock=False)


@router.post("/truncate-log")
async def truncate_remote_log(sid: int, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    raw_path = str(body.get("path") or "").strip()
    if not raw_path:
        raise HTTPException(status_code=400, detail="Log file path is required")
    norm_path = os.path.normpath(raw_path)
    if not norm_path.startswith("/var/log/") or ".." in raw_path.split("/"):
        raise HTTPException(status_code=400, detail="Only files directly under /var/log/ can be truncated")
    assert_unprotected_paths([norm_path], "truncated")
    res = await dispatch_checked(db, user, sid, "truncate_log", {"path": norm_path}, "Failed to truncate log file", timeout=15.0, require_unlock=True)
    record_file_audit(db, sid, user.username, "file_truncate_log", norm_path, "Truncated runaway log via Storage Analysis")
    return res


@router.post("/storage-reclaim")
async def reclaim_remote_storage(sid: int, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    target = str(body.get("target") or "").strip()
    if target not in ("journal", "apt_cache", "rotated_logs"):
        raise HTTPException(status_code=400, detail="Invalid reclaim target (must be journal, apt_cache, or rotated_logs)")
    res = await dispatch_checked(db, user, sid, "storage_reclaim", {"target": target}, "Failed to reclaim storage", timeout=30.0, require_unlock=False)
    record_file_audit(db, sid, user.username, "storage_reclaim", f"target={target}", res.get("message", "Reclaimed storage"))
    return res
