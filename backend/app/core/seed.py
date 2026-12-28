from datetime import datetime, timedelta, timezone
from pathlib import Path
import cv2
import numpy as np
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.core.storage import storage
from app.models.entities import (
    AIModel,
    Asset,
    Corridor,
    Defect,
    DetectionImage,
    Inspection,
    MaintenanceRecord,
    Mission,
    MissionEvent,
    MissionWaypoint,
    ModelVersion,
    NavigationEvent,
    SafetyEvent,
    SafetyRule,
    SimulationScenario,
    TelemetryRecord,
    UAV,
    User,
)


def _create_synthetic_inspection_image(filename: str, label: str, bbox: list[int], color: tuple[int, int, int]) -> tuple[str, str]:
    """Generates a deterministic synthetic inspection frame & annotated frame for demonstration."""
    img = np.zeros((480, 720, 3), dtype=np.uint8)
    img[:] = (22, 30, 44)
    # Draw stylized transmission tower / conductor lines
    cv2.line(img, (80, 420), (220, 80), (140, 160, 185), 4)
    cv2.line(img, (340, 420), (220, 80), (140, 160, 185), 4)
    cv2.line(img, (120, 200), (320, 200), (150, 170, 195), 3)
    cv2.line(img, (0, 160), (720, 175), (190, 210, 230), 2)
    cv2.line(img, (0, 240), (720, 255), (190, 210, 230), 2)
    # Draw synthetic anomaly region inside bbox
    x1, y1, x2, y2 = bbox
    cv2.rectangle(img, (x1 + 8, y1 + 8), (x2 - 8, y2 - 8), color, -1)
    cv2.putText(img, "SYNTHETIC DEMO FRAME", (16, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (141, 156, 177), 1)

    _, raw_buf = cv2.imencode(".jpg", img)
    raw_path = storage.save_bytes("images", filename, raw_buf.tobytes())

    annotated = img.copy()
    cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
    cv2.putText(annotated, label, (x1, max(20, y1 - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)
    _, ann_buf = cv2.imencode(".jpg", annotated)
    ann_path = storage.save_bytes("annotated", f"ann_{filename}", ann_buf.tobytes())
    return raw_path, ann_path


def seed_database(db: Session) -> None:
    if db.query(User).first() is not None:
        return

    now = datetime.now(timezone.utc)

    # 1. Users
    admin = User(
        email="admin@aerogrid.io",
        full_name="Dr. Elena Vance (Chief Robotics Architect)",
        hashed_password=hash_password("AeroGridAdmin2026!"),
        role="ADMIN",
    )
    operator = User(
        email="operator@aerogrid.io",
        full_name="Marcus Chen (Flight Operations Lead)",
        hashed_password=hash_password("AeroGrid2026!"),
        role="OPERATOR",
    )
    analyst = User(
        email="analyst@aerogrid.io",
        full_name="Priya Nair (Grid Reliability Analyst)",
        hashed_password=hash_password("AeroGridAnalyst2026!"),
        role="ANALYST",
    )
    db.add_all([admin, operator, analyst])
    db.flush()

    # 2. Corridor: Transmission Corridor Alpha – 10 KM Inspection
    corridor = Corridor(
        name="Transmission Corridor Alpha – 10 KM Inspection",
        description="230 kV high-voltage double-circuit transmission corridor spanning 10.0 km across foothill terrain with 12 primary lattice towers and substation termination.",
        length_km=10.0,
        start_lat=37.4219,
        start_lon=-122.0840,
        end_lat=37.5019,
        end_lon=-122.0340,
        geometry_wkt="LINESTRING(-122.0840 37.4219, -122.0340 37.5019)",
    )
    db.add(corridor)
    db.flush()

    # 3. UAV Fleet (4 simulated UAVs)
    uav_alpha = UAV(
        callsign="AG-HAWK-01",
        name="AeroHawk X500 Alpha",
        model="PX4-X500-Inspection",
        uav_type="Quadrotor Long-Endurance",
        battery_capacity_mah=16000,
        max_flight_duration_min=48,
        status="AVAILABLE",
        battery_pct=98.0,
        current_lat=37.4219,
        current_lon=-122.0840,
        current_alt=0.0,
        ground_speed_ms=0.0,
        flight_mode="STANDBY",
        is_simulated=True,
        last_maintenance_at=now - timedelta(days=4),
    )
    uav_beta = UAV(
        callsign="AG-FALCON-02",
        name="Falcon-V2 Thermal",
        model="Matrice-Sim-350",
        uav_type="Hexacopter Dual-EO/IR",
        battery_capacity_mah=22000,
        max_flight_duration_min=55,
        status="CHARGING",
        battery_pct=74.0,
        current_lat=37.4222,
        current_lon=-122.0835,
        current_alt=0.0,
        ground_speed_ms=0.0,
        flight_mode="DOCK_CHARGING",
        is_simulated=True,
        last_maintenance_at=now - timedelta(days=9),
    )
    uav_gamma = UAV(
        callsign="AG-OSPREY-03",
        name="Osprey LiDAR Scout",
        model="PX4-VTOL-Scout",
        uav_type="VTOL Corridor Mapper",
        battery_capacity_mah=18000,
        max_flight_duration_min=65,
        status="AVAILABLE",
        battery_pct=94.0,
        current_lat=37.4215,
        current_lon=-122.0845,
        current_alt=0.0,
        ground_speed_ms=0.0,
        flight_mode="STANDBY",
        is_simulated=True,
        last_maintenance_at=now - timedelta(days=2),
    )
    uav_delta = UAV(
        callsign="AG-KESTREL-04",
        name="Kestrel-04 Reserve",
        model="PX4-X500-Inspection",
        uav_type="Quadrotor Inspection",
        battery_capacity_mah=12000,
        max_flight_duration_min=38,
        status="MAINTENANCE",
        battery_pct=42.0,
        current_lat=37.4210,
        current_lon=-122.0850,
        current_alt=0.0,
        ground_speed_ms=0.0,
        flight_mode="MAINTENANCE_LOCK",
        is_simulated=True,
        last_maintenance_at=now - timedelta(days=32),
    )
    db.add_all([uav_alpha, uav_beta, uav_gamma, uav_delta])
    db.flush()

    # 4. Assets along the 10 km corridor (10 Towers + 1 Substation + 1 Line Segment)
    assets: list[Asset] = []
    health_cycle = [
        ("HEALTHY", 97.0, "LOW"),
        ("MINOR_DEFECT", 78.0, "MEDIUM"),
        ("HEALTHY", 95.0, "LOW"),
        ("MAJOR_DEFECT", 58.0, "HIGH"),
        ("HEALTHY", 94.0, "LOW"),
        ("CRITICAL", 32.0, "CRITICAL"),
        ("UNDER_OBSERVATION", 82.0, "MEDIUM"),
        ("HEALTHY", 96.0, "LOW"),
        ("MINOR_DEFECT", 74.0, "MEDIUM"),
        ("HEALTHY", 98.0, "LOW"),
    ]
    for idx in range(10):
        frac = idx / 9.0
        lat = 37.4219 + frac * (37.5019 - 37.4219)
        lon = -122.0840 + frac * (-122.0340 - (-122.0840))
        h_status, h_score, m_prio = health_cycle[idx]
        tower = Asset(
            corridor_id=corridor.id,
            asset_code=f"TWR-ALPHA-{idx + 1:02d}",
            name=f"230kV Lattice Tower #{idx + 1:02d}",
            category="TOWER",
            lat=round(lat, 6),
            lon=round(lon, 6),
            elevation_m=38.0 + (idx % 4) * 6.0,
            health_status=h_status,
            health_score=h_score,
            maintenance_priority=m_prio,
            last_inspection_at=now - timedelta(days=6),
            metadata_json={"voltage_kv": 230, "structure_height_m": 42.0, "km_marker": round(frac * 10.0, 2)},
        )
        assets.append(tower)

    substation = Asset(
        corridor_id=corridor.id,
        asset_code="SUB-ALPHA-NORTH",
        name="Alpha North 230kV Substation",
        category="SUBSTATION",
        lat=37.5025,
        lon=-122.0335,
        elevation_m=44.0,
        health_status="UNDER_OBSERVATION",
        health_score=84.0,
        maintenance_priority="MEDIUM",
        last_inspection_at=now - timedelta(days=6),
        metadata_json={"voltage_kv": 230, "transformers": 4, "km_marker": 10.0},
    )
    conductor_seg = Asset(
        corridor_id=corridor.id,
        asset_code="COND-SPAN-04-06",
        name="Conductor Span TWR-04 to TWR-06",
        category="CONDUCTOR",
        lat=37.4574,
        lon=-122.0618,
        elevation_m=40.0,
        health_status="MAJOR_DEFECT",
        health_score=61.0,
        maintenance_priority="HIGH",
        last_inspection_at=now - timedelta(days=6),
        metadata_json={"span_length_m": 1110, "conductor_type": "ACSR Drake"},
    )
    assets.extend([substation, conductor_seg])
    db.add_all(assets)
    db.flush()

    # 5. Historical Completed Mission + Planned 10km Demo Mission
    completed_mission = Mission(
        name="Alpha Corridor Baseline Inspection #01",
        description="Completed 10 km autonomous baseline inspection of Transmission Corridor Alpha.",
        uav_id=uav_alpha.id,
        corridor_id=corridor.id,
        status="COMPLETED",
        priority="HIGH",
        inspection_altitude_m=48.0,
        max_velocity_ms=12.0,
        battery_reserve_pct=20.0,
        obstacle_clearance_m=8.0,
        rth_lat=37.4219,
        rth_lon=-122.0840,
        validation_status="APPROVED",
        progress_pct=100.0,
        started_at=now - timedelta(days=6, hours=2),
        completed_at=now - timedelta(days=6, hours=1, minutes=22),
    )
    demo_mission = Mission(
        name="Transmission Corridor Alpha – 10 KM Inspection",
        description="Primary 10 km autonomous inspection mission with obstacle avoidance, GNSS-denied VIO fallback, and AI defect detection.",
        uav_id=uav_alpha.id,
        corridor_id=corridor.id,
        status="VALIDATED",
        priority="HIGH",
        inspection_altitude_m=50.0,
        max_velocity_ms=14.0,
        battery_reserve_pct=20.0,
        obstacle_clearance_m=10.0,
        rth_lat=37.4219,
        rth_lon=-122.0840,
        validation_status="APPROVED",
        progress_pct=0.0,
    )
    scheduled_mission = Mission(
        name="Thermal Hotspot Follow-up — Span 04-06",
        description="Scheduled LWIR thermal verification of conductor splice on Span 04-06.",
        uav_id=uav_gamma.id,
        corridor_id=corridor.id,
        status="PLANNED",
        priority="CRITICAL",
        inspection_altitude_m=42.0,
        max_velocity_ms=10.0,
        battery_reserve_pct=25.0,
        obstacle_clearance_m=10.0,
        rth_lat=37.4219,
        rth_lon=-122.0840,
        validation_status="PENDING",
        progress_pct=0.0,
    )
    db.add_all([completed_mission, demo_mission, scheduled_mission])
    db.flush()

    # Waypoints for demo_mission
    for idx, asset in enumerate(assets[:10]):
        db.add(
            MissionWaypoint(
                mission_id=demo_mission.id,
                sequence_index=idx,
                lat=asset.lat,
                lon=asset.lon,
                altitude_m=50.0,
                action_type="INSPECT_TOWER",
                target_asset_id=asset.id,
            )
        )
        db.add(
            MissionWaypoint(
                mission_id=completed_mission.id,
                sequence_index=idx,
                lat=asset.lat,
                lon=asset.lon,
                altitude_m=48.0,
                action_type="INSPECT_TOWER",
                target_asset_id=asset.id,
            )
        )

    # 6. Historical Inspections & Synthetic Defects
    defect_specs = [
        ("damaged_insulator", 0.91, "CRITICAL", assets[5], [210, 140, 320, 230], (60, 80, 240), "Synthetic demo: shattered ceramic disc on phase B suspension string."),
        ("corroded_conductor", 0.86, "MAJOR", assets[3], [140, 155, 420, 195], (60, 180, 245), "Synthetic demo: surface oxidation along ACSR strand."),
        ("vegetation_encroachment", 0.88, "MAJOR", assets[6], [420, 240, 620, 410], (75, 210, 170), "Synthetic demo: eucalyptus canopy within 4.2m of lower conductor."),
        ("tower_structural_damage", 0.79, "MINOR", assets[1], [190, 210, 290, 340], (75, 184, 245), "Synthetic demo: minor cross-arm gusset plate corrosion."),
        ("thermal_hotspot", 0.93, "CRITICAL", assets[11], [310, 150, 390, 220], (64, 100, 239), "Synthetic demo (uncalibrated): elevated splice thermal signature."),
    ]
    for i, (cls_label, conf, sev, asset, bbox, color, remarks) in enumerate(defect_specs):
        raw_p, ann_p = _create_synthetic_inspection_image(f"demo_defect_{i+1}.jpg", f"{cls_label} {conf:.2f}", bbox, color)
        img_rec = DetectionImage(
            mission_id=completed_mission.id,
            asset_id=asset.id,
            uav_id=uav_alpha.id,
            filename=f"demo_defect_{i+1}.jpg",
            storage_path=raw_p,
            annotated_path=ann_p,
            image_type="THERMAL" if cls_label == "thermal_hotspot" else "RGB",
            width=720,
            height=480,
            captured_at=now - timedelta(days=6, hours=1, minutes=40 - i * 5),
            metadata_json={"synthetic": True, "camera": "Demo EO/IR"},
        )
        db.add(img_rec)
        db.flush()

        db.add(
            Defect(
                detection_image_id=img_rec.id,
                mission_id=completed_mission.id,
                asset_id=asset.id,
                uav_id=uav_alpha.id,
                class_label=cls_label,
                confidence=conf,
                bbox_json=bbox,
                severity=sev,
                review_status="CONFIRMED" if i < 3 else "PENDING",
                provenance="DEMO_SYNTHETIC",
                lat=asset.lat,
                lon=asset.lon,
                operator_remarks=remarks,
                detected_at=now - timedelta(days=6, hours=1, minutes=40 - i * 5),
            )
        )
        db.add(
            Inspection(
                mission_id=completed_mission.id,
                asset_id=asset.id,
                uav_id=uav_alpha.id,
                inspected_at=now - timedelta(days=6, hours=1, minutes=40 - i * 5),
                summary=remarks,
                overall_condition=asset.health_status,
                coverage_pct=100.0,
            )
        )

    # 7. Safety Rules (Mandatory Deterministic Guardrails)
    rules = [
        SafetyRule(rule_code="SAFE_MAX_ALT", name="Maximum Flight Altitude", category="BOUNDARY", threshold_value=120.0, unit="m", is_mandatory=True, description="Maximum permitted AGL altitude for corridor operations."),
        SafetyRule(rule_code="SAFE_MIN_CLEARANCE", name="Minimum Obstacle Clearance", category="BOUNDARY", threshold_value=5.0, unit="m", is_mandatory=True, description="Minimum horizontal/vertical separation from obstacles and energized conductors."),
        SafetyRule(rule_code="SAFE_MIN_BATTERY_RTH", name="Return-to-Home Battery Reserve", category="BATTERY", threshold_value=20.0, unit="%", is_mandatory=True, description="Triggers deterministic RTH when battery drops below threshold."),
        SafetyRule(rule_code="SAFE_CRIT_BATTERY", name="Critical Battery Emergency Land", category="BATTERY", threshold_value=12.0, unit="%", is_mandatory=True, description="Triggers immediate controlled emergency landing."),
        SafetyRule(rule_code="SAFE_COMMS_TIMEOUT", name="Heartbeat Timeout", category="COMMUNICATION", threshold_value=5.0, unit="s", is_mandatory=True, description="Triggers safe-hold / RTH on telemetry link loss."),
        SafetyRule(rule_code="SAFE_MIN_LOC_CONF", name="Minimum Localization Confidence", category="NAVIGATION", threshold_value=0.60, unit="ratio", is_mandatory=True, description="Requires safe hold or replanning if VIO/SLAM/GNSS confidence falls below threshold."),
    ]
    db.add_all(rules)
    db.flush()

    db.add_all([
        SafetyEvent(rule_id=rules[1].id, mission_id=completed_mission.id, uav_id=uav_alpha.id, validation_result="REQUIRES_REPLANNING", reason="Detected vegetation obstacle 6.8m ahead of planned trajectory.", recommended_action="Execute local A* lateral offset (+12m)", timestamp=now - timedelta(days=6, hours=1, minutes=35)),
        SafetyEvent(rule_id=rules[0].id, mission_id=completed_mission.id, uav_id=uav_alpha.id, validation_result="APPROVED", reason="Replanned trajectory altitude 52.0m within 120.0m envelope.", recommended_action="Continue mission", timestamp=now - timedelta(days=6, hours=1, minutes=34)),
    ])

    db.add(
        NavigationEvent(
            mission_id=completed_mission.id,
            uav_id=uav_alpha.id,
            event_type="LOCAL_REPLAN_OBSTACLE",
            localization_mode="GNSS_FIX",
            confidence=0.97,
            original_path_json=[[37.4574, -122.0618], [37.4663, -122.0562]],
            replanned_path_json=[[37.4574, -122.0618], [37.4618, -122.0580], [37.4663, -122.0562]],
            obstacle_json={"type": "Tree Canopy", "lat": 37.4615, "lon": -122.0591, "radius_m": 12.0},
            timestamp=now - timedelta(days=6, hours=1, minutes=35),
        )
    )

    # 8. AI Models
    yolo_model = AIModel(
        name="AeroGrid-PowerLine-YOLOv8n",
        framework="Ultralytics YOLO",
        task_type="Infrastructure Defect Detection",
        description="10-class power-line defect detector. Requires custom trained .pt weights; runs explicit DEMO_SYNTHETIC adapter when weights are absent.",
        is_active=True,
    )
    db.add(yolo_model)
    db.flush()
    db.add(
        ModelVersion(
            model_id=yolo_model.id,
            version="v0.1.0-demo-adapter",
            weights_path="../ai-engine/models/weights/powerline_yolov8n.pt",
            format="pt",
            class_mapping_json={str(i): c for i, c in enumerate([
                "damaged_insulator", "cracked_insulator", "corroded_conductor", "broken_conductor",
                "loose_damaged_hardware", "tower_structural_damage", "vegetation_encroachment",
                "foreign_object_near_line", "thermal_hotspot", "unknown_anomaly",
            ])},
            metrics_json=None,  # Honest: no fabricated metrics without validation dataset
            status="DEMO_ADAPTER_ACTIVE",
        )
    )

    # 9. Simulation Scenario & Telemetry History
    scenario = SimulationScenario(
        name="Transmission Corridor Alpha – 10 KM Inspection",
        description="Deterministic 15-stage autonomous inspection scenario with obstacle avoidance, GNSS degradation VIO fallback, and synthetic defect capture.",
        corridor_id=corridor.id,
        config_json={"stages": 15, "seed": 42, "length_km": 10.0, "default_altitude_m": 50.0},
        is_deterministic=True,
    )
    db.add(scenario)

    for step in range(12):
        frac = step / 11.0
        db.add(
            TelemetryRecord(
                uav_id=uav_alpha.id,
                mission_id=completed_mission.id,
                source_type="SIMULATED_MOCK",
                lat=37.4219 + frac * 0.08,
                lon=-122.0840 + frac * 0.05,
                alt_m=48.0 + (step % 3) * 1.5,
                ground_speed_ms=11.8 if 0 < step < 11 else 0.0,
                heading_deg=32.0,
                battery_pct=round(99.0 - step * 3.1, 1),
                battery_voltage=round(24.8 - step * 0.18, 2),
                gps_fix="3D_RTK_FIX" if step != 8 else "GNSS_DEGRADED",
                signal_strength_pct=96.0 if step != 8 else 78.0,
                flight_mode="AUTO_MISSION",
                armed=step < 11,
                localization_mode="VIO_ACTIVE" if step == 8 else "GNSS_FIX",
                timestamp=now - timedelta(days=6, hours=2) + timedelta(minutes=step * 3),
            )
        )

    db.add(
        MaintenanceRecord(
            uav_id=uav_delta.id,
            record_type="ESC_CALIBRATION",
            description="Scheduled motor #3 ESC thermal inspection and propeller balancing.",
            status="IN_PROGRESS",
        )
    )
    db.add(
        MissionEvent(
            mission_id=completed_mission.id,
            event_type="MISSION_COMPLETED",
            severity="INFO",
            message="10 km baseline corridor inspection completed with 5 synthetic defects logged.",
            timestamp=now - timedelta(days=6, hours=1, minutes=22),
        )
    )

    db.commit()
