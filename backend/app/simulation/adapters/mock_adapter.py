import asyncio
import math
from datetime import datetime, timezone
from typing import Any

from app.core.database import SessionLocal
from app.models.entities import (
    Asset,
    Defect,
    Mission,
    MissionEvent,
    NavigationEvent,
    TelemetryRecord,
    UAV,
)
from app.schemas.common import PlanRouteIn, SafetyValidateIn
from app.services.navigation_service import navigation_service
from app.services.reporting_service import reporting_service
from app.services.safety_service import safety_service
from app.services.ws_manager import ws_manager
from app.simulation.adapters.base import BaseSimulationAdapter

SIMULATION_STAGES = [
    "Stage 1: Initialize UAV & Mission",
    "Stage 2: Simulated Takeoff",
    "Stage 3: Navigate to Corridor Entry",
    "Stage 4: Begin Infrastructure Observation",
    "Stage 5: Process RGB & Sensor Frames",
    "Stage 6: Detect Infrastructure Anomalies",
    "Stage 7: Encounter Simulated Obstacle",
    "Stage 8: Request Local Route Replanning",
    "Stage 9: Validate Route via Safety Engine",
    "Stage 10: Continue 10 km Corridor Inspection",
    "Stage 11: GNSS Degradation -> VIO Fallback",
    "Stage 12: Complete 10 km Inspection",
    "Stage 13: Return to Home (RTH)",
    "Stage 14: Land & Disarm",
    "Stage 15: Generate Inspection Report",
]


