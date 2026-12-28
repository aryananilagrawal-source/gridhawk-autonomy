# System Architecture — AERO-GRID Autonomous UAV Platform

## 1. Architectural Principles

1. **Deterministic Flight Authority**: Layer A (PX4 / MAVLink / Simulation Flight Core) retains exclusive authority over attitude, motor outputs, geofencing, and emergency failsafes. AI modules never directly command actuators.
2. **Un-bypassable Safety Gate**: All proposed autonomous trajectories, replanned routes, and mission launches pass through `SafetyService` (`backend/app/services/safety_service.py`) before execution.
3. **Adapter Separation**: Hardware/SITL adapters (`px4_adapter.py`, `ros2/` bridge) are strictly separated from the deterministic `mock_adapter.py` so the platform runs reliably on Windows/Linux without robotics dependencies, while clearly labeling telemetry provenance (`SIMULATED_MOCK`, `PX4_SITL`, `HARDWARE_LIVE`).
4. **Honest AI & Sensor Provenance**: When custom-trained power-line YOLO weights are absent, the AI service uses an explicitly labeled `DEMO_SYNTHETIC` adapter and never fabricates precision/recall/mAP or calibrated thermal temperatures.

## 2. Five-Layer Service Architecture

```
+-----------------------------------------------------------------------+
| Layer E: Mission Control Dashboard (React 18, TS, Vite, Tailwind, R3F) |
|          REST API + WebSockets (/ws/telemetry, /ws/simulation, /alerts)|
+-----------------------------------+-----------------------------------+
                                    |
+-----------------------------------v-----------------------------------+
| Layer D: Fleet & Infrastructure Intelligence (FastAPI Services)       |
|   MissionService | FleetService | AssetService | DigitalTwinService   |
|   ReportingService (PDF/CSV) | ChangeDetectionService                 |
+-----------------------------------+-----------------------------------+
                                    |
+-----------------------------------v-----------------------------------+
| Layer C: Hybrid Planning & Safety Validation                          |
|   NavigationService (A*, RRT*, Occupancy Grid, Localization State)    |
|   SafetyService (Geofence, Altitude, Battery, Comms, Clearance Rules) |
+-----------------------------------+-----------------------------------+
                                    |
+-----------------------------------v-----------------------------------+
| Layer B: Edge Perception & State Estimation                           |
|   DetectionService (OpenCV, YOLO .pt, ONNX/TensorRT adapters, Thermal)|
|   VIO/SLAM Localization Interface (GNSS_FIX -> VIO_ACTIVE -> LOST)    |
+-----------------------------------+-----------------------------------+
                                    |
+-----------------------------------v-----------------------------------+
| Layer A: Deterministic Flight Core / Simulation Adapters              |
|   MockSimulationAdapter (15-stage deterministic 10km scenario)        |
|   PX4Adapter (MAVSDK / MAVLink SITL) | ROS2Bridge (ROS 2 Jazzy)       |
+-----------------------------------------------------------------------+
```

## 3. Repository Layout

- `frontend/`: React + TypeScript + Vite + Tailwind CSS + MapLibre GL + Three.js/R3F + Recharts + Zustand + TanStack Query.
- `backend/`: FastAPI + SQLAlchemy 2.0 + Alembic + Pydantic v2 + WebSockets + ReportLab/CSV reporting.
- `ai-engine/`: Independent YOLO training, validation, ONNX/TensorRT export, and dataset pipeline (`datasets/powerline/`).
- `robotics/`: ROS 2 Jazzy workspace skeleton, PX4 offboard/MAVLink adapter interfaces, and VIO/SLAM localization contracts.
- `simulation/`: Gazebo Harmonic world/model definitions and deterministic 10 km corridor scenario configs.
- `infrastructure/`: Dockerfiles and deployment manifests.
- `docs/`: Technical documentation.
