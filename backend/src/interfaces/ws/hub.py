import asyncio
import logging
from dataclasses import asdict

from fastapi import WebSocket
from fastapi.encoders import jsonable_encoder

from domain.events.events import (
    ActuatorStateChanged,
    AlertCreated,
    ReadingCreated,
)


logger = logging.getLogger(__name__)


class ConnectionManager:
    """Keeps the open dashboard sockets and sends JSON frames to them."""

    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()
        self._loop: asyncio.AbstractEventLoop | None = None

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        # Remember the server's event loop so sync code can schedule sends.
        self._loop = asyncio.get_running_loop()
        self._connections.add(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        self._connections.discard(websocket)

    async def broadcast(self, message: dict) -> None:
        for websocket in list(self._connections):
            try:
                await websocket.send_json(message)
            except Exception:
                self.disconnect(websocket)

    def broadcast_threadsafe(self, message: dict) -> None:
        """Bus handlers are sync and may run in worker threads."""
        loop = self._loop
        if loop is None or loop.is_closed() or not self._connections:
            return
        asyncio.run_coroutine_threadsafe(self.broadcast(message), loop)


class DashboardSubscriber:
    """Observer: turns domain events into WebSocket frames. Never writes to the DB."""

    def __init__(self, hub: ConnectionManager) -> None:
        self._hub = hub

    def on_reading(self, event: ReadingCreated) -> None:
        payload = {
            "device_id": event.device_id,
            "value": event.value,
            "unit": event.unit,
            "source": event.source,
            "recorded_at": event.recorded_at,
        }
        if event.zone_id is not None:
            payload["zone_id"] = event.zone_id

        self._send("reading.created", payload)

    def on_alert(self, event: AlertCreated) -> None:
        self._send("alert.created", asdict(event))

    def on_state(self, event: ActuatorStateChanged) -> None:
        self._send("actuator.state_changed", asdict(event))

    def _send(self, event_type: str, payload: dict) -> None:
        self._hub.broadcast_threadsafe(
            {"type": event_type, "payload": jsonable_encoder(payload)}
        )