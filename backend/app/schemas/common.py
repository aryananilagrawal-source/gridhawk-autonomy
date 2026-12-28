from datetime import datetime
from typing import Any
from pydantic import BaseModel, EmailStr, Field


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserOut"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=6, max_length=128)
    role: str = "OPERATOR"


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class UAVCreate(BaseModel):
    callsign: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=2, max_length=128)
    model: str = Field(min_length=2, max_length=128)
    uav_type: str = "Quadrotor Inspection"
    battery_capacity_mah: int = Field(default=12000, ge=1000, le=100000)
    max_flight_duration_min: int = Field(default=42, ge=5, le=300)
    status: str = "AVAILABLE"
    current_lat: float = 37.4219
    current_lon: float = -122.0840
    current_alt: float = 0.0
    is_simulated: bool = True


class UAVUpdate(BaseModel):
    name: str | None = None
    model: str | None = None
    status: str | None = None
    battery_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    flight_mode: str | None = None


class UAVOut(BaseModel):
    id: str
    callsign: str
    name: str
    model: str
    uav_type: str
    battery_capacity_mah: int
    max_flight_duration_min: int
    status: str
    battery_pct: float
    current_lat: float
    current_lon: float
    current_alt: float
    ground_speed_ms: float
    flight_mode: str
    is_simulated: bool
    last_heartbeat: datetime
    last_maintenance_at: datetime | None

    model_config = {"from_attributes": True}


class WaypointIn(BaseModel):
    sequence_index: int = Field(ge=0)
    lat: float = Field(ge=-90.0, le=90.0)
    lon: float = Field(ge=-180.0, le=180.0)
    altitude_m: float = Field(default=45.0, ge=5.0, le=400.0)
    action_type: str = "INSPECT"
    target_asset_id: str | None = None


class WaypointOut(WaypointIn):
    id: str
    mission_id: str
    model_config = {"from_attributes": True}


class MissionCreate(BaseModel):
    name: str = Field(min_length=3, max_length=255)
    description: str = ""
    uav_id: str
    corridor_id: str
    priority: str = "NORMAL"
    inspection_altitude_m: float = Field(default=45.0, ge=10.0, le=150.0)
    max_velocity_ms: float = Field(default=12.0, ge=1.0, le=25.0)
    battery_reserve_pct: float = Field(default=20.0, ge=10.0, le=50.0)
    obstacle_clearance_m: float = Field(default=8.0, ge=2.0, le=50.0)
    camera_config: str = "RGB_4K_30FPS + THERMAL_LWIR"
    inspection_interval_m: float = 50.0
    rth_lat: float = 37.4219
    rth_lon: float = -122.0840
    boundary_json: dict[str, Any] = Field(default_factory=dict)
    waypoints: list[WaypointIn] = Field(default_factory=list)


class MissionUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    priority: str | None = None
    inspection_altitude_m: float | None = None
    max_velocity_ms: float | None = None
    battery_reserve_pct: float | None = None
    obstacle_clearance_m: float | None = None
    waypoints: list[WaypointIn] | None = None


class MissionOut(BaseModel):
    id: str
    name: str
    description: str
    uav_id: str
    corridor_id: str
    status: str
    priority: str
    inspection_altitude_m: float
    max_velocity_ms: float
    battery_reserve_pct: float
    obstacle_clearance_m: float
    camera_config: str
    inspection_interval_m: float
    rth_lat: float
    rth_lon: float
    boundary_json: dict[str, Any]
    validation_status: str
    validation_errors_json: list[str]
    progress_pct: float
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    waypoints: list[WaypointOut] = []

    model_config = {"from_attributes": True}


class AssetCreate(BaseModel):
    corridor_id: str
    asset_code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=2, max_length=255)
    category: str = "TOWER"
    lat: float
    lon: float
    elevation_m: float = 35.0
    health_status: str = "HEALTHY"
    health_score: float = 100.0
    maintenance_priority: str = "LOW"
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class AssetOut(BaseModel):
    id: str
    corridor_id: str
    asset_code: str
    name: str
    category: str
    lat: float
    lon: float
    elevation_m: float
    health_status: str
    health_score: float
    maintenance_priority: str
    last_inspection_at: datetime | None
    metadata_json: dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}


class DefectReviewIn(BaseModel):
    review_status: str  # CONFIRMED|REJECTED|RESOLVED|PENDING
    severity: str | None = None
    operator_remarks: str | None = None


class DefectOut(BaseModel):
    id: str
    detection_image_id: str | None
    mission_id: str | None
    asset_id: str | None
    uav_id: str | None
    class_label: str
    confidence: float
    bbox_json: list[float]
    severity: str
    review_status: str
    provenance: str
    lat: float | None
    lon: float | None
    operator_remarks: str
    detected_at: datetime
    resolved_at: datetime | None

    model_config = {"from_attributes": True}


class SafetyValidateIn(BaseModel):
    mission_id: str | None = None
    uav_id: str | None = None
    proposed_altitude_m: float = 45.0
    battery_pct: float = 85.0
    obstacle_distance_m: float = 25.0
    localization_confidence: float = 0.96
    comms_latency_ms: float = 45.0
    within_geofence: bool = True
    action_type: str = "CONTINUE_MISSION"


class SafetyValidationResult(BaseModel):
    validation_result: str
    rule_id: str | None = None
    rule_code: str
    rule_description: str
    reason: str
    recommended_action: str
    timestamp: datetime


class SafetyRuleUpdate(BaseModel):
    threshold_value: float


class PlanRouteIn(BaseModel):
    planner: str = "ASTAR"  # ASTAR|RRT_STAR
    start: list[float]  # [lat, lon]
    goal: list[float]  # [lat, lon]
    obstacles: list[dict[str, Any]] = Field(default_factory=list)
    clearance_m: float = 8.0


class ReportGenerateIn(BaseModel):
    mission_id: str
    format: str = "PDF"  # PDF|CSV
    title: str | None = None
