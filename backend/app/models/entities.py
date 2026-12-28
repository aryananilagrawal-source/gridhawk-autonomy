from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid4())


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(255))
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(32), default="OPERATOR")  # ADMIN|OPERATOR|ANALYST|VIEWER
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class UAV(Base):
    __tablename__ = "uavs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    callsign: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(128))
    model: Mapped[str] = mapped_column(String(128))
    uav_type: Mapped[str] = mapped_column(String(64), default="Quadrotor Inspection")
    battery_capacity_mah: Mapped[int] = mapped_column(Integer, default=12000)
    max_flight_duration_min: Mapped[int] = mapped_column(Integer, default=42)
    status: Mapped[str] = mapped_column(String(32), default="AVAILABLE", index=True)
    # AVAILABLE|ON_MISSION|RETURNING|CHARGING|MAINTENANCE|OFFLINE|EMERGENCY
    battery_pct: Mapped[float] = mapped_column(Float, default=100.0)
    current_lat: Mapped[float] = mapped_column(Float, default=37.4219)
    current_lon: Mapped[float] = mapped_column(Float, default=-122.0840)
    current_alt: Mapped[float] = mapped_column(Float, default=0.0)
    ground_speed_ms: Mapped[float] = mapped_column(Float, default=0.0)
    flight_mode: Mapped[str] = mapped_column(String(32), default="STANDBY")
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    last_heartbeat: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_maintenance_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    missions: Mapped[list["Mission"]] = relationship(back_populates="uav")


class Corridor(Base):
    __tablename__ = "corridors"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(255), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
    length_km: Mapped[float] = mapped_column(Float, default=10.0)
    start_lat: Mapped[float] = mapped_column(Float)
    start_lon: Mapped[float] = mapped_column(Float)
    end_lat: Mapped[float] = mapped_column(Float)
    end_lon: Mapped[float] = mapped_column(Float)
    geometry_wkt: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    assets: Mapped[list["Asset"]] = relationship(back_populates="corridor")


class Asset(Base):
    __tablename__ = "assets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    corridor_id: Mapped[str] = mapped_column(ForeignKey("corridors.id"), index=True)
    asset_code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    category: Mapped[str] = mapped_column(String(64), index=True)
    # TOWER|LINE_SEGMENT|INSULATOR|CONDUCTOR|SUBSTATION
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    elevation_m: Mapped[float] = mapped_column(Float, default=35.0)
    health_status: Mapped[str] = mapped_column(String(32), default="HEALTHY", index=True)
    # HEALTHY|UNDER_OBSERVATION|MINOR_DEFECT|MAJOR_DEFECT|CRITICAL|UNKNOWN
    health_score: Mapped[float] = mapped_column(Float, default=100.0)
    maintenance_priority: Mapped[str] = mapped_column(String(32), default="LOW")
    last_inspection_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    corridor: Mapped["Corridor"] = relationship(back_populates="assets")
    defects: Mapped[list["Defect"]] = relationship(back_populates="asset")


class Mission(Base):
    __tablename__ = "missions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, default="")
    uav_id: Mapped[str] = mapped_column(ForeignKey("uavs.id"), index=True)
    corridor_id: Mapped[str] = mapped_column(ForeignKey("corridors.id"), index=True)
    status: Mapped[str] = mapped_column(String(32), default="PLANNED", index=True)
    # PLANNED|VALIDATED|RUNNING|PAUSED|COMPLETED|ABORTED|FAILED
    priority: Mapped[str] = mapped_column(String(32), default="NORMAL")
    inspection_altitude_m: Mapped[float] = mapped_column(Float, default=45.0)
    max_velocity_ms: Mapped[float] = mapped_column(Float, default=12.0)
    battery_reserve_pct: Mapped[float] = mapped_column(Float, default=20.0)
    obstacle_clearance_m: Mapped[float] = mapped_column(Float, default=8.0)
    camera_config: Mapped[str] = mapped_column(String(128), default="RGB_4K_30FPS + THERMAL_LWIR")
    inspection_interval_m: Mapped[float] = mapped_column(Float, default=50.0)
    rth_lat: Mapped[float] = mapped_column(Float, default=37.4219)
    rth_lon: Mapped[float] = mapped_column(Float, default=-122.0840)
    boundary_json: Mapped[dict] = mapped_column(JSON, default=dict)
    validation_status: Mapped[str] = mapped_column(String(32), default="PENDING")
    validation_errors_json: Mapped[list] = mapped_column(JSON, default=list)
    progress_pct: Mapped[float] = mapped_column(Float, default=0.0)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    uav: Mapped["UAV"] = relationship(back_populates="missions")
    waypoints: Mapped[list["MissionWaypoint"]] = relationship(
        back_populates="mission", cascade="all, delete-orphan", order_by="MissionWaypoint.sequence_index"
    )
    events: Mapped[list["MissionEvent"]] = relationship(
        back_populates="mission", cascade="all, delete-orphan"
    )


