"""UTC naive datetime helpers (project standard: store/compare as naive UTC)."""

from datetime import datetime, timezone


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
