# AERO-GRID // AI-Powered Autonomous UAV Inspection Platform

An integrated, modular software prototype for autonomous infrastructure inspection, edge AI defect detection, deterministic flight safety validation, hybrid path planning, Digital Twin visualization, and automated engineering reporting.

Primary demonstration scenario: **"Transmission Corridor Alpha – 10 KM Inspection"**.

## System Architecture

The platform is organized into five decoupled layers:

1. **Layer A — Deterministic Flight Core (`robotics/`)**: PX4 Autopilot / MAVLink / PX4 SITL / Gazebo Harmonic interfaces. Flight-critical control remains isolated from high-level AI.
2. **Layer B — Edge Perception & State Estimation (`ai-engine/`, `backend/app/ai/`)**: OpenCV + Ultralytics YOLO defect detection pipeline, ONNX/TensorRT deployment adapters, thermal hotspot analysis, and VIO/SLAM localization state interfaces.
3. **Layer C — Hybrid Planning & Control (`backend/app/services/navigation_service.py`, `safety_service.py`)**: A* global planner, RRT* / occupancy-grid local replanner, and an un-bypassable deterministic Safety Validation Engine.
4. **Layer D — Fleet & Infrastructure Intelligence (`backend/app/services/`)**: Multi-UAV fleet management, asset registry, historical change detection, Digital Twin health scoring, and PDF/CSV report generation.
5. **Layer E — Mission Control Dashboard (`frontend/`)**: Aerospace-grade dark-first React + TypeScript + Vite + Tailwind CSS + MapLibre GL + Three.js command center connected via REST & WebSockets.

## Quick Start (Windows / Local Standalone)

### 1. Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
By default on local Windows without PostgreSQL running, the backend uses `sqlite:///./aero_grid.db` and automatically seeds the **"Transmission Corridor Alpha – 10 KM Inspection"** demonstration dataset on first startup. To use PostgreSQL + PostGIS, set `DATABASE_URL=postgresql+psycopg://...` in `.env`.

### 2. Frontend
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`. Default demo credentials (shown on login screen):
- **Operator**: `operator@aerogrid.io` / `AeroGrid2026!`
- **Admin**: `admin@aerogrid.io` / `AeroGridAdmin2026!`

### 3. Docker Compose (PostgreSQL + PostGIS + Redis + Backend + Frontend)
```bash
cp .env.example .env
docker compose up --build
```

## Documentation
- [Architecture](docs/ARCHITECTURE.md)
- [Development Roadmap](docs/DEVELOPMENT_ROADMAP.md)
- [API Documentation](docs/API_DOCUMENTATION.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [AI Model Documentation](docs/AI_MODEL_DOCUMENTATION.md)
- [Simulation Setup](docs/SIMULATION_SETUP.md)
- [Deployment Guide](docs/DEPLOYMENT.md)
