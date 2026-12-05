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
