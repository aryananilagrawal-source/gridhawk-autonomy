from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.entities import TelemetryRecord, UAV
from app.schemas.common import UAVCreate, UAVOut, UAVUpdate

router = APIRouter(tags=["Fleet & Telemetry"])


@router.get("/fleet", response_model=list[UAVOut])
def list_fleet(status: str | None = None, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    q = db.query(UAV)
    if status:
        q = q.filter(UAV.status == status)
    return q.order_by(UAV.callsign).all()


@router.post("/fleet", response_model=UAVOut, status_code=201)
def register_uav(
    payload: UAVCreate,
    db: Session = Depends(get_db),
    _user=Depends(require_roles("ADMIN", "OPERATOR")),
):
    if db.query(UAV).filter(UAV.callsign == payload.callsign).first():
        raise HTTPException(status_code=400, detail="UAV callsign already exists")
    uav = UAV(**payload.model_dump())
    db.add(uav)
    db.commit()
    db.refresh(uav)
    return uav


@router.get("/fleet/{uav_id}", response_model=UAVOut)
def get_uav(uav_id: str, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    uav = db.query(UAV).filter(UAV.id == uav_id).first()
    if not uav:
        raise HTTPException(status_code=404, detail="UAV not found")
    return uav


@router.put("/fleet/{uav_id}", response_model=UAVOut)
def update_uav(
    uav_id: str,
    payload: UAVUpdate,
    db: Session = Depends(get_db),
    _user=Depends(require_roles("ADMIN", "OPERATOR")),
):
    uav = db.query(UAV).filter(UAV.id == uav_id).first()
    if not uav:
        raise HTTPException(status_code=404, detail="UAV not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(uav, k, v)
    db.commit()
    db.refresh(uav)
    return uav


@router.get("/telemetry/{uav_id}")
def get_latest_telemetry(uav_id: str, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    rec = (
        db.query(TelemetryRecord)
        .filter(TelemetryRecord.uav_id == uav_id)
        .order_by(TelemetryRecord.timestamp.desc())
        .first()
    )
    if rec:
        return rec
    uav = db.query(UAV).filter(UAV.id == uav_id).first()
    if not uav:
        raise HTTPException(status_code=404, detail="UAV not found")
    return {
        "uav_id": uav.id,
        "source_type": "SIMULATED_MOCK" if uav.is_simulated else "HARDWARE_LIVE",
        "lat": uav.current_lat,
        "lon": uav.current_lon,
        "alt_m": uav.current_alt,
        "ground_speed_ms": uav.ground_speed_ms,
        "battery_pct": uav.battery_pct,
        "flight_mode": uav.flight_mode,
        "localization_mode": "GNSS_FIX",
    }


@router.get("/telemetry/{uav_id}/history")
def get_telemetry_history(uav_id: str, limit: int = 50, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    return (
        db.query(TelemetryRecord)
        .filter(TelemetryRecord.uav_id == uav_id)
        .order_by(TelemetryRecord.timestamp.desc())
        .limit(limit)
        .all()
    )
