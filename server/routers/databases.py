"""HTTP endpoints for HeidiSQL-style local-via-agent Database management."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from core.database import get_db
from routers.auth import get_current_user
from models.site_db import ServerDbProfile
from models.user import User
from schemas.site_db import (
    DbCreateDatabaseRequest,
    DbImportSqlRequest,
    DbProfileCreateRequest,
    DbProfileUpdateRequest,
    DbQueryRequest,
    DbRowUpdateRequest,
    DbUserActionRequest,
)
from services.site_db_service import (
    check_site_db_access,
    decrypt_db_password,
    dispatch_agent_rpc,
    encrypt_db_password,
    is_readonly_sql,
    record_site_db_audit,
    require_db_manage,
    serialize_db_profile,
)

router = APIRouter(prefix="/api/servers/{sid}/databases", tags=["databases"])


def _get_profile_or_404(db: Session, sid: int, profile_id: int) -> ServerDbProfile:
    row = (
        db.query(ServerDbProfile)
        .filter(ServerDbProfile.id == profile_id, ServerDbProfile.server_id == sid)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Database connection profile not found")
    return row


def _profile_conn_payload(row: ServerDbProfile) -> dict:
    return {
        "engine": row.engine,
        "host": row.host,
        "port": row.port,
        "socket_path": row.socket_path,
        "username": row.username,
        "password": decrypt_db_password(row.password_encrypted),
    }


@router.get("/profiles")
def list_profiles(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_site_db_access(user, sid, db, domain="databases", require_online=False)
    rows = (
        db.query(ServerDbProfile)
        .filter(ServerDbProfile.server_id == sid)
        .order_by(ServerDbProfile.name.asc())
        .all()
    )
    return {"ok": True, "profiles": [serialize_db_profile(r) for r in rows]}


@router.post("/profiles")
def create_profile(sid: int, req: DbProfileCreateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_db_manage(user)
    check_site_db_access(user, sid, db, domain="databases", require_online=False)
    row = ServerDbProfile(
        server_id=sid,
        name=req.name.strip(),
        engine=req.engine,
        host=req.host.strip(),
        port=req.port,
        socket_path=req.socket_path.strip() if req.socket_path else None,
        username=req.username.strip(),
        password_encrypted=encrypt_db_password(req.password),
        default_database=req.default_database.strip() if req.default_database else None,
        created_by=user.username,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    record_site_db_audit(db, sid, user.username, "db_profile_create", row.name, f"Created {row.engine} profile ({row.username}@{row.host}:{row.port})")
    return {"ok": True, "profile": serialize_db_profile(row)}


@router.put("/profiles/{pid}")
def update_profile(sid: int, pid: int, req: DbProfileUpdateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_db_manage(user)
    check_site_db_access(user, sid, db, domain="databases", require_online=False)
    row = _get_profile_or_404(db, sid, pid)
    if req.name is not None:
        row.name = req.name.strip()
    if req.host is not None:
        row.host = req.host.strip()
    if req.port is not None:
        row.port = req.port
    if req.socket_path is not None:
        row.socket_path = req.socket_path.strip() or None
    if req.username is not None:
        row.username = req.username.strip()
    if req.password is not None and req.password != "":
        row.password_encrypted = encrypt_db_password(req.password)
    if req.default_database is not None:
        row.default_database = req.default_database.strip() or None
    db.commit()
    db.refresh(row)
    record_site_db_audit(db, sid, user.username, "db_profile_update", row.name, "Updated DB connection profile")
    return {"ok": True, "profile": serialize_db_profile(row)}


@router.delete("/profiles/{pid}")
def delete_profile(sid: int, pid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_db_manage(user)
    check_site_db_access(user, sid, db, domain="databases", require_online=False)
    row = _get_profile_or_404(db, sid, pid)
    pname = row.name
    db.delete(row)
    db.commit()
    record_site_db_audit(db, sid, user.username, "db_profile_delete", pname, "Deleted DB connection profile")
    return {"ok": True}


@router.post("/profiles/{pid}/test")
async def test_profile_connection(sid: int, pid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = _get_profile_or_404(db, sid, pid)
    res = await dispatch_agent_rpc(
        user, sid, db, "db_exec",
        {"op": "test_connection", "conn": _profile_conn_payload(row), "database": row.default_database},
        timeout=20,
        domain="databases",
    )
    return res


@router.get("/schemas")
async def list_schemas(sid: int, profile_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = _get_profile_or_404(db, sid, profile_id)
    return await dispatch_agent_rpc(user, sid, db, "db_exec", {"op": "list_databases", "conn": _profile_conn_payload(row)}, timeout=20, domain="databases")


@router.get("/tables")
async def list_tables(sid: int, profile_id: int, database: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = _get_profile_or_404(db, sid, profile_id)
    return await dispatch_agent_rpc(
        user, sid, db, "db_exec",
        {"op": "list_tables", "conn": _profile_conn_payload(row), "database": database},
        timeout=20,
        domain="databases",
    )


@router.get("/structure")
async def get_table_structure(sid: int, profile_id: int, database: str, table: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = _get_profile_or_404(db, sid, profile_id)
    return await dispatch_agent_rpc(
        user, sid, db, "db_exec",
        {"op": "table_structure", "conn": _profile_conn_payload(row), "database": database, "table": table},
        timeout=20,
        domain="databases",
    )


@router.get("/data")
async def get_table_data(
    sid: int, profile_id: int, database: str, table: str, limit: int = 100, offset: int = 0,
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    row = _get_profile_or_404(db, sid, profile_id)
    return await dispatch_agent_rpc(
        user, sid, db, "db_exec",
        {"op": "table_data", "conn": _profile_conn_payload(row), "database": database, "table": table, "limit": limit, "offset": offset},
        timeout=25,
        domain="databases",
    )


@router.post("/query")
async def run_sql_query(sid: int, req: DbQueryRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = _get_profile_or_404(db, sid, req.profile_id)
    readonly = is_readonly_sql(req.sql)
    if not readonly:
        require_db_manage(user)
    res = await dispatch_agent_rpc(
        user, sid, db, "db_exec",
        {"op": "run_query", "conn": _profile_conn_payload(row), "database": req.database, "sql": req.sql},
        timeout=30,
        domain="databases",
    )
    if not readonly and res.get("ok"):
        record_site_db_audit(db, sid, user.username, "db_query_write", f"{row.name}/{req.database or '-'}", req.sql[:200])
    return res


@router.post("/row")
async def mutate_table_row(sid: int, req: DbRowUpdateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_db_manage(user)
    row = _get_profile_or_404(db, sid, req.profile_id)
    res = await dispatch_agent_rpc(
        user, sid, db, "db_exec",
        {
            "op": "row_mutation",
            "conn": _profile_conn_payload(row),
            "database": req.database,
            "table": req.table,
            "action": req.action,
            "values": req.values,
            "where": req.where,
        },
        timeout=25,
    )
    if res.get("ok"):
        record_site_db_audit(db, sid, user.username, f"db_row_{req.action}", f"{req.database}.{req.table}", f"{req.action} 1 row")
    return res


@router.post("/create-db")
async def create_database(sid: int, req: DbCreateDatabaseRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_db_manage(user)
    row = _get_profile_or_404(db, sid, req.profile_id)
    res = await dispatch_agent_rpc(
        user, sid, db, "db_exec",
        {"op": "create_database", "conn": _profile_conn_payload(row), "database": req.database, "charset": req.charset, "collation": req.collation},
        timeout=20,
    )
    if res.get("ok"):
        record_site_db_audit(db, sid, user.username, "db_create", req.database, f"Created database {req.database} ({req.charset})")
    return res


@router.get("/users")
async def list_db_users(sid: int, profile_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = _get_profile_or_404(db, sid, profile_id)
    return await dispatch_agent_rpc(user, sid, db, "db_exec", {"op": "list_users", "conn": _profile_conn_payload(row)}, timeout=20, domain="databases")


@router.post("/users")
async def manage_db_user(sid: int, req: DbUserActionRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_db_manage(user)
    row = _get_profile_or_404(db, sid, req.profile_id)
    res = await dispatch_agent_rpc(
        user, sid, db, "db_exec",
        {
            "op": "user_action",
            "conn": _profile_conn_payload(row),
            "action": req.action,
            "db_user": req.db_user,
            "db_host": req.db_host,
            "password": req.password,
            "database": req.database,
            "privileges": req.privileges,
        },
        timeout=20,
    )
    if res.get("ok"):
        record_site_db_audit(db, sid, user.username, f"db_user_{req.action}", f"{req.db_user}@{req.db_host}", f"DB user {req.action} on {req.database or '*'}")
    return res


@router.get("/export")
async def export_sql_dump(sid: int, profile_id: int, database: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = _get_profile_or_404(db, sid, profile_id)
    return await dispatch_agent_rpc(
        user, sid, db, "db_exec",
        {"op": "export_sql", "conn": _profile_conn_payload(row), "database": database},
        timeout=50,
        domain="databases",
    )


@router.post("/import")
async def import_sql_dump(sid: int, req: DbImportSqlRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_db_manage(user)
    row = _get_profile_or_404(db, sid, req.profile_id)
    res = await dispatch_agent_rpc(
        user, sid, db, "db_exec",
        {"op": "import_sql", "conn": _profile_conn_payload(row), "database": req.database, "sql_content": req.sql_content},
        timeout=50,
    )
    if res.get("ok"):
        record_site_db_audit(db, sid, user.username, "db_import_sql", req.database, f"Imported {len(req.sql_content)} bytes SQL")
    return res
