import asyncio
from datetime import datetime, timezone
import logging
from typing import Any, Dict, Set

from fastapi import WebSocket

logger = logging.getLogger("nirmaanops.ws")


class ControlTowerHub:
    """Broadcast hub for live Control Tower operational events."""

    def __init__(self) -> None:
        self._connections: Set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections.add(websocket)
        await websocket.send_json(
            {
                "channel": "system",
                "event_type": "CONNECTED",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "is_simulated": False,
                "payload": {"message": "Connected to NIRMAANOPS Live Operations Control Tower"},
            }
        )

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._connections.discard(websocket)

    async def broadcast(
        self,
        channel: str,
        event_type: str,
        payload: Dict[str, Any],
        is_simulated: bool = False,
    ) -> None:
        message = {
            "channel": channel,
            "event_type": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "is_simulated": is_simulated,
            "payload": payload,
        }
        async with self._lock:
            targets = list(self._connections)
        stale: list[WebSocket] = []
        for ws in targets:
            try:
                await ws.send_json(message)
            except Exception:
                stale.append(ws)
        if stale:
            async with self._lock:
                for ws in stale:
                    self._connections.discard(ws)

    def broadcast_sync(
        self,
        channel: str,
        event_type: str,
        payload: Dict[str, Any],
        is_simulated: bool = False,
    ) -> None:
        """Schedule broadcast safely from sync FastAPI route handlers if loop is running."""
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self.broadcast(channel, event_type, payload, is_simulated=is_simulated))
        except RuntimeError:
            # No running loop (e.g., pytest sync script or CLI seeding)
            pass

    @property
    def active_connections(self) -> int:
        return len(self._connections)


control_tower_hub = ControlTowerHub()
