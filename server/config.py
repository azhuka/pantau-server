import logging
import os
import secrets
from pydantic_settings import BaseSettings

_RUNTIME_SECRET = secrets.token_hex(32)
_SECRET_FILE = os.path.join(os.path.dirname(__file__), ".secret_key")


class Settings(BaseSettings):
    APP_VERSION: str = "0.1.256"
    DB_HOST: str = "127.0.0.1"
    DB_PORT: int = 3306
    DB_USER: str = "pantau_db"
    DB_PASS: str = ""
    DB_NAME: str = "pantau_db"
    SERVER_HOST: str = "0.0.0.0"
    SERVER_PORT: int = 8400
    SECRET_KEY: str = ""
    ALLOWED_ORIGINS: str = ""
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days

    @property
    def effective_secret_key(self) -> str:
        key = (self.SECRET_KEY or "").strip()
        if not key or key == "default_secret_key":
            return _RUNTIME_SECRET
        return key

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in (self.ALLOWED_ORIGINS or "").split(",") if o.strip()]

    @property
    def database_url(self) -> str:
        return f"mysql+pymysql://{self.DB_USER}:{self.DB_PASS}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}?charset=utf8mb4"

    class Config:
        env_file = os.path.join(os.path.dirname(__file__), ".env")
        extra = "allow"


def _resolve_secret_key() -> str:
    """Use env SECRET_KEY when set; otherwise persist one generated key for this install."""
    env_key = (settings.SECRET_KEY or "").strip()
    if env_key and env_key != "default_secret_key":
        return env_key
    try:
        if os.path.isfile(_SECRET_FILE):
            with open(_SECRET_FILE, "r", encoding="utf-8") as f:
                stored = f.read().strip()
            if stored:
                return stored
        key = secrets.token_hex(32)
        fd = os.open(_SECRET_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(key)
        logging.getLogger("pantau").warning(
            "SECRET_KEY not set; generated persistent key at %s. Set SECRET_KEY in .env for explicit control.",
            _SECRET_FILE,
        )
        return key
    except OSError:
        logging.getLogger("pantau").warning(
            "SECRET_KEY not set and persistent key file unavailable; using an ephemeral key (sessions reset on restart)."
        )
        return _RUNTIME_SECRET


settings = Settings()
if not settings.SECRET_KEY or settings.SECRET_KEY == "default_secret_key":
    settings.SECRET_KEY = _resolve_secret_key()
