# Simulation Setup — Mock Adapter & PX4 SITL / Gazebo Harmonic

## 1. Standalone Mock Simulation Adapter (Windows & Linux)

The default `SIMULATION_ADAPTER=mock` runs an in-process deterministic 15-stage state machine for **"Transmission Corridor Alpha – 10 KM Inspection"**:
1. Initialize UAV & mission
2. Simulated takeoff
3. Navigate to corridor entry
4. Begin infrastructure observation
5. Process RGB & sensor frames
6. Detect infrastructure anomalies
7. Encounter simulated obstacle
8. Request local route replanning (A* / RRT*)
9. Validate replanned route via `SafetyService`
10. Continue corridor inspection
11. Simulate GNSS degradation -> VIO/SLAM localization fallback
12. Complete 10 km inspection
13. Return to Home (RTH)
14. Land & disarm
15. Generate automated inspection report

All telemetry frames are tagged `source_type="SIMULATED_MOCK"` and streamed via WebSockets.

## 2. PX4 SITL + Gazebo Harmonic + ROS 2 Jazzy (Ubuntu 24.04)

To connect real physics simulation:
1. Install Ubuntu 24.04, ROS 2 Jazzy, Gazebo Harmonic, and PX4-Autopilot (`make px4_sitl gz_x500`).
2. Launch the world file in `simulation/worlds/transmission_corridor.sdf`.
3. Start MicroXRCEAgent (`MicroXRCEAgent udp4 -p 8888`) or MAVSDK server.
4. Set `SIMULATION_ADAPTER=px4` and `PX4_CONNECTION_URL=udp://:14540` in `.env`.
5. The backend `PX4Adapter` (`backend/app/simulation/adapters/px4_adapter.py`) connects via MAVSDK/MAVLink and tags telemetry `source_type="PX4_SITL"`.
