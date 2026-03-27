"""WebSocket connection manager for real-time chat rooms."""

import logging
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages active WebSocket connections organised by chat room."""

    def __init__(self) -> None:
        # room_id -> list of (username, websocket) pairs
        self._rooms: dict[int, list[tuple[str, WebSocket]]] = {}

    async def connect(self, room_id: int, username: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._rooms.setdefault(room_id, []).append((username, websocket))
        logger.info("User '%s' connected to room %d", username, room_id)

    def disconnect(self, room_id: int, username: str, websocket: WebSocket) -> None:
        if room_id in self._rooms:
            self._rooms[room_id] = [
                (u, ws)
                for u, ws in self._rooms[room_id]
                if ws is not websocket
            ]
        logger.info("User '%s' disconnected from room %d", username, room_id)

    def active_users(self, room_id: int) -> list[str]:
        return [u for u, _ in self._rooms.get(room_id, [])]

    async def broadcast(self, room_id: int, payload: dict[str, Any]) -> None:
        """Broadcast a JSON payload to every connected client in a room."""
        dead: list[tuple[str, WebSocket]] = []
        for username, websocket in list(self._rooms.get(room_id, [])):
            try:
                await websocket.send_json(payload)
            except Exception:
                logger.warning("Failed to send to user '%s'; removing connection.", username)
                dead.append((username, websocket))
        # clean up dead connections
        for entry in dead:
            self._rooms[room_id].remove(entry)

    async def send_personal(self, websocket: WebSocket, payload: dict[str, Any]) -> None:
        await websocket.send_json(payload)


manager = ConnectionManager()
