from collections.abc import Callable
from uuid import UUID

from sqlalchemy.orm import Session

from infrastructure.persistence.models import DeviceRow


# Fixed id makes the seed idempotent: running it twice does nothing.
SIMULATION_SENSOR_ID = UUID("00000000-0000-4000-8000-000000000001")


def ensure_simulation_sensor(session_factory: Callable[[], Session]) -> None:
    db = session_factory()
    try:
        if db.get(DeviceRow, SIMULATION_SENSOR_ID) is not None:
            return

        db.add(
            DeviceRow(
                id=SIMULATION_SENSOR_ID,
                device_type="moisture_sensor",
                role="sensor",
                device_family="simulation",
                display_name="Live simulation sensor",
                default_config={"protocol": "simulation", "unit": "vwc"},
                sampling_interval_seconds=5,
                tracking_enabled=True,
            )
        )
        db.commit()
    finally:
        db.close()