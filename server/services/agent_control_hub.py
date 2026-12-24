"""Persistent WebSocket control hub multiplexing File Manager RPC and Terminal PTY per agent."""

import asyncio
import logging
import time
from fastapi import WebSocket

logger = logging.getLogger("pantau.agent_control_hub")


class AgentControlConn:
    """Single active WebSocket control connection for one remote agent."""

    def __init__(self, server_id: int, websocket: WebSocket, max_queue: int = 512) -> None:
        self.server_id = server_id
        self.websocket = websocket
        self.loop = asyncio.get_running_loop()
        self.send_queue: asyncio.Queue[dict] = asyncio.Queue(maxsize=max_queue)
        self.connected_at = time.time()
        self.last_pong = time.time()
        self.closed = False

    def _enqueue_on_loop(self, frame: dict) -> None:
        if self.closed:
            return
        try:
            self.send_queue.put_nowait(frame)
        except asyncio.QueueFull:
            logger.warning("[AGENT HUB] Outbound queue full for server_id=%s", self.server_id)

    def enqueue(self, frame: dict) -> bool:
        """Queue an outbound control frame safely across event loops without blocking."""
        if self.closed:
            return False
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is self.loop:
            if self.send_queue.full():
                logger.warning("[AGENT HUB] Outbound queue full for server_id=%s", self.server_id)
                return False
            self.send_queue.put_nowait(frame)
            return True
        try:
            self.loop.call_soon_threadsafe(self._enqueue_on_loop, frame)
            return True
        except RuntimeError:
            return False


class AgentControlHub:
    """Thread/async-safe registry of persistent agent WebSocket control connections."""

    def __init__(self) -> None:
        self._conns: dict[int, AgentControlConn] = {}
        self._lock: asyncio.Lock | None = None

    def _get_lock(self) -> asyncio.Lock:
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    async def register(self, server_id: int, websocket: WebSocket) -> AgentControlConn:
        """Register a new agent control connection, replacing any stale one for the same server."""
        conn = AgentControlConn(server_id=server_id, websocket=websocket)
        old_conn: AgentControlConn | None = None
        async with self._get_lock():
            old_conn = self._conns.get(server_id)
            self._conns[server_id] = conn

        if old_conn and not old_conn.closed:
            old_conn.closed = True
            try:
                await old_conn.websocket.close(code=4000, reason="Replaced by newer agent control connection")
            except Exception:
                logger.debug("Failed closing replaced agent control WS for server_id=%s", server_id, exc_info=True)
        return conn

    async def unregister(self, server_id: int, conn: AgentControlConn) -> bool:
        """Unregister conn only if it is still the active connection for server_id."""
        conn.closed = True
        removed = False
        async with self._get_lock():
            if self._conns.get(server_id) is conn:
                self._conns.pop(server_id, None)
                removed = True
        return removed

    def is_connected(self, server_id: int) -> bool:
        conn = self._conns.get(server_id)
        return bool(conn and not conn.closed)

    def send_frame(self, server_id: int, frame: dict) -> bool:
        conn = self._conns.get(server_id)
        if not conn or conn.closed:
            return False
        return conn.enqueue(frame)


agent_control_hub = AgentControlHub()
