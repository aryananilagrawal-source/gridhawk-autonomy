from datetime import datetime, timezone
import math
from sqlalchemy.orm import Session

from app.models.entities import Mission, SafetyEvent, SafetyRule, UAV
from app.schemas.common import SafetyValidateIn, SafetyValidationResult


def _point_in_polygon(lat: float, lon: float, polygon: list[list[float]]) -> bool:
    """Ray-casting point-in-polygon check for [lat, lon] rings."""
    if len(polygon) < 3:
        return False
    inside = False
    j = len(polygon) - 1
    for i in range(len(polygon)):
        xi, yi = polygon[i][0], polygon[i][1]
        xj, yj = polygon[j][0], polygon[j][1]
        if ((yi > lon) != (yj > lon)) and (lat < (xj - xi) * (lon - yi) / ((yj - yi) or 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


class SafetyService:
    """Deterministic safety validation layer. Cannot be bypassed by AI modules."""

    def get_rules(self, db: Session) -> list[SafetyRule]:
        return db.query(SafetyRule).order_by(SafetyRule.category, SafetyRule.rule_code).all()

    def _rule_map(self, db: Session) -> dict[str, SafetyRule]:
        return {r.rule_code: r for r in self.get_rules(db)}

    def validate_action(self, db: Session, req: SafetyValidateIn) -> SafetyValidationResult:
        rules = self._rule_map(db)
        now = datetime.now(timezone.utc)

        max_alt = rules.get("SAFE_MAX_ALT").threshold_value if "SAFE_MAX_ALT" in rules else 120.0
        min_clear = rules.get("SAFE_MIN_CLEARANCE").threshold_value if "SAFE_MIN_CLEARANCE" in rules else 5.0
        min_bat_rth = rules.get("SAFE_MIN_BATTERY_RTH").threshold_value if "SAFE_MIN_BATTERY_RTH" in rules else 20.0
        crit_bat = rules.get("SAFE_CRIT_BATTERY").threshold_value if "SAFE_CRIT_BATTERY" in rules else 12.0
        comms_timeout = rules.get("SAFE_COMMS_TIMEOUT").threshold_value if "SAFE_COMMS_TIMEOUT" in rules else 5.0
        min_loc = rules.get("SAFE_MIN_LOC_CONF").threshold_value if "SAFE_MIN_LOC_CONF" in rules else 0.60

        def _record(result: str, code: str, reason: str, action: str) -> SafetyValidationResult:
            rule = rules.get(code)
            evt = SafetyEvent(
                rule_id=rule.id if rule else None,
                mission_id=req.mission_id,
                uav_id=req.uav_id,
                validation_result=result,
                reason=reason,
                recommended_action=action,
                timestamp=now,
            )
            db.add(evt)
            db.commit()
            return SafetyValidationResult(
                validation_result=result,
                rule_id=rule.id if rule else None,
                rule_code=code,
                rule_description=rule.description if rule else code,
                reason=reason,
                recommended_action=action,
                timestamp=now,
            )

        if req.battery_pct <= crit_bat:
            return _record(
                "EMERGENCY_ACTION",
                "SAFE_CRIT_BATTERY",
                f"Battery at {req.battery_pct:.1f}% <= critical threshold {crit_bat:.1f}%.",
                "Initiate immediate controlled emergency landing.",
            )

        if req.battery_pct <= min_bat_rth:
            return _record(
                "EMERGENCY_ACTION",
                "SAFE_MIN_BATTERY_RTH",
                f"Battery at {req.battery_pct:.1f}% <= RTH reserve {min_bat_rth:.1f}%.",
                "Abort inspection and trigger deterministic Return-to-Home (RTH).",
            )

        if not req.within_geofence:
            return _record(
                "REJECTED",
                "SAFE_MAX_ALT",
                "Proposed trajectory exits authorized mission geofence.",
                "Reject route and hold position inside corridor boundary.",
            )

        if req.proposed_altitude_m > max_alt or req.proposed_altitude_m < 5.0:
            return _record(
                "REJECTED",
                "SAFE_MAX_ALT",
                f"Proposed altitude {req.proposed_altitude_m:.1f}m violates envelope [5.0m, {max_alt:.1f}m].",
                "Clamp altitude within authorized corridor envelope.",
            )

        if req.comms_latency_ms > comms_timeout * 1000.0:
            return _record(
                "EMERGENCY_ACTION",
                "SAFE_COMMS_TIMEOUT",
                f"Telemetry heartbeat latency {req.comms_latency_ms:.0f}ms exceeds {comms_timeout:.1f}s timeout.",
                "Enter deterministic Safe-Hold and prepare RTH.",
            )

        if req.localization_confidence < min_loc:
            return _record(
                "REQUIRES_REPLANNING",
                "SAFE_MIN_LOC_CONF",
                f"Localization confidence {req.localization_confidence:.2f} below {min_loc:.2f}.",
                "Switch to VIO/SLAM fallback or enter Safe-Hold until localization recovers.",
            )

        if req.obstacle_distance_m < min_clear:
            return _record(
                "REQUIRES_REPLANNING",
                "SAFE_MIN_CLEARANCE",
                f"Obstacle distance {req.obstacle_distance_m:.1f}m violates {min_clear:.1f}m clearance.",
                "Request local A*/RRT* avoidance replanning around obstacle.",
            )

        return _record(
            "APPROVED",
            "SAFE_MIN_CLEARANCE",
            "All deterministic boundary, battery, comms, localization, and clearance checks passed.",
            "Proceed with authorized flight segment.",
        )

    def validate_mission_preflight(self, db: Session, mission: Mission) -> tuple[bool, list[str]]:
        errors: list[str] = []
        rules = self._rule_map(db)
        max_alt = rules.get("SAFE_MAX_ALT").threshold_value if "SAFE_MAX_ALT" in rules else 120.0
        min_clear = rules.get("SAFE_MIN_CLEARANCE").threshold_value if "SAFE_MIN_CLEARANCE" in rules else 5.0

        uav = db.query(UAV).filter(UAV.id == mission.uav_id).first()
        if not uav:
            errors.append("Assigned UAV does not exist.")
        elif uav.status in ("MAINTENANCE", "OFFLINE", "EMERGENCY"):
            errors.append(f"UAV {uav.callsign} is in '{uav.status}' state and cannot launch.")
        elif uav.battery_pct < mission.battery_reserve_pct + 15.0:
            errors.append(f"UAV battery ({uav.battery_pct:.1f}%) insufficient for reserve ({mission.battery_reserve_pct:.1f}% + 15% margin).")

        if len(mission.waypoints) < 2:
            errors.append("Mission requires at least 2 waypoints to define a valid inspection route.")

        if mission.inspection_altitude_m > max_alt or mission.inspection_altitude_m < 10.0:
            errors.append(f"Inspection altitude {mission.inspection_altitude_m}m outside safe range [10m, {max_alt}m].")

        if mission.obstacle_clearance_m < min_clear:
            errors.append(f"Obstacle clearance {mission.obstacle_clearance_m}m is below mandatory minimum {min_clear}m.")

        if mission.rth_lat == 0.0 and mission.rth_lon == 0.0:
            errors.append("Valid Return-to-Home (RTH) coordinates are required.")

        # Polygon No-Fly Zone (NFZ) & Geofence check
        boundary = mission.boundary_json or {}
        nfzs = boundary.get("no_fly_zones", [])
        geofence = boundary.get("geofence_polygon", [])
        for wp in mission.waypoints:
            for idx, nfz in enumerate(nfzs):
                if _point_in_polygon(wp.lat, wp.lon, nfz):
                    errors.append(f"Waypoint #{wp.sequence_index + 1} intrudes into No-Fly Zone #{idx + 1}.")
            if geofence and not _point_in_polygon(wp.lat, wp.lon, geofence):
                errors.append(f"Waypoint #{wp.sequence_index + 1} exits authorized geofence polygon.")

        # Route distance vs UAV endurance energy-margin check
        if uav and len(mission.waypoints) >= 2:
            total_m = sum(
                _haversine_m(
                    mission.waypoints[i].lat,
                    mission.waypoints[i].lon,
                    mission.waypoints[i + 1].lat,
                    mission.waypoints[i + 1].lon,
                )
                for i in range(len(mission.waypoints) - 1)
            )
            est_flight_min = (total_m / max(1.0, mission.max_velocity_ms)) / 60.0
            usable_min = uav.max_flight_duration_min * ((uav.battery_pct - mission.battery_reserve_pct) / 100.0)
            if est_flight_min > usable_min:
                errors.append(
                    f"Estimated route duration ({est_flight_min:.1f} min) exceeds usable UAV endurance ({usable_min:.1f} min)."
                )

        is_valid = len(errors) == 0
        mission.validation_status = "APPROVED" if is_valid else "REJECTED"
        mission.validation_errors_json = errors
        if is_valid and mission.status == "PLANNED":
            mission.status = "VALIDATED"

        db.add(
            SafetyEvent(
                mission_id=mission.id,
                uav_id=mission.uav_id,
                validation_result="APPROVED" if is_valid else "REJECTED",
                reason="Pre-flight mission validation passed." if is_valid else "; ".join(errors),
                recommended_action="Ready for simulation launch" if is_valid else "Resolve validation errors",
            )
        )
        db.commit()
        return is_valid, errors


safety_service = SafetyService()
