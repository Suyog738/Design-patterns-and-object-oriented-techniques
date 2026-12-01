from collections.abc import Callable

from sqlalchemy.orm import Session

from application.alerts.subscribers import (
    AlertPersistenceSubscriber,
    MoistureThresholdSubscriber,
)
from domain.events.bus import EventBus
from domain.events.events import (
    ActuatorStateChanged,
    AlertCreated,
    CommandFailed,
    ReadingCreated,
    ThresholdCrossed,
)
from infrastructure.db import SessionLocal
from interfaces.ws.hub import ConnectionManager, DashboardSubscriber


def build_event_bus(
    session_factory: Callable[[], Session] = SessionLocal,
    hub: ConnectionManager | None = None,
) -> EventBus:
    bus = EventBus()

    moisture = MoistureThresholdSubscriber(bus, session_factory)
    alerts = AlertPersistenceSubscriber(session_factory, bus)

    bus.subscribe(ReadingCreated, moisture.on_reading)
    bus.subscribe(ThresholdCrossed, alerts.on_threshold)
    bus.subscribe(CommandFailed, alerts.on_command)
    bus.subscribe(ActuatorStateChanged, alerts.on_state)

    if hub is not None:
        dashboard = DashboardSubscriber(hub)
        bus.subscribe(ReadingCreated, dashboard.on_reading)
        bus.subscribe(AlertCreated, dashboard.on_alert)
        bus.subscribe(ActuatorStateChanged, dashboard.on_state)

    return bus


# One hub and one bus for the whole app.
dashboard_hub = ConnectionManager()
event_bus = build_event_bus(SessionLocal, dashboard_hub)


def get_event_bus() -> EventBus:
    """FastAPI dependency: inject the shared bus into services."""
    return event_bus