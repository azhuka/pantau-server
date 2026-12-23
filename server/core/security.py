import jwt
import bcrypt
import logging
import threading
import time
from datetime import datetime, timedelta
from typing import Optional
from core.time_utils import utcnow
from fastapi.security import OAuth2PasswordBearer
from config import settings
from core.database import SessionLocal
from core.utils import hash_api_key
from models.server import Server

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)
logger = logging.getLogger("pantau.security")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    if not plain_password or not hashed_password:
        return False
    try:
        # bcrypt.checkpw requires bytes
        plain_bytes = plain_password.encode("utf-8")
        hash_bytes = hashed_password.encode("utf-8")
        return bcrypt.checkpw(plain_bytes, hash_bytes)
    except Exception:
        logger.debug("Password verification failed", exc_info=True)
        return False

def get_password_hash(password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = utcnow() + expires_delta
    else:
        expire = utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.effective_secret_key, algorithm="HS256")
    return encoded_jwt

def decode_access_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, settings.effective_secret_key, algorithms=["HS256"])
        return payload
    except jwt.PyJWTError:
        return None


class _LeaseStore:
    """Thread-safe ephemeral lease store keyed by (user_id, server_id)."""

    def __init__(self) -> None:
        self._leases: dict[tuple[int, int], datetime] = {}
        self._lock = threading.Lock()

    def is_unlocked(self, user_id: int, server_id: int) -> bool:
        with self._lock:
            exp = self._leases.get((user_id, server_id))
            if not exp:
                return False
            if utcnow() > exp:
                self._leases.pop((user_id, server_id), None)
                return False
            return True

    def remaining(self, user_id: int, server_id: int) -> int:
        with self._lock:
            exp = self._leases.get((user_id, server_id))
            if not exp:
                return 0
            rem = int((exp - utcnow()).total_seconds())
            if rem <= 0:
                self._leases.pop((user_id, server_id), None)
                return 0
            return rem

    def set(self, user_id: int, server_id: int, duration_minutes: int) -> None:
        with self._lock:
            self._leases[(user_id, server_id)] = utcnow() + timedelta(minutes=duration_minutes)

    def revoke(self, user_id: int, server_id: int) -> None:
        with self._lock:
            self._leases.pop((user_id, server_id), None)

    def revoke_all(self, user_id: int) -> None:
        with self._lock:
            for k in [k for k in self._leases if k[0] == user_id]:
                self._leases.pop(k, None)


_terminal_leases = _LeaseStore()
_file_manager_leases = _LeaseStore()

is_terminal_unlocked = _terminal_leases.is_unlocked
get_terminal_lease_remaining = _terminal_leases.remaining
set_terminal_unlock = _terminal_leases.set
revoke_terminal_unlock = _terminal_leases.revoke
revoke_user_terminal_leases = _terminal_leases.revoke_all

is_file_manager_unlocked = _file_manager_leases.is_unlocked
get_file_manager_lease_remaining = _file_manager_leases.remaining
set_file_manager_unlock = _file_manager_leases.set
revoke_file_manager_unlock = _file_manager_leases.revoke
revoke_user_file_manager_leases = _file_manager_leases.revoke_all


# In-memory agent key validation cache (zero DB hammering)
_AGENT_KEY_CACHE: dict[str, tuple[int, float]] = {}
_AGENT_KEY_CACHE_LOCK = threading.Lock()


def invalidate_agent_key_cache(server_id: Optional[int] = None) -> None:
    """Evict cached agent API keys globally or for a specific server_id."""
    with _AGENT_KEY_CACHE_LOCK:
        if server_id is None:
            _AGENT_KEY_CACHE.clear()
        else:
            for hk in [k for k, v in _AGENT_KEY_CACHE.items() if v[0] == server_id]:
                _AGENT_KEY_CACHE.pop(hk, None)


def _get_cached_server_id(raw_key: str) -> Optional[int]:
    """Resolusi ID server dari API key dengan cache in-memory 120 detik non-blocking."""
    if not raw_key:
        return None
    hk = hash_api_key(raw_key)
    now = time.time()
    with _AGENT_KEY_CACHE_LOCK:
        cached = _AGENT_KEY_CACHE.get(hk)
        if cached and cached[1] > now:
            return cached[0]

    with SessionLocal() as db:
        srv = (
            db.query(Server.id)
            .filter(Server.api_key == hk, Server.is_active == 1)
            .first()
        )
        if not srv:
            return None
        sid = srv[0]
        with _AGENT_KEY_CACHE_LOCK:
            _AGENT_KEY_CACHE[hk] = (sid, now + 120.0)
        return sid


