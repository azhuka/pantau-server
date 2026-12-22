"""UTC naive datetime helpers (project standard: store/compare as naive UTC)."""

from datetime import datetime, timezone
from sqlalchemy import func, text


def utcnow() -> datetime:
    """Current UTC time as naive datetime (for MySQL TIMESTAMP/DATETIME columns)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def naive_utc(dt: datetime | None) -> datetime | None:
    """Normalize a datetime to naive UTC for safe comparisons with utcnow()."""
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def utc_timestamp(dt: datetime | None) -> float | None:
    """Convert a naive-UTC or aware datetime to true UTC Unix epoch seconds."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc).timestamp()
    return dt.astimezone(timezone.utc).timestamp()


def mysql_utc_unix_ts(col):
    """Convert a naive-UTC MySQL DATETIME column to true UTC Unix epoch seconds."""
    return func.unix_timestamp(func.convert_tz(col, "+00:00", text("@@session.time_zone")))


AGENT_ONLINE_SECONDS = 90


def is_agent_online(last_seen: datetime | None, now: datetime | None = None) -> bool:
    """Return True when last_seen is within AGENT_ONLINE_SECONDS of now (naive UTC)."""
    ls = naive_utc(last_seen)
    if ls is None:
        return False
    ref = naive_utc(now) if now is not None else utcnow()
    return (ref - ls).total_seconds() <= AGENT_ONLINE_SECONDS


SERVER_STARTED_AT: datetime = utcnow()


def is_within_server_startup_grace(now: datetime | None = None, grace_seconds: int = 90) -> bool:
    """Return True during the initial grace window after pantau-server starts or restarts."""
    ref = naive_utc(now) if now is not None else utcnow()
    return (ref - SERVER_STARTED_AT).total_seconds() < grace_seconds