class MockSimulationAdapter(BaseSimulationAdapter):
    """Deterministic 15-stage simulation adapter for Transmission Corridor Alpha (10 km)."""

    adapter_type = "SIMULATED_MOCK"

    def __init__(self) -> None:
        self.status: str = "IDLE"  # IDLE|RUNNING|PAUSED|COMPLETED
        self.current_stage: int = 0
        self.elapsed_s: float = 0.0
        self.mission_id: str | None = None
        self.uav_id: str | None = None
        self.lat: float = 37.4219
        self.lon: float = -122.0840
        self.alt_m: float = 0.0
        self.battery_pct: float = 98.0
        self.ground_speed_ms: float = 0.0
        self.heading_deg: float = 32.0
        self.localization_mode: str = "GNSS_FIX"
        self.flight_mode: str = "STANDBY"
        self.obstacles: list[dict[str, Any]] = []
        self.planned_path: list[list[float]] = []
        self.actual_path: list[list[float]] = []
        self.events_log: list[dict[str, Any]] = []
        self._task: asyncio.Task | None = None

    def get_status(self) -> dict[str, Any]:
        return {
            "adapter_type": self.adapter_type,
            "is_real_hardware": False,
            "status": self.status,
            "current_stage": self.current_stage,
            "total_stages": len(SIMULATION_STAGES),
            "stage_name": SIMULATION_STAGES[min(self.current_stage, len(SIMULATION_STAGES) - 1)] if self.current_stage > 0 else "Idle — Ready to Launch",
            "elapsed_s": round(self.elapsed_s, 1),
            "mission_id": self.mission_id,
            "uav_id": self.uav_id,
            "telemetry": {
                "source_type": self.adapter_type,
                "lat": round(self.lat, 6),
                "lon": round(self.lon, 6),
                "alt_m": round(self.alt_m, 2),
                "battery_pct": round(self.battery_pct, 1),
                "ground_speed_ms": round(self.ground_speed_ms, 2),
                "heading_deg": round(self.heading_deg, 1),
                "localization_mode": self.localization_mode,
                "flight_mode": self.flight_mode,
            },
            "obstacles": self.obstacles,
            "planned_path": self.planned_path,
            "actual_path": self.actual_path[-50:],
            "events_log": self.events_log[-20:],
        }

    def _log_event(self, db, event_type: str, severity: str, message: str) -> None:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_type": event_type,
            "severity": severity,
            "message": message,
        }
        self.events_log.append(entry)
        if self.mission_id:
            db.add(
                MissionEvent(
                    mission_id=self.mission_id,
                    event_type=event_type,
                    severity=severity,
                    message=message,
                )
            )
            db.commit()

    async def start(self, mission_id: str | None = None) -> dict[str, Any]:
        if self.status == "RUNNING":
            return self.get_status()

        db = SessionLocal()
        try:
            mission = (
                db.query(Mission).filter(Mission.id == mission_id).first()
                if mission_id
                else db.query(Mission).filter(Mission.name.ilike("%Alpha%10 KM%")).first()
            )
            if not mission:
                mission = db.query(Mission).first()
            if mission:
                is_valid, errs = safety_service.validate_mission_preflight(db, mission)
                if not is_valid:
                    raise ValueError(f"Mission failed deterministic safety preflight: {'; '.join(errs)}")
                self.mission_id = mission.id
                self.uav_id = mission.uav_id
                mission.status = "RUNNING"
                mission.started_at = datetime.now(timezone.utc)
                mission.progress_pct = 0.0
                uav = db.query(UAV).filter(UAV.id == mission.uav_id).first()
                if uav:
                    uav.status = "ON_MISSION"
                    uav.flight_mode = "AUTO_MISSION"
                    self.battery_pct = uav.battery_pct
                self.planned_path = [[wp.lat, wp.lon] for wp in mission.waypoints] or [
                    [37.4219, -122.0840],
                    [37.5019, -122.0340],
                ]
                db.commit()
        finally:
            db.close()

        self.status = "RUNNING"
        self.current_stage = 1
        self.elapsed_s = 0.0
        self.lat, self.lon = 37.4219, -122.0840
        self.alt_m = 0.0
        self.actual_path = [[self.lat, self.lon]]
        self.obstacles = []
        self.events_log = []

        if self._task and not self._task.done():
            self._task.cancel()
        self._task = asyncio.create_task(self._run_loop())
        return self.get_status()

    async def _run_loop(self) -> None:
        try:
            while self.status in ("RUNNING", "PAUSED") and self.current_stage <= len(SIMULATION_STAGES):
                if self.status == "PAUSED":
                    await asyncio.sleep(0.5)
                    continue

                await asyncio.sleep(1.2)
                self.elapsed_s += 1.2
                await self._advance_deterministic_step()
        except asyncio.CancelledError:
            pass

    async def _advance_deterministic_step(self) -> None:
        db = SessionLocal()
        try:
            stage = self.current_stage
            frac = min(1.0, max(0.0, (stage - 2) / 10.0)) if stage >= 2 else 0.0
            if stage <= 12:
                self.lat = 37.4219 + frac * (37.5019 - 37.4219)
                self.lon = -122.0840 + frac * (-122.0340 - (-122.0840))
                self.alt_m = 50.0 if stage >= 2 else 0.0
                self.ground_speed_ms = 13.5 if 2 < stage < 12 else 0.0
                self.flight_mode = "AUTO_MISSION"
            elif stage == 13:
                self.lat = 37.4600
                self.lon = -122.0600
                self.flight_mode = "AUTO_RTL"
                self.ground_speed_ms = 15.0
            else:
                self.lat = 37.4219
                self.lon = -122.0840
                self.alt_m = 0.0
                self.ground_speed_ms = 0.0
                self.flight_mode = "LANDED"

            self.battery_pct = max(22.0, round(self.battery_pct - 1.4, 1))
            self.actual_path.append([round(self.lat, 6), round(self.lon, 6)])

            if stage == 1:
                self._log_event(db, "SIM_INIT", "INFO", SIMULATION_STAGES[0])
            elif stage == 6:
                self._log_event(db, "DEFECT_DETECTED", "WARNING", "Synthetic demo defect detected at TWR-ALPHA-04: corroded_conductor (0.86).")
            elif stage == 7:
                obs = {"type": "Vegetation Canopy", "lat": round(self.lat + 0.001, 6), "lon": round(self.lon + 0.0005, 6), "radius_m": 12.0}
                self.obstacles.append(obs)
                self._log_event(db, "OBSTACLE_DETECTED", "WARNING", "Simulated obstacle detected 7.5m ahead of corridor centerline.")
            elif stage == 8:
                res = navigation_service.plan_and_validate(
                    db,
                    PlanRouteIn(planner="ASTAR", start=[self.lat, self.lon], goal=[37.5019, -122.0340], obstacles=self.obstacles),
                    mission_id=self.mission_id,
                    uav_id=self.uav_id,
                )
                self.planned_path = res["path"]
                self._log_event(db, "ROUTE_REPLANNED", "INFO", "A* local avoidance path computed around obstacle.")
            elif stage == 9:
                self._log_event(db, "SAFETY_APPROVED", "INFO", "SafetyService approved replanned trajectory (clearance >= 5.0m).")
            elif stage == 11:
                navigation_service.set_localization_mode("VIO_ACTIVE")
                self.localization_mode = "VIO_ACTIVE"
                self._log_event(db, "GNSS_DEGRADATION", "WARNING", "GNSS degraded near substation; switched to VIO_ACTIVE localization.")
            elif stage == 15:
                navigation_service.set_localization_mode("GNSS_FIX")
                self.localization_mode = "GNSS_FIX"
                if self.mission_id:
                    reporting_service.generate(db, self.mission_id, "PDF", None, None)
                    m = db.query(Mission).filter(Mission.id == self.mission_id).first()
                    if m:
                        m.status = "COMPLETED"
                        m.progress_pct = 100.0
                        m.completed_at = datetime.now(timezone.utc)
                    if self.uav_id:
                        u = db.query(UAV).filter(UAV.id == self.uav_id).first()
                        if u:
                            u.status = "AVAILABLE"
                            u.flight_mode = "STANDBY"
                            u.current_lat = self.lat
                            u.current_lon = self.lon
                            u.current_alt = 0.0
                            u.battery_pct = self.battery_pct
                    db.commit()
                self._log_event(db, "REPORT_GENERATED", "INFO", "Automated PDF inspection report generated.")
                self.status = "COMPLETED"

            # Persist telemetry & update mission progress
            if self.uav_id:
                db.add(
                    TelemetryRecord(
                        uav_id=self.uav_id,
                        mission_id=self.mission_id,
                        source_type=self.adapter_type,
                        lat=self.lat,
                        lon=self.lon,
                        alt_m=self.alt_m,
                        ground_speed_ms=self.ground_speed_ms,
                        heading_deg=self.heading_deg,
                        battery_pct=self.battery_pct,
                        gps_fix="GNSS_DEGRADED" if self.localization_mode == "VIO_ACTIVE" else "3D_RTK_FIX",
                        flight_mode=self.flight_mode,
                        armed=stage < 14,
                        localization_mode=self.localization_mode,
                    )
                )
                if self.mission_id and self.status == "RUNNING":
                    m = db.query(Mission).filter(Mission.id == self.mission_id).first()
                    if m:
                        m.progress_pct = round(min(99.0, (stage / len(SIMULATION_STAGES)) * 100.0), 1)
                db.commit()

            # Broadcast WebSocket updates
            state = self.get_status()
            await ws_manager.broadcast("simulation:default", "SIMULATION_STATE", state, uav_id=self.uav_id, mission_id=self.mission_id)
            if self.uav_id:
                await ws_manager.broadcast(f"telemetry:{self.uav_id}", "TELEMETRY_UPDATE", state["telemetry"], uav_id=self.uav_id, mission_id=self.mission_id)

            if self.status == "RUNNING":
                self.current_stage += 1
        finally:
            db.close()

    async def pause(self) -> dict[str, Any]:
        if self.status == "RUNNING":
            self.status = "PAUSED"
        return self.get_status()

    async def resume(self) -> dict[str, Any]:
        if self.status == "PAUSED":
            self.status = "RUNNING"
        return self.get_status()

    async def reset(self) -> dict[str, Any]:
        if self._task and not self._task.done():
            self._task.cancel()
        db = SessionLocal()
        try:
            if self.uav_id:
                u = db.query(UAV).filter(UAV.id == self.uav_id).first()
                if u:
                    u.status = "AVAILABLE"
                    u.flight_mode = "STANDBY"
                    u.battery_pct = 98.0
            else:
                for u in db.query(UAV).filter(UAV.status == "ON_MISSION").all():
                    u.status = "AVAILABLE"
                    u.flight_mode = "STANDBY"
            db.commit()
        finally:
            db.close()
        self.status = "IDLE"
        self.current_stage = 0
        self.elapsed_s = 0.0
        self.lat, self.lon, self.alt_m = 37.4219, -122.0840, 0.0
        self.battery_pct = 98.0
        self.ground_speed_ms = 0.0
        self.localization_mode = "GNSS_FIX"
        self.flight_mode = "STANDBY"
        self.obstacles = []
        self.actual_path = []
        self.events_log = []
        navigation_service.set_localization_mode("GNSS_FIX")
        return self.get_status()

    async def trigger_event(self, event_type: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        db = SessionLocal()
        try:
            payload = payload or {}
            if event_type == "OBSTACLE":
                obs = {
                    "type": payload.get("type", "Dynamic Bird / Drone"),
                    "lat": round(self.lat + 0.0012, 6),
                    "lon": round(self.lon + 0.0008, 6),
                    "radius_m": 15.0,
                }
                self.obstacles.append(obs)
                res = navigation_service.plan_and_validate(
                    db,
                    PlanRouteIn(planner="RRT_STAR", start=[self.lat, self.lon], goal=[37.5019, -122.0340], obstacles=self.obstacles),
                    mission_id=self.mission_id,
                    uav_id=self.uav_id,
                )
                self.planned_path = res["path"]
                self._log_event(db, "OBSTACLE_INJECTED", "WARNING", f"Injected obstacle '{obs['type']}' -> RRT* replanned & safety validated.")
            elif event_type == "GNSS_DEGRADATION":
                navigation_service.set_localization_mode("VIO_ACTIVE")
                self.localization_mode = "VIO_ACTIVE"
                self._log_event(db, "GNSS_DEGRADED", "WARNING", "Simulated GNSS degradation -> switched to VIO_ACTIVE.")
            elif event_type == "COMMS_LOSS":
                safety_service.validate_action(
                    db,
                    SafetyValidateIn(mission_id=self.mission_id, uav_id=self.uav_id, comms_latency_ms=7500.0),
                )
                self.flight_mode = "SAFE_HOLD"
                self._log_event(db, "COMMS_LOSS", "CRITICAL", "Heartbeat timeout simulated -> Safety Engine commanded SAFE_HOLD.")
            elif event_type == "LOW_BATTERY":
                self.battery_pct = 18.0
                safety_service.validate_action(
                    db,
                    SafetyValidateIn(mission_id=self.mission_id, uav_id=self.uav_id, battery_pct=18.0),
                )
                self.flight_mode = "AUTO_RTL"
                self._log_event(db, "LOW_BATTERY_RTH", "CRITICAL", "Battery dropped to 18.0% -> Safety Engine triggered deterministic RTH.")
            elif event_type == "DEFECT":
                asset = db.query(Asset).first()
                db.add(
                    Defect(
                        mission_id=self.mission_id,
                        asset_id=asset.id if asset else None,
                        uav_id=self.uav_id,
                        class_label="damaged_insulator",
                        confidence=0.89,
                        bbox_json=[180.0, 120.0, 310.0, 240.0],
                        severity="CRITICAL",
                        review_status="PENDING",
                        provenance="DEMO_SYNTHETIC",
                        lat=self.lat,
                        lon=self.lon,
                        operator_remarks="Triggered during live simulation event.",
                    )
                )
                db.commit()
                self._log_event(db, "SIM_DEFECT_TRIGGERED", "WARNING", "Synthetic defect 'damaged_insulator' recorded at current UAV position.")

            state = self.get_status()
            await ws_manager.broadcast("alerts", "ALERT_EVENT", {"event_type": event_type, "message": self.events_log[-1]["message"] if self.events_log else event_type})
            await ws_manager.broadcast("simulation:default", "SIMULATION_STATE", state, uav_id=self.uav_id, mission_id=self.mission_id)
            return state
        finally:
            db.close()


mock_simulator = MockSimulationAdapter()
