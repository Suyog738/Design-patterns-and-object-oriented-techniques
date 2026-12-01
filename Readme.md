# Smart Greenhouse

FastAPI + PostgreSQL backend, React + Vite dashboard.
**No hardware and no MQTT broker are needed.** A built-in simulation sensor moves the numbers on screen.

## 1. Run it (no broker)

```powershell
# Database
docker compose up -d postgres

# Backend (first copy backend/.env.example to backend/.env)
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn main:app --reload --app-dir src --port 8000

# Frontend (new terminal; first copy frontend/.env.example to frontend/.env)
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173/dashboard**:

- The header badge shows **Live: connected**.
- The **Live simulation sensor** card changes about every 5 seconds without "Read now".

Other links:

- API docs (Scalar): http://127.0.0.1:8000/scalar
- Health check: http://127.0.0.1:8000/health

## 2. REST API

All routes are under **`/api`** (only `/health` has no prefix).

| Area | Routes |
|---|---|
| Locations | `GET/POST /api/locations`, `GET /api/locations/{id}`, `GET /api/locations/{id}/overview` |
| Devices | `GET /api/devices`, `GET /api/devices/{id}` |
| Sensors | `POST /api/sensors/{id}/read`, `GET /api/sensors/{id}/readings` |
| Commands | `POST /api/devices/{id}/commands`, `GET /api/commands` |
| Alerts | `GET /api/alerts` |
| Executions | `GET /api/actuators/executions` |

The frontend reads its base URL from a single setting: `VITE_API_BASE_URL` in `frontend/.env`.

## 3. Dashboard WebSocket

```text
ws://127.0.0.1:8000/api/ws
```

This socket is for the **dashboard only**. Devices never connect to it.

Every message looks like `{ "type": "...", "payload": { ... } }`:

| `type` | Sent when |
|---|---|
| `reading.created` | A reading is saved and tracking is on (`device_id`, `value`, `unit`, `source`, `recorded_at`, `zone_id` if the device has a zone) |
| `alert.created` | An alert is saved (`id`, `severity`, `message`, ...) |
| `actuator.state_changed` | A pump or light changes state |

How it works: the socket is **one more subscriber** on the Phase 11 `EventBus`. It only forwards events and never writes to the database.
While the socket is connected, the dashboard stops polling. If the socket goes down, the dashboard goes back to polling every 5 seconds.

To see the messages: DevTools → Network → **WS** → `ws` → **Messages**.

## 4. Simulation seed

When the backend starts, it creates one sensor if it doesn't already exist:

| Field | Value |
|---|---|
| Name | Live simulation sensor |
| ID | `00000000-0000-4000-8000-000000000001` |
| Protocol | `simulation` |
| Interval | 5 seconds |
| Tracking | on |

A background sampler reads it on that interval. That's all the demo needs. ESP32 and Mosquitto are optional.

- Turn tracking off: rows are still saved, but no `reading.created` message is sent.
- Turn the seed or sampler off: set `SEED_SIMULATION=false` or `SAMPLER_ENABLED=false` in `backend/.env`.

## 5. Device HTTP (optional, for a real controller)

```text
GET  /api/devices/{device_id}/sampling   -> { sampling_interval_seconds, tracking_enabled }
POST /api/devices/{device_id}/readings   body: { "value": 0.41, "unit": "vwc" }
```

The reading goes through the translator and then `ReadingIngest`, and is saved with `source = "http"`. Unknown devices are logged and dropped.

Quick test (PowerShell):

```powershell
$id = "00000000-0000-4000-8000-000000000001"
Invoke-RestMethod "http://127.0.0.1:8000/api/devices/$id/sampling"
Invoke-RestMethod -Method Post "http://127.0.0.1:8000/api/devices/$id/readings" `
  -ContentType "application/json" -Body '{"value":0.41,"unit":"vwc"}'
```

## 6. MQTT (optional)

Mosquitto runs only with the `mqtt` profile. A plain `docker compose up` does not start it.

```powershell
docker compose --profile mqtt up -d mosquitto
cd backend
.\.venv\Scripts\python.exe -m pip install -e ".[dev,mqtt]"
# add to backend/.env:  MQTT_BROKER_URL=mqtt://localhost:1883
# then restart the backend
```

| Topic | Purpose |
|---|---|
| `greenhouse/devices/{device_id}/reading` | Device sends a reading (saved with `source = "mqtt"`) |
| `greenhouse/devices/{device_id}/config` | Retained message with `{ "sampling_interval_seconds", "tracking_enabled" }`, published when you save sampling settings for a `protocol=mqtt` sensor |

Smoke test (Git Bash):

```bash
docker compose exec mosquitto mosquitto_pub \
  -t greenhouse/devices/00000000-0000-4000-8000-000000000001/reading \
  -m '{"value":0.41,"unit":"vwc"}'
```

A new row with `source = "mqtt"` appears. If tracking is on, the dashboard also gets a message.
If `MQTT_BROKER_URL` is not set, the subscriber doesn't start and everything else still works.

## 7. Schema notes

Migration `1b812ea78743_schema_hardening` adds indexes for live traffic:

| Index | Speeds up |
|---|---|
| `sensor_readings (device_id, recorded_at)` | Latest reading per device |
| `alerts (location_id, created_at)` | Alert feed per location |
| `command_log (created_at)` | Command history |

Foreign keys:

- Readings, command log and actuator state are deleted with their device (`CASCADE`).
- Alerts are kept when a device, zone or location is removed (`SET NULL`).

## 8. Tests

```powershell
cd backend
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m pytest -v
```