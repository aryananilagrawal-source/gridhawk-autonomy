import io
import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _auth_header(client: TestClient, email: str = "operator@aerogrid.io", password: str = "AeroGrid2026!"):
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_health_and_auth_required(client: TestClient):
    h = client.get("/health")
    assert h.status_code == 200
    assert h.headers.get("X-Content-Type-Options") == "nosniff"
    assert "X-RateLimit-Limit" in h.headers
    assert client.get("/api/v1/dashboard/overview").status_code == 401


def test_dashboard_and_seed_data(client: TestClient):
    headers = _auth_header(client)
    ov = client.get("/api/v1/dashboard/overview", headers=headers)
    assert ov.status_code == 200
    data = ov.json()
    assert data["fleet"]["total"] >= 4
    assert data["assets"]["total"] >= 12
    assert data["defects"]["total"] >= 5


def test_mission_validation_rejects_invalid_and_approves_valid(client: TestClient):
    headers = _auth_header(client)
    client.post("/api/v1/simulation/reset", headers=headers)
    fleet = client.get("/api/v1/fleet", headers=headers).json()
    corridors = client.get("/api/v1/corridors", headers=headers).json()
    avail_uav = next(u for u in fleet if u["status"] == "AVAILABLE")

    # Invalid mission (only 1 waypoint, altitude > 120m)
    bad = client.post(
        "/api/v1/missions",
        headers=headers,
        json={
            "name": "Invalid High Alt Mission",
            "uav_id": avail_uav["id"],
            "corridor_id": corridors[0]["id"],
            "inspection_altitude_m": 145.0,
            "waypoints": [{"sequence_index": 0, "lat": 37.42, "lon": -122.08, "altitude_m": 145.0}],
        },
    )
    assert bad.status_code == 201
    bad_val = client.post(f"/api/v1/missions/{bad.json()['id']}/validate", headers=headers)
    assert bad_val.status_code == 200
    assert bad_val.json()["valid"] is False
    assert len(bad_val.json()["errors"]) >= 2

    # Valid mission
    good = client.post(
        "/api/v1/missions",
        headers=headers,
        json={
            "name": "Valid 10km E2E Mission",
            "uav_id": avail_uav["id"],
            "corridor_id": corridors[0]["id"],
            "inspection_altitude_m": 50.0,
            "obstacle_clearance_m": 10.0,
            "waypoints": [
                {"sequence_index": 0, "lat": 37.4219, "lon": -122.0840, "altitude_m": 50.0},
                {"sequence_index": 1, "lat": 37.5019, "lon": -122.0340, "altitude_m": 50.0},
            ],
        },
    )
    assert good.status_code == 201
    good_val = client.post(f"/api/v1/missions/{good.json()['id']}/validate", headers=headers)
    assert good_val.json()["valid"] is True

    # NFZ polygon violation must be rejected
    nfz_mission = client.post(
        "/api/v1/missions",
        headers=headers,
        json={
            "name": "NFZ Violation Mission",
            "uav_id": avail_uav["id"],
            "corridor_id": corridors[0]["id"],
            "inspection_altitude_m": 50.0,
            "boundary_json": {
                "no_fly_zones": [
                    [[37.45, -122.07], [37.47, -122.07], [37.47, -122.05], [37.45, -122.05]]
                ]
            },
            "waypoints": [
                {"sequence_index": 0, "lat": 37.4219, "lon": -122.0840, "altitude_m": 50.0},
                {"sequence_index": 1, "lat": 37.4600, "lon": -122.0600, "altitude_m": 50.0},
            ],
        },
    )
    assert nfz_mission.status_code == 201
    nfz_val = client.post(f"/api/v1/missions/{nfz_mission.json()['id']}/validate", headers=headers)
    assert nfz_val.json()["valid"] is False
    assert any("No-Fly Zone" in e for e in nfz_val.json()["errors"])


def test_safety_engine_and_navigation(client: TestClient):
    headers = _auth_header(client)
    # Critical battery triggers EMERGENCY_ACTION
    s_res = client.post(
        "/api/v1/safety/validate",
        headers=headers,
        json={"proposed_altitude_m": 50.0, "battery_pct": 10.0, "obstacle_distance_m": 20.0},
    )
    assert s_res.status_code == 200
    assert s_res.json()["validation_result"] == "EMERGENCY_ACTION"

    # A* planning + safety gate
    nav_res = client.post(
        "/api/v1/autonomy/plan",
        headers=headers,
        json={
            "planner": "ASTAR",
            "start": [37.4219, -122.0840],
            "goal": [37.5019, -122.0340],
            "obstacles": [{"lat": 37.46, "lon": -122.06, "radius_m": 12.0}],
        },
    )
    assert nav_res.status_code == 200
    assert len(nav_res.json()["path"]) >= 3
    assert len(nav_res.json()["path_3d"]) == len(nav_res.json()["path"])
    assert len(nav_res.json()["path_3d"][0]) == 3
    assert nav_res.json()["safety"]["validation_result"] == "APPROVED"


