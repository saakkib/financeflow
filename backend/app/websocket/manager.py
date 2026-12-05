"""WebSocket ConnectionManager handling multiple analyst dashboard subscribers."""

from __future__ import annotations

import asyncio
from typing import Any, Dict, Set

from fastapi import WebSocket

from app.config.logging_config import get_logger

logger = get_logger("websocket")


class ConnectionManager:
    """Manages active WebSocket clients and broadcasts real-time events safely."""

    def __init__(self) -> None:
        self._connections: Set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections.add(websocket)
        logger.info("WebSocket client connected (active=%d)", len(self._connections))

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._connections.discard(websocket)
        logger.info("WebSocket client disconnected (active=%d)", len(self._connections))

    @property
    def active_count(self) -> int:
        return len(self._connections)

    async def broadcast_json(self, payload: Dict[str, Any]) -> None:
        """Broadcast JSON payload to all connected clients, dropping dead sockets."""
        async with self._lock:
            targets = list(self._connections)

        if not targets:
            return

        stale: list[WebSocket] = []
        for ws in targets:
            try:
                await ws.send_json(payload)
            except Exception:
                stale.append(ws)

        if stale:
            async with self._lock:
                for ws in stale:
                    self._connections.discard(ws)


ws_manager = ConnectionManager()
