import json
import logging
from urllib.parse import urlparse
from uuid import UUID


logger = logging.getLogger(__name__)

CONFIG_TOPIC = "greenhouse/devices/{device_id}/config"


def broker_address(broker_url: str) -> tuple[str, int]:
    parsed = urlparse(broker_url)
    return parsed.hostname or "localhost", parsed.port or 1883


def publish_sampling_config(
    broker_url: str,
    device_id: UUID,
    sampling_interval_seconds: int,
    tracking_enabled: bool,
) -> None:
    try:
        import paho.mqtt.publish as publish
    except ImportError:
        logger.warning("paho-mqtt not installed; retained config skipped.")
        return

    host, port = broker_address(broker_url)

    try:
        publish.single(
            CONFIG_TOPIC.format(device_id=device_id),
            json.dumps(
                {
                    "sampling_interval_seconds": sampling_interval_seconds,
                    "tracking_enabled": tracking_enabled,
                }
            ),
            qos=1,
            retain=True,
            hostname=host,
            port=port,
        )
    except Exception:
        logger.exception("Could not publish retained config for %s", device_id)