import json
import logging
from collections.abc import Callable
from uuid import UUID

from sqlalchemy.orm import Session

from application.readings.service import ReadingIngest
from domain.events.bus import EventBus
from infrastructure.mqtt.config_publisher import broker_address


logger = logging.getLogger(__name__)

READING_TOPIC = "greenhouse/devices/+/reading"


class MqttReadingSubscriber:
    """greenhouse/devices/{id}/reading -> translator -> ReadingIngest."""

    def __init__(
        self,
        broker_url: str,
        bus: EventBus,
        session_factory: Callable[[], Session],
    ) -> None:
        self._broker_url = broker_url
        self._bus = bus
        self._session_factory = session_factory
        self._client = None

    def start(self) -> bool:
        try:
            import paho.mqtt.client as mqtt
        except ImportError:
            logger.warning("MQTT_BROKER_URL is set but paho-mqtt is not installed.")
            return False

        host, port = broker_address(self._broker_url)

        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        client.on_connect = self._on_connect
        client.on_message = self._on_message
        client.connect_async(host, port)  # retries in the background if broker is down
        client.loop_start()

        self._client = client
        logger.info("MQTT subscriber started for %s:%s", host, port)
        return True

    def stop(self) -> None:
        if self._client is not None:
            self._client.disconnect()
            self._client.loop_stop()

    def _on_connect(self, client, userdata, flags, reason_code, properties) -> None:
        client.subscribe(READING_TOPIC, qos=1)

    def _on_message(self, client, userdata, message) -> None:
        try:
            device_id = UUID(message.topic.split("/")[2])
            payload = json.loads(message.payload)
        except (IndexError, ValueError):
            logger.warning("Dropped MQTT message on %s", message.topic)
            return

        db = self._session_factory()
        try:
            ReadingIngest(db, self._bus).ingest_payload(
                device_id,
                payload,
                source="mqtt",
            )
        except ValueError as exc:
            logger.warning("Dropped MQTT reading for %s: %s", device_id, exc)
        finally:
            db.close()