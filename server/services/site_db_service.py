"""Domain service for Sites inventory, Web Server vhost config, and HeidiSQL-style DB management."""

import base64
import hashlib
import hmac
import secrets
from fastapi import HTTPException
from sqlalchemy.orm import Session
from config import settings
from models.misc import AuditLog
from models.server import Server
from models.site_db import ServerDbProfile, ServerSite
from models.user import User
from services.file_manager_service import check_access_and_online_server, file_dispatcher

ALLOWED_WEBSERVER_TYPES = frozenset({
    "nginx", "nginx-proxy", "apache2", "httpd", "openlitespeed", "lsws", "lshttpd"
})
_READONLY_SQL_PREFIXES = ("SELECT", "SHOW", "DESCRIBE", "DESC", "EXPLAIN")


def _derive_enc_key() -> bytes:
    return hashlib.sha256(f"pantau-db-cred:{settings.SECRET_KEY}".encode("utf-8")).digest()


def encrypt_db_password(plain: str | None) -> str | None:
    """Encrypt DB password using authenticated SHA-256 CTR + HMAC-SHA256."""
    if not plain:
        return None
    key = _derive_enc_key()
    nonce = secrets.token_bytes(16)
    data = plain.encode("utf-8")
    stream = bytearray()
    counter = 0
    while len(stream) < len(data):
        block = hashlib.sha256(key + nonce + counter.to_bytes(4, "big")).digest()
        stream.extend(block)
        counter += 1
    cipher = bytes(a ^ b for a, b in zip(data, stream[: len(data)]))
    tag = hmac.new(key, nonce + cipher, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(nonce + tag + cipher).decode("ascii")


def decrypt_db_password(token: str | None) -> str | None:
    """Decrypt DB password; returns None if empty or invalid."""
    if not token:
        return None
    try:
        raw = base64.urlsafe_b64decode(token.encode("ascii"))
        if len(raw) < 48:
            return None
        nonce, tag, cipher = raw[:16], raw[16:48], raw[48:]
        key = _derive_enc_key()
        expected = hmac.new(key, nonce + cipher, hashlib.sha256).digest()
        if not hmac.compare_digest(tag, expected):
            return None
        stream = bytearray()
        counter = 0
        while len(stream) < len(cipher):
            block = hashlib.sha256(key + nonce + counter.to_bytes(4, "big")).digest()
            stream.extend(block)
            counter += 1
        return bytes(a ^ b for a, b in zip(cipher, stream[: len(cipher)])).decode("utf-8")
    except Exception:
        return None


def require_site_manage(user: User) -> None:
    if not (user.is_master_admin or user.has_perm("can_manage_sites")):
        raise HTTPException(status_code=403, detail="Permission 'can_manage_sites' is required")


def require_db_manage(user: User) -> None:
    if not (user.is_master_admin or user.has_perm("can_manage_databases")):
        raise HTTPException(status_code=403, detail="Permission 'can_manage_databases' is required")


def is_readonly_sql(sql: str) -> bool:
    stripped = (sql or "").strip().lstrip("(").strip()
    if not stripped:
        return True
    first_word = stripped.split(None, 1)[0].upper()
    return first_word in _READONLY_SQL_PREFIXES


def record_site_db_audit(db: Session, sid: int, username: str, action: str, target: str, detail: str) -> None:
    srv = db.query(Server).filter(Server.id == sid).first()
    host = srv.hostname if srv else f"server-{sid}"
    db.add(AuditLog(username=username, action=action, target=f"{host} ({target})", detail=detail[:500]))
    db.commit()


def serialize_site(row: ServerSite) -> dict:
    return {
        "id": row.id,
        "server_id": row.server_id,
        "app_name": row.app_name,
        "site_url": row.site_url,
        "web_server": row.web_server,
        "root_path": row.root_path,
        "config_path": row.config_path,
        "upstream_target": row.upstream_target,
        "source": row.source,
        "is_overridden": bool(row.is_overridden),
        "notes": row.notes,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def serialize_db_profile(row: ServerDbProfile) -> dict:
    return {
        "id": row.id,
        "server_id": row.server_id,
        "name": row.name,
        "engine": row.engine,
        "host": row.host,
        "port": row.port,
        "socket_path": row.socket_path,
        "username": row.username,
        "has_password": bool(row.password_encrypted),
        "default_database": row.default_database,
        "created_by": row.created_by,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def sync_detected_sites(db: Session, sid: int, detected: list[dict]) -> list[ServerSite]:
    """Merge auto-detected sites without overwriting manual entries or operator overrides."""
    existing = db.query(ServerSite).filter(ServerSite.server_id == sid).all()
    by_key: dict[tuple[str, str], ServerSite] = {
        (r.site_url, r.config_path or ""): r for r in existing
    }

    for item in detected:
        url = str(item.get("site_url") or "").strip()[:255]
        cfg_path = str(item.get("config_path") or "").strip()[:512]
        if not url:
            continue
        key = (url, cfg_path)
        row = by_key.get(key)
        if row:
            if row.source == "auto" and not row.is_overridden and not row.is_deleted:
                row.app_name = str(item.get("app_name") or row.app_name)[:128]
                row.web_server = str(item.get("web_server") or row.web_server)[:48]
                row.root_path = str(item.get("root_path") or row.root_path)[:512]
                row.upstream_target = item.get("upstream_target")
        else:
            new_row = ServerSite(
                server_id=sid,
                app_name=str(item.get("app_name") or url)[:128],
                site_url=url,
                web_server=str(item.get("web_server") or "nginx")[:48],
                root_path=str(item.get("root_path") or "/var/www")[:512],
                config_path=cfg_path or None,
                upstream_target=item.get("upstream_target"),
                source="auto",
                is_overridden=0,
                is_deleted=0,
            )
            db.add(new_row)
            by_key[key] = new_row

    db.commit()
    return (
        db.query(ServerSite)
        .filter(ServerSite.server_id == sid, ServerSite.is_deleted == 0)
        .order_by(ServerSite.app_name.asc())
        .all()
    )


def normalize_webserver_name(raw: str) -> str:
    clean = (raw or "").strip().lower().removesuffix(".service")
    if clean not in ALLOWED_WEBSERVER_TYPES:
        raise HTTPException(status_code=400, detail=f"Unsupported web server type: {raw}")
    return clean


def map_webserver_to_systemd_unit(ws: str) -> str:
    clean = normalize_webserver_name(ws)
    if clean in ("nginx", "nginx-proxy"):
        return "nginx"
    if clean in ("openlitespeed", "lsws", "lshttpd"):
        return "lsws"
    return clean


async def dispatch_agent_rpc(user: User, sid: int, db: Session, action: str, params: dict, timeout: int = 25) -> dict:
    check_access_and_online_server(user, sid, db, require_unlock=False)
    res = await file_dispatcher.dispatch(sid, action, params, timeout=timeout)
    if not res.get("ok") and res.get("error") and "timed out" in str(res.get("error")).lower():
        raise HTTPException(status_code=504, detail=res.get("error"))
    return res