def test_ai_detection_upload_and_review(client: TestClient):
    headers = _auth_header(client)
    from pathlib import Path
    sample = Path("../ai-engine/datasets/powerline/images/test/syn_test_0000.jpg")
    raw_bytes = sample.read_bytes()
    has_weights = (
        Path("../ai-engine/models/weights/powerline_yolov8n.onnx").exists()
        or Path("../ai-engine/models/weights/powerline_yolov8n.pt").exists()
    )

    up = client.post(
        "/api/v1/detection/images",
        headers=headers,
        files={"file": ("syn_test_0000.jpg", io.BytesIO(raw_bytes), "image/jpeg")},
        data={"confidence": "0.001" if has_weights else "0.45"},
    )
    assert up.status_code == 200
    body = up.json()
    assert body["provenance"] == ("MODEL_INFERENCE" if has_weights else "DEMO_SYNTHETIC")
    assert len(body["defects"]) >= 1

    defect_id = body["defects"][0]["id"]
    rev = client.put(
        f"/api/v1/detection/{defect_id}/review",
        headers=headers,
        json={"review_status": "CONFIRMED", "operator_remarks": "Verified in test"},
    )
    assert rev.status_code == 200
    assert rev.json()["review_status"] == "CONFIRMED"

    agent = client.post(
        "/api/v1/detection/ai-agent/analyze",
        headers=headers,
        json={"defect_severity": "CRITICAL", "detection_confidence": 0.91, "battery_pct": 82.0, "obstacle_distance_m": 20.0, "localization_confidence": 0.95},
    )
    assert agent.status_code == 200
    assert "TRAINED_PYTORCH_AGENT" in agent.json()["provenance"]
    assert agent.json()["safety_gate_result"] == "APPROVED"

    # Multi-frame IoU deduplication check
    from app.services.detection_service import detection_service
    dups = [
        {"class_label": "damaged_insulator", "bbox_json": [10.0, 10.0, 100.0, 100.0]},
        {"class_label": "damaged_insulator", "bbox_json": [14.0, 12.0, 102.0, 98.0]},
        {"class_label": "thermal_hotspot", "bbox_json": [200.0, 200.0, 260.0, 260.0]},
    ]
    tracked = detection_service.deduplicate_video_tracks(dups)
    assert len(tracked) == 2


def test_end_to_end_simulation_and_reporting(client: TestClient):
    headers = _auth_header(client)
    missions = client.get("/api/v1/missions", headers=headers).json()
    demo_mission = next(m for m in missions if "Alpha" in m["name"])

    # Start simulation, inject obstacle & defect, pause, reset
    sim_start = client.post("/api/v1/simulation/start", headers=headers, json={"mission_id": demo_mission["id"]})
    assert sim_start.status_code == 200
    assert sim_start.json()["status"] == "RUNNING"

    obs_evt = client.post("/api/v1/simulation/events", headers=headers, json={"event_type": "OBSTACLE"})
    assert obs_evt.status_code == 200
    assert len(obs_evt.json()["obstacles"]) >= 1

    def_evt = client.post("/api/v1/simulation/events", headers=headers, json={"event_type": "DEFECT"})
    assert def_evt.status_code == 200

    client.post("/api/v1/simulation/reset", headers=headers)

    # Generate PDF & CSV reports and download
    for fmt in ("PDF", "CSV"):
        rep = client.post("/api/v1/reports/generate", headers=headers, json={"mission_id": demo_mission["id"], "format": fmt})
        assert rep.status_code == 201
        dl = client.get(f"/api/v1/reports/{rep.json()['id']}/download")
        assert dl.status_code == 200
        assert len(dl.content) > 50

    # Change detection comparison (ORB homography / fallback)
    imgs = client.get("/api/v1/change-detection/comparisons", headers=headers).json()["images"]
    assert len(imgs) >= 2
    cmp_res = client.post(
        "/api/v1/change-detection/compare",
        headers=headers,
        json={"previous_image_id": imgs[0]["id"], "current_image_id": imgs[1]["id"]},
    )
    assert cmp_res.status_code == 200
    assert cmp_res.json()["alignment_method"] in ("ORB_HOMOGRAPHY_ALIGNED", "APPROXIMATE_RESIZE")

    # Spatial proximity asset matching
    from app.core.database import SessionLocal
    from app.services.asset_service import asset_service
    db = SessionLocal()
    try:
        nearest = asset_service.find_nearest_asset(db, 37.4219, -122.0840)
        assert nearest is not None
        assert nearest.asset_code == "TWR-ALPHA-01"
        updated_asset = asset_service.recalculate_health(db, nearest.id)
        assert updated_asset is not None
        assert updated_asset.health_status == "CRITICAL"
        assert updated_asset.health_score < 100.0
    finally:
        db.close()

    # Automated inspection scheduling + audit logs check
    auto_m = client.post("/api/v1/missions/auto-schedule", headers=headers)
    assert auto_m.status_code == 201
    assert auto_m.json()["validation_status"] == "APPROVED"
    assert len(auto_m.json()["waypoints"]) >= 2

    audits = client.get("/api/v1/safety/audit-logs", headers=headers)
    assert audits.status_code == 200
    assert len(audits.json()) >= 1

    # Async report job queue + UAV maintenance record
    job = client.post("/api/v1/reports/generate-async", headers=headers, json={"mission_id": demo_mission["id"], "format": "CSV"})
    assert job.status_code == 202
    job_status = client.get(f"/api/v1/reports/jobs/{job.json()['job_id']}", headers=headers)
    assert job_status.status_code == 200
    assert job_status.json()["status"] in ("QUEUED", "RUNNING", "COMPLETED")

    fleet = client.get("/api/v1/fleet", headers=headers).json()
    m_rec = client.post(
        f"/api/v1/fleet/{fleet[0]['id']}/maintenance",
        headers=headers,
        json={"record_type": "PREFLIGHT_IMU_CAL", "description": "Calibrated IMU bias in test"},
    )
    assert m_rec.status_code == 201
