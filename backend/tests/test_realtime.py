from datetime import datetime, timezone
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import delete

from composition import event_bus, get_event_bus
from domain.events.bus import EventBus
from domain.events.events import ReadingCreated, ThresholdCrossed
from infrastructure.db import get_db
from infrastructure.persistence.models import AlertRow, DeviceRow
from infrastructure.persistence.reading_repository import ReadingRepository
from main import app


def make_sensor(db, *, tracking=True):
    device = DeviceRow(
        device_type="moisture_sensor",
        role="sensor",
        device_family="simulation",
        display_name="Realtime test sensor",
        default_config={"protocol": "http"},
        tracking_enabled=tracking,
        sampling_interval_seconds=30,
    )
    db.add(device)
    db.commit()
    return device.id


def cleanup(db, device_id):
    db.rollback()
    db.execute(delete(AlertRow).where(AlertRow.device_id == device_id))
    db.execute(delete(DeviceRow).where(DeviceRow.id == device_id))
    db.commit()


def spy_bus():
    bus = EventBus()
    received = []
    bus.subscribe(ReadingCreated, received.append)
    return bus, received


def client_with(db, bus):
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_event_bus] = lambda: bus
    return TestClient(app)


def teardown_function():
    app.dependency_overrides.clear()


# ---------- WebSocket ----------

def test_ws_pushes_reading_created_frame():
    with TestClient(app).websocket_connect("/api/ws") as ws:
        assert ws.receive_json()["type"] == "connected"

        device_id = uuid4()
        event_bus.publish(
            ReadingCreated(
                device_id=device_id,
                value=0.42,
                unit="vwc",
                source="simulation",
                recorded_at=datetime.now(timezone.utc),
                location_id=None,
                zone_id=None,
            )
        )
        frame = ws.receive_json()

    assert frame["type"] == "reading.created"
    assert frame["payload"]["device_id"] == str(device_id)
    assert frame["payload"]["value"] == 0.42
    assert "zone_id" not in frame["payload"]


def test_ws_pushes_alert_created_after_subscriber_saves_it(db):
    device_id = make_sensor(db)

    try:
        with TestClient(app).websocket_connect("/api/ws") as ws:
            assert ws.receive_json()["type"] == "connected"

            event_bus.publish(
                ThresholdCrossed(
                    device_id=device_id,
                    location_id=None,
                    zone_id=None,
                    value=0.10,
                    threshold=0.20,
                )
            )
            frame = ws.receive_json()

        assert frame["type"] == "alert.created"
        assert frame["payload"]["message"] == "Moisture below zone low"
        assert frame["payload"]["severity"] == "warning"
    finally:
        cleanup(db, device_id)


# ---------- Device HTTP ----------

def test_device_http_reading_stored_as_http_and_published(db):
    device_id = make_sensor(db, tracking=True)
    bus, received = spy_bus()

    try:
        response = client_with(db, bus).post(
            f"/api/devices/{device_id}/readings",
            json={"value": 0.41, "unit": "vwc"},
        )

        assert response.status_code == 202
        assert response.json()["stored"] is True
        assert ReadingRepository(db).list_for_device(device_id)[0].source == "http"
        assert len(received) == 1
    finally:
        cleanup(db, device_id)


def test_device_http_tracking_off_stores_but_does_not_publish(db):
    device_id = make_sensor(db, tracking=False)
    bus, received = spy_bus()

    try:
        response = client_with(db, bus).post(
            f"/api/devices/{device_id}/readings",
            json={"value": 0.41, "unit": "vwc"},
        )

        assert response.json()["stored"] is True
        assert len(ReadingRepository(db).list_for_device(device_id)) == 1
        assert received == []
    finally:
        cleanup(db, device_id)


def test_device_http_unknown_device_is_dropped(db):
    bus, received = spy_bus()

    response = client_with(db, bus).post(
        f"/api/devices/{uuid4()}/readings",
        json={"value": 0.41, "unit": "vwc"},
    )

    assert response.status_code == 202
    assert response.json()["stored"] is False
    assert received == []


def test_get_sampling_returns_interval_and_tracking(db):
    device_id = make_sensor(db, tracking=False)

    try:
        body = client_with(db, EventBus()).get(
            f"/api/devices/{device_id}/sampling"
        ).json()

        assert body["protocol"] == "http"
        assert body["sampling_interval_seconds"] == 30
        assert body["tracking_enabled"] is False
    finally:
        cleanup(db, device_id)