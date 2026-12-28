# API Documentation — AERO-GRID REST & WebSocket API

Base URL: `/api/v1` (Interactive OpenAPI docs available at `/docs` and `/redoc` when backend is running).

## Authentication
- `POST /api/v1/auth/login` — Obtain JWT access token (`OAuth2PasswordRequestForm` or JSON).
- `POST /api/v1/auth/register` — Register user (Admin only or initial setup).
- `GET /api/v1/auth/me` — Current user profile & role (`ADMIN`, `OPERATOR`, `ANALYST`, `VIEWER`).

## Dashboard
- `GET /api/v1/dashboard/overview` — Fleet counts, mission counts, asset & defect totals derived from DB.
- `GET /api/v1/dashboard/analytics` — Time-series & categorical aggregations (missions, defects by category/severity, UAV utilization, coverage).
- `GET /api/v1/dashboard/recent-events` — Recent safety, navigation, defect, and mission events.

## Missions
- `GET /api/v1/missions` — List missions with status/priority filters.
- `POST /api/v1/missions` — Create mission with waypoints and safety parameters.
- `GET /api/v1/missions/{id}` — Full mission detail including waypoints and events.
- `PUT /api/v1/missions/{id}` — Update draft/planned mission.
- `POST /api/v1/missions/{id}/validate` — Run deterministic pre-flight & safety validation.
- `POST /api/v1/missions/{id}/start` — Start validated mission in active simulation adapter.
- `POST /api/v1/missions/{id}/pause` — Pause active mission.
- `POST /api/v1/missions/{id}/resume` — Resume paused mission.
- `POST /api/v1/missions/{id}/abort` — Abort mission and trigger RTH/safe hold.

## Fleet & Telemetry
- `GET /api/v1/fleet` / `POST /api/v1/fleet` / `GET /api/v1/fleet/{id}` / `PUT /api/v1/fleet/{id}`
- `GET /api/v1/telemetry/{uav_id}` — Latest telemetry frame with provenance (`SIMULATED_MOCK`, `PX4_SITL`, `HARDWARE_LIVE`).
- `GET /api/v1/telemetry/{uav_id}/history` — Historical telemetry samples.

## AI Defect Detection & Models
- `POST /api/v1/detection/images` — Upload RGB image, run YOLO/demo inference, persist detections.
- `POST /api/v1/detection/videos` — Upload video, sample frames, track & persist detections.
- `POST /api/v1/detection/thermal` — Upload thermal image with optional temperature metadata; identifies hotspots.
- `GET /api/v1/detection/results` / `GET /api/v1/detection/{id}` / `PUT /api/v1/detection/{id}/review`
- `GET /api/v1/detection/models` / `POST /api/v1/detection/models` / `POST /api/v1/detection/models/{id}/activate`

## Autonomy & Navigation
- `GET /api/v1/autonomy/state` — Current localization source (`GNSS_FIX`, `GNSS_DEGRADED`, `VIO_ACTIVE`, `SLAM_ACTIVE`, `LOCALIZATION_UNCERTAIN`, `LOCALIZATION_LOST`), confidence, planner status.
- `POST /api/v1/autonomy/plan` — Compute A* or RRT* path avoiding obstacles.
- `POST /api/v1/autonomy/replan` — Replan around newly detected obstacle and validate via Safety Engine.
- `POST /api/v1/autonomy/localization-mode` — Switch localization source in simulation.

## Safety Validation
- `GET /api/v1/safety/rules` / `PUT /api/v1/safety/rules/{id}`
- `GET /api/v1/safety/events`
- `POST /api/v1/safety/validate` — Validate proposed action (`APPROVED`, `REJECTED`, `REQUIRES_REPLANNING`, `EMERGENCY_ACTION`).

## Assets, Digital Twin & Change Detection
- `GET /api/v1/assets` / `POST /api/v1/assets` / `GET /api/v1/assets/{id}` / `GET /api/v1/assets/{id}/history`
- `GET /api/v1/digital-twin/assets` / `GET /api/v1/digital-twin/{asset_id}`
- `GET /api/v1/change-detection/comparisons` / `POST /api/v1/change-detection/compare`

## Simulation
- `GET /api/v1/simulation/status`
- `POST /api/v1/simulation/start` / `pause` / `resume` / `reset`
- `GET /api/v1/simulation/scenarios`
- `POST /api/v1/simulation/events` — Inject obstacle, GNSS degradation, comms loss, low battery, or synthetic defect.

## Reports
- `GET /api/v1/reports` / `POST /api/v1/reports/generate` / `GET /api/v1/reports/{id}/download?format=pdf|csv`

## WebSockets
- `ws://.../ws/telemetry/{uav_id}`
- `ws://.../ws/missions/{mission_id}`
- `ws://.../ws/alerts`
- `ws://.../ws/simulation/{simulation_id}`
