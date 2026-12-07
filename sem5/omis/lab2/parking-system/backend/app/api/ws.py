import asyncio
from collections import defaultdict
from typing import Dict, Set

from fastapi import WebSocket


class ConnectionManager:
    """Minimal in-process pub/sub for live parking map updates.

    In production this can be swapped for Redis pub/sub without changing the
    REST contract (see docker-compose.yml for the Redis service).
    """

    def __init__(self) -> None:
        self.active: Dict[int, Set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, lot_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self.active[lot_id].add(websocket)

    async def disconnect(self, lot_id: int, websocket: WebSocket) -> None:
        async with self._lock:
            self.active[lot_id].discard(websocket)

    async def broadcast(self, lot_id: int, message: dict) -> None:
        dead = []
        for websocket in list(self.active.get(lot_id, set())):
            try:
                await websocket.send_json(message)
            except Exception:
                dead.append(websocket)
        if dead:
            async with self._lock:
                for websocket in dead:
                    self.active[lot_id].discard(websocket)


manager = ConnectionManager()
