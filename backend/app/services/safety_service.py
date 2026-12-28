from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.models.entities import Mission, SafetyEvent, SafetyRule, UAV
from app.schemas.common import SafetyValidateIn, SafetyValidationResult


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
