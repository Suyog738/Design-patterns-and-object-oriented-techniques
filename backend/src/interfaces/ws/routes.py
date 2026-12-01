from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from composition import dashboard_hub


router = APIRouter(tags=["websocket"])


@router.websocket("/api/ws")
async def dashboard_socket(websocket: WebSocket) -> None:
    """Dashboard only. Devices use HTTP or MQTT, never this socket."""
    await dashboard_hub.connect(websocket)

    try:
        await websocket.send_json({"type": "connected", "payload": {}})

        # The dashboard doesn't send anything; just wait until it closes.
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        dashboard_hub.disconnect(websocket)