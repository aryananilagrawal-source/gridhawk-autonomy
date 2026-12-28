from datetime import datetime, timezone
import cv2
import numpy as np
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.core.storage import storage
from app.models.entities import AIModel, AuditLog, Defect, DetectionImage, ModelVersion, User
from pydantic import BaseModel
from app.schemas.common import DefectOut, DefectReviewIn
from app.services.ai_agent_service import ai_agent_service
from app.services.asset_service import asset_service
from app.services.detection_service import INSPECTION_CLASSES, detection_service

router = APIRouter(prefix="/detection", tags=["AI Defect Detection"])


@router.get("/taxonomy")
def get_taxonomy():
    return {"classes": INSPECTION_CLASSES}


@router.post("/images")
async def upload_and_detect_image(
    file: UploadFile = File(...),
    confidence: float = Form(0.45),
    mission_id: str | None = Form(None),
    asset_id: str | None = Form(None),
    uav_id: str | None = Form(None),
    db: Session = Depends(get_db),
    _user=Depends(require_roles("ADMIN", "OPERATOR", "ANALYST")),
):
    raw = await file.read()
    try:
        res = detection_service.process_image_bytes(
            db, file.filename or "upload.jpg", raw, confidence, mission_id, asset_id, uav_id, is_thermal=False
        )
        res["defects"] = [DefectOut.model_validate(d).model_dump() for d in res["defects"]]
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/thermal")
async def upload_and_detect_thermal(
    file: UploadFile = File(...),
    confidence: float = Form(0.55),
    mission_id: str | None = Form(None),
    asset_id: str | None = Form(None),
    db: Session = Depends(get_db),
    _user=Depends(require_roles("ADMIN", "OPERATOR", "ANALYST")),
):
    raw = await file.read()
    try:
        res = detection_service.process_image_bytes(
            db, file.filename or "thermal.jpg", raw, confidence, mission_id, asset_id, None, is_thermal=True
        )
        res["defects"] = [DefectOut.model_validate(d).model_dump() for d in res["defects"]]
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/videos")
async def upload_and_detect_video(
    file: UploadFile = File(...),
    confidence: float = Form(0.45),
    mission_id: str | None = Form(None),
    asset_id: str | None = Form(None),
    db: Session = Depends(get_db),
    _user=Depends(require_roles("ADMIN", "OPERATOR")),
):
    raw = await file.read()
    rel = storage.save_bytes("videos", file.filename or "video.mp4", raw)
    vid_path = storage.resolve(rel)
    cap = cv2.VideoCapture(str(vid_path))
    if not cap.isOpened():
        raise HTTPException(status_code=400, detail="Unsupported or unreadable video file.")

    frames_processed = 0
    all_defects: list[dict] = []
    frame_idx = 0
    while cap.isOpened() and frames_processed < 5:
        ret, frame = cap.read()
        if not ret:
            break
        if frame_idx % 15 == 0:
            _, buf = cv2.imencode(".jpg", frame)
            res = detection_service.process_image_bytes(
                db, f"{vid_path.stem}_f{frame_idx}.jpg", buf.tobytes(), confidence, mission_id, asset_id
            )
            all_defects.extend([DefectOut.model_validate(d).model_dump() for d in res["defects"]])
            frames_processed += 1
        frame_idx += 1
    cap.release()
    tracked_defects = detection_service.deduplicate_video_tracks(all_defects)
    return {
        "video_path": rel,
        "frames_processed": frames_processed,
        "raw_detections": len(all_defects),
        "tracked_unique_defects": len(tracked_defects),
        "defects": tracked_defects,
    }


@router.get("/results")
def list_detection_results(
    severity: str | None = None,
    review_status: str | None = None,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    q = db.query(Defect)
    if severity:
        q = q.filter(Defect.severity == severity)
    if review_status:
        q = q.filter(Defect.review_status == review_status)
    defects = q.order_by(Defect.detected_at.desc()).all()
    images = {img.id: img for img in db.query(DetectionImage).all()}
    out = []
    for d in defects:
        img = images.get(d.detection_image_id) if d.detection_image_id else None
        item = DefectOut.model_validate(d).model_dump()
        item["original_url"] = f"/api/v1/detection/media/{img.storage_path}" if img else None
        item["annotated_url"] = f"/api/v1/detection/media/{img.annotated_path}" if img and img.annotated_path else None
        item["image_type"] = img.image_type if img else "RGB"
        out.append(item)
    return out


@router.put("/{defect_id}/review", response_model=DefectOut)
def review_defect(
    defect_id: str,
    payload: DefectReviewIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "OPERATOR", "ANALYST")),
):
    d = db.query(Defect).filter(Defect.id == defect_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Defect not found")
    d.review_status = payload.review_status
    if payload.severity:
        d.severity = payload.severity
    if payload.operator_remarks is not None:
        d.operator_remarks = payload.operator_remarks
    if payload.review_status == "RESOLVED":
        d.resolved_at = datetime.now(timezone.utc)
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="DEFECT_REVIEWED",
            resource_type="DEFECT",
            resource_id=d.id,
            details_json={"review_status": d.review_status, "severity": d.severity},
        )
    )
    db.commit()
    if d.asset_id:
        asset_service.recalculate_health(db, d.asset_id)
    db.refresh(d)
    return d


@router.get("/models")
def list_models(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    import json
    from pathlib import Path

    metrics_file = Path("../ai-engine/models/weights/powerline_metrics.json")
    live_metrics = json.loads(metrics_file.read_text()) if metrics_file.exists() else None

    models = db.query(AIModel).all()
    versions = db.query(ModelVersion).all()
    return {
        "models": [
            {
                "id": m.id,
                "name": m.name,
                "framework": m.framework,
                "task_type": m.task_type,
                "description": m.description,
                "is_active": m.is_active,
                "versions": [
                    {
                        "id": v.id,
                        "version": v.version,
                        "format": v.format,
                        "status": "ONNX_ACTIVE" if Path("../ai-engine/models/weights/powerline_yolov8n.onnx").exists() else v.status,
                        "metrics_json": live_metrics or v.metrics_json,
                        "weights_path": v.weights_path,
                    }
                    for v in versions
                    if v.model_id == m.id
                ],
            }
            for m in models
        ]
    }


@router.get("/media/{file_path:path}")
def serve_media(file_path: str):
    full = storage.resolve(file_path)
    if not full.exists():
        raise HTTPException(status_code=404, detail="Media file not found")
    return FileResponse(full)


class AgentAnalyzeIn(BaseModel):
    defect_severity: str = "MAJOR"
    detection_confidence: float = 0.85
    battery_pct: float = 78.0
    obstacle_distance_m: float = 15.0
    localization_confidence: float = 0.94
    wind_ms: float = 6.0
    thermal_index: float = 0.45


@router.post("/ai-agent/analyze")
def analyze_with_ai_agent(
    payload: AgentAnalyzeIn,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    return ai_agent_service.analyze(
        db=db,
        defect_severity=payload.defect_severity,
        detection_confidence=payload.detection_confidence,
        battery_pct=payload.battery_pct,
        obstacle_distance_m=payload.obstacle_distance_m,
        localization_confidence=payload.localization_confidence,
        wind_ms=payload.wind_ms,
        thermal_index=payload.thermal_index,
    )
