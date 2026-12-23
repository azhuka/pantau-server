import hashlib

KEY_PREFIX = "sha256:"

def hash_api_key(raw: str) -> str:
    """Hash raw API key using SHA-256 with sha256: prefix."""
    if not raw:
        return ""
    raw = raw.strip()
    return KEY_PREFIX + hashlib.sha256(raw.encode("utf-8")).hexdigest()

def api_key_fingerprint(api_key: str) -> str:
    h = api_key
    if h.startswith(KEY_PREFIX):
        h = h[len(KEY_PREFIX):]
    return h[:8] + "…" + h[-8:] if len(h) > 16 else h


def get_masked_master_names(db, user) -> set[str]:
    """Return lowercased master-admin usernames to mask as 'System' for non-master-admin users."""
    if user is not None and getattr(user, "is_master_admin", False):
        return set()
    from models.user import User
    rows = db.query(User.username).filter(User.role.in_(["master_admin", "master-admin"])).all()
    out = {r[0].strip().lower() for r in rows if r[0]}
    out.add("master-admin")
    return out


def mask_master_actor(name: str | None, masked_names: set[str]) -> str | None:
    """Mask master-admin actor username as 'System' when present in masked_names."""
    if not name or not masked_names:
        return name
    return "System" if name.strip().lower() in masked_names else name


def parse_allowed_server_ids(user) -> list[int] | None:
    """Return parsed allowed server IDs for User ORM or stub objects."""
    if user is None:
        return None
    if hasattr(user, "get_allowed_server_ids"):
        return user.get_allowed_server_ids()
    raw = getattr(user, "allowed_server_ids", None)
    if raw is None:
        return None
    if isinstance(raw, list):
        return [int(x) for x in raw]
    if isinstance(raw, str):
        s = raw.strip()
        if not s or s in ("null", "None"):
            return None
        if s == "[]":
            return []
        import json
        try:
            parsed = json.loads(s)
            if isinstance(parsed, list):
                return [int(x) for x in parsed]
        except Exception:
            return []
    return []
