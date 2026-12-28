import cv2
import numpy as np
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.core.storage import storage
from app.models.entities import Asset, Defect, DetectionImage, Inspection
from app.schemas.common import AssetCreate, AssetOut

router = APIRouter(tags=["Assets, Digital Twin & Change Detection"])


@router.get("/assets", response_model=list[AssetOut])
def list_assets(
    category: str | None = None,
    health_status: str | None = None,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    q = db.query(Asset)
    if category:
        q = q.filter(Asset.category == category)
    if health_status:
        q = q.filter(Asset.health_status == health_status)
    return q.order_by(Asset.asset_code).all()


@router.post("/assets", response_model=AssetOut, status_code=201)
def create_asset(
    payload: AssetCreate,
    db: Session = Depends(get_db),
    _user=Depends(require_roles("ADMIN", "OPERATOR")),
):
    if db.query(Asset).filter(Asset.asset_code == payload.asset_code).first():
        raise HTTPException(status_code=400, detail="Asset code already exists")
    asset = Asset(**payload.model_dump())
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return asset


@router.get("/assets/{asset_id}", response_model=AssetOut)
def get_asset(asset_id: str, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    return asset


@router.get("/assets/{asset_id}/history")
def get_asset_history(asset_id: str, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    inspections = db.query(Inspection).filter(Inspection.asset_id == asset_id).order_by(Inspection.inspected_at.desc()).all()
    defects = db.query(Defect).filter(Defect.asset_id == asset_id).order_by(Defect.detected_at.desc()).all()
    images = db.query(DetectionImage).filter(DetectionImage.asset_id == asset_id).all()
    return {
        "asset": AssetOut.model_validate(asset),
        "inspections": inspections,
        "defects": defects,
        "images": [
            {
                "id": img.id,
                "filename": img.filename,
                "original_url": f"/api/v1/detection/media/{img.storage_path}",
                "annotated_url": f"/api/v1/detection/media/{img.annotated_path}" if img.annotated_path else None,
                "captured_at": img.captured_at,
            }
            for img in images
        ],
    }


@router.get("/digital-twin/assets")
def digital_twin_assets(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    assets = db.query(Asset).order_by(Asset.asset_code).all()
    defects = db.query(Defect).all()
    defect_map: dict[str, list[Defect]] = {}
    for d in defects:
        if d.asset_id:
            defect_map.setdefault(d.asset_id, []).append(d)

    return {
        "health_rule_note": "Asset health scores are computed via transparent rule-based defect weighting (not a predictive failure ML model).",
        "assets": [
            {
                "id": a.id,
                "asset_code": a.asset_code,
                "name": a.name,
                "category": a.category,
                "lat": a.lat,
                "lon": a.lon,
                "elevation_m": a.elevation_m,
                "health_status": a.health_status,
                "health_score": a.health_score,
                "maintenance_priority": a.maintenance_priority,
                "defect_count": len(defect_map.get(a.id, [])),
                "critical_defects": sum(1 for d in defect_map.get(a.id, []) if d.severity == "CRITICAL"),
            }
            for a in assets
        ],
    }


@router.get("/digital-twin/{asset_id}")
def digital_twin_detail(asset_id: str, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    return get_asset_history(asset_id, db, _user)


class CompareIn(BaseModel):
    previous_image_id: str
    current_image_id: str


@router.get("/change-detection/comparisons")
def list_comparisons(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    images = db.query(DetectionImage).order_by(DetectionImage.captured_at.desc()).all()
    return {
        "images": [
            {
                "id": img.id,
                "filename": img.filename,
                "asset_id": img.asset_id,
                "captured_at": img.captured_at,
                "original_url": f"/api/v1/detection/media/{img.storage_path}",
                "annotated_url": f"/api/v1/detection/media/{img.annotated_path}" if img.annotated_path else None,
            }
            for img in images
        ]
    }


@router.post("/change-detection/compare")
def compare_images(payload: CompareIn, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    prev = db.query(DetectionImage).filter(DetectionImage.id == payload.previous_image_id).first()
    curr = db.query(DetectionImage).filter(DetectionImage.id == payload.current_image_id).first()
    if not prev or not curr:
        raise HTTPException(status_code=404, detail="One or both images not found")

    p_img = cv2.imread(str(storage.resolve(prev.storage_path)))
    c_img = cv2.imread(str(storage.resolve(curr.storage_path)))
    if p_img is None or c_img is None:
        raise HTTPException(status_code=400, detail="Unable to load stored images for comparison")

    c_resized = cv2.resize(c_img, (p_img.shape[1], p_img.shape[0]))
    # ORB feature-based homography alignment to compensate for UAV camera viewpoint shifts
    orb = cv2.ORB_create(500)
    kp1, des1 = orb.detectAndCompute(cv2.cvtColor(p_img, cv2.COLOR_BGR2GRAY), None)
    kp2, des2 = orb.detectAndCompute(cv2.cvtColor(c_resized, cv2.COLOR_BGR2GRAY), None)
    aligned_method = "APPROXIMATE_RESIZE"
    c_aligned = c_resized

    if des1 is not None and des2 is not None and len(kp1) >= 8 and len(kp2) >= 8:
        matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
        matches = sorted(matcher.match(des1, des2), key=lambda m: m.distance)
        if len(matches) >= 8:
            src_pts = np.float32([kp2[m.trainIdx].pt for m in matches[:40]]).reshape(-1, 1, 2)
            dst_pts = np.float32([kp1[m.queryIdx].pt for m in matches[:40]]).reshape(-1, 1, 2)
            H, _ = cv2.findHomography(src_pts, dst_pts, cv2.RANSAC, 5.0)
            if H is not None:
                c_aligned = cv2.warpPerspective(c_resized, H, (p_img.shape[1], p_img.shape[0]))
                aligned_method = "ORB_HOMOGRAPHY_ALIGNED"

    diff = cv2.absdiff(p_img, c_aligned)
    gray_diff = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY)
    mean_diff = float(np.mean(gray_diff))
    similarity_score = round(max(0.0, 1.0 - mean_diff / 255.0), 3)

    heatmap = cv2.applyColorMap(cv2.normalize(gray_diff, None, 0, 255, cv2.NORM_MINMAX), cv2.COLORMAP_INFERNO)
    overlay = cv2.addWeighted(c_aligned, 0.65, heatmap, 0.35, 0)
    _, buf = cv2.imencode(".jpg", overlay)
    diff_rel = storage.save_bytes("annotated", f"diff_{prev.id[:6]}_{curr.id[:6]}.jpg", buf.tobytes())

    prev_defects = db.query(Defect).filter(Defect.detection_image_id == prev.id).all()
    curr_defects = db.query(Defect).filter(Defect.detection_image_id == curr.id).all()

    return {
        "alignment_method": aligned_method,
        "comparison_note": (
            "ORB homography-aligned comparison."
            if aligned_method == "ORB_HOMOGRAPHY_ALIGNED"
            else "Approximate pixel-level difference (insufficient keypoints for homography registration)."
        ),
        "similarity_score": similarity_score,
        "previous_url": f"/api/v1/detection/media/{prev.storage_path}",
        "current_url": f"/api/v1/detection/media/{curr.storage_path}",
        "difference_overlay_url": f"/api/v1/detection/media/{diff_rel}",
        "previous_defects_count": len(prev_defects),
        "current_defects_count": len(curr_defects),
    }