class MissionWaypoint(Base):
    __tablename__ = "mission_waypoints"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    mission_id: Mapped[str] = mapped_column(ForeignKey("missions.id", ondelete="CASCADE"), index=True)
    sequence_index: Mapped[int] = mapped_column(Integer)
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    altitude_m: Mapped[float] = mapped_column(Float, default=45.0)
    action_type: Mapped[str] = mapped_column(String(64), default="INSPECT")
    target_asset_id: Mapped[str | None] = mapped_column(ForeignKey("assets.id"), nullable=True)

    mission: Mapped["Mission"] = relationship(back_populates="waypoints")


class MissionEvent(Base):
    __tablename__ = "mission_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    mission_id: Mapped[str] = mapped_column(ForeignKey("missions.id", ondelete="CASCADE"), index=True)
    event_type: Mapped[str] = mapped_column(String(64))
    severity: Mapped[str] = mapped_column(String(32), default="INFO")
    message: Mapped[str] = mapped_column(Text)
    payload_json: Mapped[dict] = mapped_column(JSON, default=dict)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    mission: Mapped["Mission"] = relationship(back_populates="events")


class TelemetryRecord(Base):
    __tablename__ = "telemetry_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    uav_id: Mapped[str] = mapped_column(ForeignKey("uavs.id"), index=True)
    mission_id: Mapped[str | None] = mapped_column(ForeignKey("missions.id"), nullable=True, index=True)
    source_type: Mapped[str] = mapped_column(String(32), default="SIMULATED_MOCK")
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    alt_m: Mapped[float] = mapped_column(Float)
    ground_speed_ms: Mapped[float] = mapped_column(Float)
    vertical_speed_ms: Mapped[float] = mapped_column(Float, default=0.0)
    heading_deg: Mapped[float] = mapped_column(Float, default=0.0)
    roll_deg: Mapped[float] = mapped_column(Float, default=0.0)
    pitch_deg: Mapped[float] = mapped_column(Float, default=0.0)
    yaw_deg: Mapped[float] = mapped_column(Float, default=0.0)
    battery_pct: Mapped[float] = mapped_column(Float)
    battery_voltage: Mapped[float] = mapped_column(Float, default=22.8)
    gps_fix: Mapped[str] = mapped_column(String(32), default="3D_RTK_FIX")
    signal_strength_pct: Mapped[float] = mapped_column(Float, default=96.0)
    flight_mode: Mapped[str] = mapped_column(String(32), default="AUTO_MISSION")
    armed: Mapped[bool] = mapped_column(Boolean, default=True)
    localization_mode: Mapped[str] = mapped_column(String(32), default="GNSS_FIX")
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class Inspection(Base):
    __tablename__ = "inspections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    mission_id: Mapped[str] = mapped_column(ForeignKey("missions.id"), index=True)
    asset_id: Mapped[str] = mapped_column(ForeignKey("assets.id"), index=True)
    uav_id: Mapped[str] = mapped_column(ForeignKey("uavs.id"), index=True)
    inspected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    summary: Mapped[str] = mapped_column(Text, default="")
    overall_condition: Mapped[str] = mapped_column(String(32), default="HEALTHY")
    coverage_pct: Mapped[float] = mapped_column(Float, default=100.0)


class DetectionImage(Base):
    __tablename__ = "detection_images"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    mission_id: Mapped[str | None] = mapped_column(ForeignKey("missions.id"), nullable=True, index=True)
    asset_id: Mapped[str | None] = mapped_column(ForeignKey("assets.id"), nullable=True, index=True)
    uav_id: Mapped[str | None] = mapped_column(ForeignKey("uavs.id"), nullable=True)
    filename: Mapped[str] = mapped_column(String(255))
    storage_path: Mapped[str] = mapped_column(String(512))
    annotated_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    image_type: Mapped[str] = mapped_column(String(32), default="RGB")  # RGB|THERMAL
    width: Mapped[int] = mapped_column(Integer, default=1280)
    height: Mapped[int] = mapped_column(Integer, default=720)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)


class Defect(Base):
    __tablename__ = "defects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    detection_image_id: Mapped[str | None] = mapped_column(
        ForeignKey("detection_images.id"), nullable=True, index=True
    )
    mission_id: Mapped[str | None] = mapped_column(ForeignKey("missions.id"), nullable=True, index=True)
    asset_id: Mapped[str | None] = mapped_column(ForeignKey("assets.id"), nullable=True, index=True)
    uav_id: Mapped[str | None] = mapped_column(ForeignKey("uavs.id"), nullable=True)
    class_label: Mapped[str] = mapped_column(String(64), index=True)
    confidence: Mapped[float] = mapped_column(Float)
    bbox_json: Mapped[list] = mapped_column(JSON, default=list)  # [x1, y1, x2, y2]
    severity: Mapped[str] = mapped_column(String(32), default="MINOR", index=True)
    # MINOR|MAJOR|CRITICAL
    review_status: Mapped[str] = mapped_column(String(32), default="PENDING", index=True)
    # PENDING|CONFIRMED|REJECTED|RESOLVED
    provenance: Mapped[str] = mapped_column(String(32), default="DEMO_SYNTHETIC")
    # MODEL_INFERENCE|DEMO_SYNTHETIC
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    operator_remarks: Mapped[str] = mapped_column(Text, default="")
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    asset: Mapped["Asset | None"] = relationship(back_populates="defects")


