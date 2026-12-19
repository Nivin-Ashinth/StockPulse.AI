import asyncio
import json
import logging
from typing import Any, Dict, Set
from fastapi import WebSocket

logger = logging.getLogger("stockpulse.ws")


class ConnectionManager:
    def __init__(self) -> None:
        self.active_connections: Set[WebSocket] = set()
        self._loop: asyncio.AbstractEventLoop | None = None

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.add(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        self.active_connections.discard(websocket)

    async def broadcast(self, event_type: str, data: Dict[str, Any]) -> None:
        if not self.active_connections:
            return
        payload = json.dumps({"event": event_type, "data": data}, default=str)
        dead = []
        for ws in list(self.active_connections):
            try:
                await ws.send_text(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)

    def broadcast_sync(self, event_type: str, data: Dict[str, Any]) -> None:
        if not self._loop or not self.active_connections:
            return
        try:
            asyncio.run_coroutine_threadsafe(self.broadcast(event_type, data), self._loop)
        except Exception as exc:
            logger.debug("WebSocket sync broadcast skipped: %s", exc)


ws_manager = ConnectionManager()
