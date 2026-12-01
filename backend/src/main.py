import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from scalar_fastapi import get_scalar_api_reference

from composition import event_bus
from infrastructure.db import SessionLocal
from infrastructure.persistence.seed import ensure_simulation_sensor
from infrastructure.settings import settings
from interfaces.api.actuators import router as actuators_router
from interfaces.api.alerts import router as alerts_router
from interfaces.api.automation import router as automation_router
from interfaces.api.commands import router as commands_router
from interfaces.api.devices import router as devices_router
from interfaces.api.health import router as health_router
from interfaces.api.locations import router as locations_router
from interfaces.api.overview import router as overview_router
from interfaces.api.sensors import router as sensors_router
from interfaces.background.sampler_loop import run_sampler_loop
from interfaces.mqtt.subscriber import MqttReadingSubscriber
from interfaces.ws.routes import router as ws_router


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # 1. Idempotent demo sensor (5 s interval, tracking on).
    if settings.seed_simulation:
        try:
            await asyncio.to_thread(ensure_simulation_sensor, SessionLocal)
        except Exception:
            logger.exception("Simulation seed skipped (is the database up?)")

    # 2. Simulation sampler on a timer.
    stop = asyncio.Event()
    sampler_task = (
        asyncio.create_task(run_sampler_loop(stop, event_bus, SessionLocal))
        if settings.sampler_enabled
        else None
    )

    # 3. MQTT only when a broker URL is configured.
    mqtt = None
    if settings.mqtt_broker_url:
        mqtt = MqttReadingSubscriber(settings.mqtt_broker_url, event_bus, SessionLocal)
        mqtt.start()

    try:
        yield
    finally:
        stop.set()
        if sampler_task is not None:
            await sampler_task
        if mqtt is not None:
            mqtt.stop()


app = FastAPI(
    title="Smart Greenhouse API",
    description="API for the Smart Greenhouse project",
    docs_url=None,
    redoc_url=None,
    lifespan=lifespan,
)


# CORS configuration
configured_origins = [
    origin.strip()
    for origin in settings.cors_origins.split(",")
    if origin.strip()
]

allowed_origins = list(
    dict.fromkeys(
        configured_origins
        + [
            "http://localhost:5174",
            "http://127.0.0.1:5174",
        ]
    )
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# REST (all resources under /api; /health stays unprefixed)
app.include_router(health_router)
app.include_router(sensors_router)
app.include_router(devices_router)
app.include_router(locations_router)
app.include_router(automation_router)
app.include_router(overview_router)
app.include_router(actuators_router)
app.include_router(commands_router)
app.include_router(alerts_router)


app.include_router(ws_router)


@app.get("/")
def root():
    return {
        "project": "Smart Greenhouse",
        "message": "Smart Greenhouse API",
        "scalar": "/scalar",
        "openapi": "/openapi.json",
        "websocket": "/api/ws",
    }


@app.get("/scalar", include_in_schema=False)
def scalar():
    return get_scalar_api_reference(
        openapi_url=app.openapi_url,
        title="Smart Greenhouse API",
    )