import asyncio
import logging
from collections.abc import Callable
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from application.readings.sampler import SimulationSampler
from domain.events.bus import EventBus


logger = logging.getLogger(__name__)

# Check every second; each sensor's own interval decides when it is due.
TICK_SECONDS = 1.0


def _run_once(bus: EventBus, session_factory: Callable[[], Session]) -> None:
    db = session_factory()
    try:
        SimulationSampler(db, bus).run_once(datetime.now(timezone.utc))
    finally:
        db.close()


async def run_sampler_loop(
    stop: asyncio.Event,
    bus: EventBus,
    session_factory: Callable[[], Session],
    tick_seconds: float = TICK_SECONDS,
) -> None:
    while not stop.is_set():
        try:
            # DB work is sync, so run it off the event loop.
            await asyncio.to_thread(_run_once, bus, session_factory)
        except Exception:
            logger.exception("Sampler tick failed")

        try:
            await asyncio.wait_for(stop.wait(), timeout=tick_seconds)
        except TimeoutError:
            continue