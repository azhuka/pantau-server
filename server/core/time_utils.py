"""UTC naive datetime helper compatible with Python 3.12+ and MySQL DATETIME columns."""

from datetime import datetime, timezone


def utcnow() -> datetime:
    """Return current UTC time as a naive datetime without DeprecationWarning."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
