from __future__ import annotations

import asyncio
import json
import logging
from collections import defaultdict
from typing import Any

from fastapi import WebSocket


logger = logging.getLogger(__name__)


class WebSocketManager:
    def __init__(self) -> None:
        self._user_to_connections: dict[int, set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, user_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._user_to_connections[user_id].add(websocket)
        logger.debug("ws connected user_id=%s", user_id)

    async def disconnect(self, user_id: int, websocket: WebSocket) -> None:
        async with self._lock:
            conns = self._user_to_connections.get(user_id)
            if conns and websocket in conns:
                conns.remove(websocket)
                if not conns:
                    self._user_to_connections.pop(user_id, None)
        logger.debug("ws disconnected user_id=%s", user_id)

    async def broadcast_event(self, user_id: int, event_type: str, payload: dict[str, Any]) -> None:
        data = json.dumps({"type": event_type, "payload": payload})
        async with self._lock:
            connections = list(self._user_to_connections.get(user_id, set()))
        for ws in connections:
            try:
                await ws.send_text(data)
            except Exception:  # connection might be closed
                logger.exception("ws send failed; dropping connection")
                await self.disconnect(user_id, ws)

    async def broadcast_latest(self, user_id: int, stat: dict[str, Any]) -> None:
        await self.broadcast_event(user_id, "stat", stat)


ws_manager = WebSocketManager()


