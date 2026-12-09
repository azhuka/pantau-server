"""In-App Activity Console & Live Event Stream Service (SSE + 100-entry ring buffer)."""

import asyncio
from collections import deque
from datetime import datetime
from core.time_utils import utcnow
import json
import logging
import re
import secrets
from typing import AsyncGenerator, Dict, List, Set

logger = logging.getLogger("pantau.activity_stream")

MAX_RING_BUFFER = 100
_ring_buffer: deque = deque(maxlen=MAX_RING_BUFFER)
_subscribers: Set[asyncio.Queue] = set()

REDACT_PATTERNS = [
    (re.compile(r"(password|pwd|secret|token|api_key|auth_key|bearer)\s*[:=]\s*([^\s,;]+)", re.IGNORECASE), r"\1=[REDACTED]"),
    (re.compile(r"-----BEGIN [A-Z ]+ PRIVATE KEY-----.*?-----END [A-Z ]+ PRIVATE KEY-----", re.DOTALL), "[REDACTED_PRIVATE_KEY]"),
    (re.compile(r"pantau_session=[a-zA-Z0-9_\.-]+"), "pantau_session=[REDACTED]"),
]


def _redact_text(text: str) -> str:
    if not text or not isinstance(text, str):
        return ""
    cleaned = text
    for pattern, repl in REDACT_PATTERNS:
        cleaned = pattern.sub(repl, cleaned)
    return cleaned


def broadcast_activity(
    level: str,
    module: str,
    host: str,
    message: str,
    details: str = "",
) -> None:
    """Broadcast a runtime event to active SSE subscribers and store in the ring buffer."""
    now = utcnow()
    item = {
        "id": secrets.token_hex(6),
        "time": now.strftime("%H:%M:%S"),
        "timestamp": now.isoformat(),
        "level": (level or "INFO").upper(),
        "module": (module or "SYSTEM").upper(),
        "host": host or "control-plane",
        "message": _redact_text(message),
        "details": _redact_text(details),
    }
    _ring_buffer.append(item)

    dead_queues = []
    for q in _subscribers:
        try:
            if q.qsize() >= 50:
                try:
                    q.get_nowait()
                except Exception:
                    logger.debug("Failed to drop oldest SSE queue item", exc_info=True)
            q.put_nowait(item)
        except Exception:
            dead_queues.append(q)

    for dq in dead_queues:
        _subscribers.discard(dq)


def _mask_item(item: Dict, mask_usernames: set[str] | None) -> Dict:
    """Mask master-admin usernames as 'System' for non-master-admin viewers."""
    if not mask_usernames:
        return item
    masked = dict(item)
    for field in ("host", "message", "details"):
        val = masked.get(field)
        if not val or not isinstance(val, str):
            continue
        for uname in mask_usernames:
            if uname:
                val = re.sub(rf"\b{re.escape(uname)}\b", "System", val, flags=re.IGNORECASE)
        masked[field] = val
    return masked


def get_recent_activities(limit: int = 50, mask_usernames: set[str] | None = None) -> List[Dict]:
    """Return recent activity events from the in-memory ring buffer."""
    items = list(_ring_buffer)[-limit:]
    return [_mask_item(item, mask_usernames) for item in items]


async def subscribe_activities(mask_usernames: set[str] | None = None) -> AsyncGenerator[str, None]:
    """Async SSE generator streaming live activity events with 15s keepalive pings."""
    q: asyncio.Queue = asyncio.Queue(maxsize=64)
    _subscribers.add(q)
    try:
        while True:
            try:
                item = await asyncio.wait_for(q.get(), timeout=15.0)
                yield f"data: {json.dumps(_mask_item(item, mask_usernames))}\n\n"
            except asyncio.TimeoutError:
                yield ": ping\n\n"
    finally:
        _subscribers.discard(q)