class AIModel(Base):
    __tablename__ = "ai_models"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(128), unique=True)
    framework: Mapped[str] = mapped_column(String(64), default="Ultralytics YOLO")
    task_type: Mapped[str] = mapped_column(String(64), default="Object Detection")
    description: Mapped[str] = mapped_column(Text, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    versions: Mapped[list["ModelVersion"]] = relationship(
        back_populates="model", cascade="all, delete-orphan"
    )


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    model_id: Mapped[str] = mapped_column(ForeignKey("ai_models.id", ondelete="CASCADE"), index=True)
    version: Mapped[str] = mapped_column(String(64))
    weights_path: Mapped[str] = mapped_column(String(512), default="")
    format: Mapped[str] = mapped_column(String(32), default="pt")  # pt|onnx|tensorrt
    class_mapping_json: Mapped[dict] = mapped_column(JSON, default=dict)
    metrics_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="REGISTERED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    model: Mapped["AIModel"] = relationship(back_populates="versions")


class SafetyRule(Base):
    __tablename__ = "safety_rules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    rule_code: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(128))
    category: Mapped[str] = mapped_column(String(64))  # BOUNDARY|BATTERY|COMMUNICATION|NAVIGATION
    threshold_value: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(32))
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=True)
    description: Mapped[str] = mapped_column(Text, default="")


class SafetyEvent(Base):
    __tablename__ = "safety_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    rule_id: Mapped[str | None] = mapped_column(ForeignKey("safety_rules.id"), nullable=True)
    mission_id: Mapped[str | None] = mapped_column(ForeignKey("missions.id"), nullable=True, index=True)
    uav_id: Mapped[str | None] = mapped_column(ForeignKey("uavs.id"), nullable=True)
    validation_result: Mapped[str] = mapped_column(String(32), index=True)
    # APPROVED|REJECTED|REQUIRES_REPLANNING|EMERGENCY_ACTION
    reason: Mapped[str] = mapped_column(Text)
    recommended_action: Mapped[str] = mapped_column(Text, default="")
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class NavigationEvent(Base):
    __tablename__ = "navigation_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    mission_id: Mapped[str | None] = mapped_column(ForeignKey("missions.id"), nullable=True, index=True)
    uav_id: Mapped[str | None] = mapped_column(ForeignKey("uavs.id"), nullable=True)
    event_type: Mapped[str] = mapped_column(String(64))
    localization_mode: Mapped[str] = mapped_column(String(32), default="GNSS_FIX")
    confidence: Mapped[float] = mapped_column(Float, default=0.98)
    original_path_json: Mapped[list] = mapped_column(JSON, default=list)
    replanned_path_json: Mapped[list] = mapped_column(JSON, default=list)
    obstacle_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class SimulationScenario(Base):
    __tablename__ = "simulation_scenarios"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(255), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
    corridor_id: Mapped[str] = mapped_column(ForeignKey("corridors.id"))
    config_json: Mapped[dict] = mapped_column(JSON, default=dict)
    is_deterministic: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SimulationRun(Base):
    __tablename__ = "simulation_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    scenario_id: Mapped[str] = mapped_column(ForeignKey("simulation_scenarios.id"))
    mission_id: Mapped[str | None] = mapped_column(ForeignKey("missions.id"), nullable=True)
    adapter_type: Mapped[str] = mapped_column(String(32), default="SIMULATED_MOCK")
    status: Mapped[str] = mapped_column(String(32), default="IDLE")
    current_stage: Mapped[int] = mapped_column(Integer, default=0)
    stage_name: Mapped[str] = mapped_column(String(128), default="Idle")
    elapsed_s: Mapped[float] = mapped_column(Float, default=0.0)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class MaintenanceRecord(Base):
    __tablename__ = "maintenance_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    uav_id: Mapped[str | None] = mapped_column(ForeignKey("uavs.id"), nullable=True)
    asset_id: Mapped[str | None] = mapped_column(ForeignKey("assets.id"), nullable=True)
    record_type: Mapped[str] = mapped_column(String(64))
    description: Mapped[str] = mapped_column(Text)
    performed_by: Mapped[str] = mapped_column(String(128), default="Field Engineering Team")
    performed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    status: Mapped[str] = mapped_column(String(32), default="COMPLETED")


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    mission_id: Mapped[str] = mapped_column(ForeignKey("missions.id"), index=True)
    title: Mapped[str] = mapped_column(String(255))
    format: Mapped[str] = mapped_column(String(16), default="PDF")  # PDF|CSV
    file_path: Mapped[str] = mapped_column(String(512))
    summary_json: Mapped[dict] = mapped_column(JSON, default=dict)
    generated_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(128))
    resource_type: Mapped[str] = mapped_column(String(64))
    resource_id: Mapped[str] = mapped_column(String(64), default="")
    details_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
