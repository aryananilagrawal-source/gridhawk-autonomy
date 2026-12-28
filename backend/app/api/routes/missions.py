from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.entities import Asset, Corridor, Mission, MissionEvent, MissionWaypoint, UAV
from app.schemas.common import MissionCreate, MissionOut, MissionUpdate
from app.services.safety_service import safety_service
from app.simulation.adapters.mock_adapter import mock_simulator

router = APIRouter(tags=["Missions"])


@router.get("/corridors")
def list_corridors(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    return db.query(Corridor).all()


@router.get("/missions", response_model=list[MissionOut])
def list_missions(status: str | None = None, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    q = db.query(Mission)
    if status:
        q = q.filter(Mission.status == status)
    return q.order_by(Mission.created_at.desc()).all()


@router.post("/missions", response_model=MissionOut, status_code=201)
def create_mission(
    payload: MissionCreate,
    db: Session = Depends(get_db),
    _user=Depends(require_roles("ADMIN", "OPERATOR")),
):
    mission = Mission(
        name=payload.name,
        description=payload.description,
        uav_id=payload.uav_id,
        corridor_id=payload.corridor_id,
        priority=payload.priority,
        inspection_altitude_m=payload.inspection_altitude_m,
        max_velocity_ms=payload.max_velocity_ms,
        battery_reserve_pct=payload.battery_reserve_pct,
        obstacle_clearance_m=payload.obstacle_clearance_m,
        camera_config=payload.camera_config,
        inspection_interval_m=payload.inspection_interval_m,
        rth_lat=payload.rth_lat,
        rth_lon=payload.rth_lon,
        boundary_json=payload.boundary_json,
    )
    db.add(mission)
    db.flush()
    for wp in payload.waypoints:
        db.add(MissionWaypoint(mission_id=mission.id, **wp.model_dump()))
    db.add(MissionEvent(mission_id=mission.id, event_type="MISSION_CREATED", message=f"Mission '{mission.name}' created."))
    db.commit()
    db.refresh(mission)
    return mission


@router.get("/missions/{mission_id}", response_model=MissionOut)
def get_mission(mission_id: str, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    m = db.query(Mission).filter(Mission.id == mission_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Mission not found")
    return m


@router.put("/missions/{mission_id}", response_model=MissionOut)
def update_mission(
    mission_id: str,
    payload: MissionUpdate,
    db: Session = Depends(get_db),
    _user=Depends(require_roles("ADMIN", "OPERATOR")),
):
    m = db.query(Mission).filter(Mission.id == mission_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Mission not found")
    for field, val in payload.model_dump(exclude_unset=True, exclude={"waypoints"}).items():
        setattr(m, field, val)
    if payload.waypoints is not None:
        db.query(MissionWaypoint).filter(MissionWaypoint.mission_id == m.id).delete()
        for wp in payload.waypoints:
            db.add(MissionWaypoint(mission_id=m.id, **wp.model_dump()))
    m.validation_status = "PENDING"
    db.commit()
    db.refresh(m)
    return m


@router.post("/missions/{mission_id}/validate")
def validate_mission(
    mission_id: str,
    db: Session = Depends(get_db),
    _user=Depends(require_roles("ADMIN", "OPERATOR")),
):
    m = db.query(Mission).filter(Mission.id == mission_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Mission not found")
    is_valid, errors = safety_service.validate_mission_preflight(db, m)
    return {"valid": is_valid, "validation_status": m.validation_status, "errors": errors}


@router.post("/missions/{mission_id}/start")
async def start_mission(
    mission_id: str,
    db: Session = Depends(get_db),
    _user=Depends(require_roles("ADMIN", "OPERATOR")),
):
    m = db.query(Mission).filter(Mission.id == mission_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Mission not found")
    try:
        return await mock_simulator.start(mission_id=mission_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/missions/{mission_id}/pause")
async def pause_mission(mission_id: str, db: Session = Depends(get_db), _user=Depends(require_roles("ADMIN", "OPERATOR"))):
    m = db.query(Mission).filter(Mission.id == mission_id).first()
    if m and m.status == "RUNNING":
        m.status = "PAUSED"
        db.commit()
    return await mock_simulator.pause()


@router.post("/missions/{mission_id}/resume")
async def resume_mission(mission_id: str, db: Session = Depends(get_db), _user=Depends(require_roles("ADMIN", "OPERATOR"))):
    m = db.query(Mission).filter(Mission.id == mission_id).first()
    if m and m.status == "PAUSED":
        m.status = "RUNNING"
        db.commit()
    return await mock_simulator.resume()


@router.post("/missions/{mission_id}/abort")
async def abort_mission(mission_id: str, db: Session = Depends(get_db), _user=Depends(require_roles("ADMIN", "OPERATOR"))):
    m = db.query(Mission).filter(Mission.id == mission_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Mission not found")
    m.status = "ABORTED"
    db.add(MissionEvent(mission_id=m.id, event_type="MISSION_ABORTED", severity="CRITICAL", message="Mission aborted by operator; RTH triggered."))
    db.commit()
    await mock_simulator.reset()
    return {"status": "ABORTED", "mission_id": mission_id}


@router.post("/missions/auto-schedule", response_model=MissionOut, status_code=201)
def auto_schedule_critical_inspection(
    db: Session = Depends(get_db),
    _user=Depends(require_roles("ADMIN", "OPERATOR")),
):
    """Automatically schedule a prioritized inspection mission over CRITICAL/MAJOR_DEFECT assets."""
    targets = (
        db.query(Asset)
        .filter(Asset.health_status.in_(["CRITICAL", "MAJOR_DEFECT"]))
        .order_by(Asset.health_score.asc())
        .all()
    )
    if len(targets) < 2:
        targets = db.query(Asset).order_by(Asset.health_score.asc()).limit(3).all()
    if len(targets) < 2:
        raise HTTPException(status_code=400, detail="Not enough assets to schedule an inspection route")

    uav = db.query(UAV).filter(UAV.status == "AVAILABLE").order_by(UAV.battery_pct.desc()).first()
    if not uav:
        raise HTTPException(status_code=409, detail="No AVAILABLE UAV in fleet for auto-scheduling")

    corridor = db.query(Corridor).first()
    mission = Mission(
        name=f"Auto-Scheduled Critical Asset Follow-Up ({len(targets)} Assets)",
        description="Automatically generated from deteriorating Digital Twin asset health scores.",
        uav_id=uav.id,
        corridor_id=corridor.id if corridor else targets[0].corridor_id,
        priority="CRITICAL",
        inspection_altitude_m=48.0,
        max_velocity_ms=12.0,
        battery_reserve_pct=20.0,
        obstacle_clearance_m=8.0,
    )
    db.add(mission)
    db.flush()
    for idx, asset in enumerate(targets):
        db.add(
            MissionWaypoint(
                mission_id=mission.id,
                sequence_index=idx,
                lat=asset.lat,
                lon=asset.lon,
                altitude_m=48.0,
                action_type="INSPECT_PRIORITY_ASSET",
                target_asset_id=asset.id,
            )
        )
    db.commit()
    db.refresh(mission)
    safety_service.validate_mission_preflight(db, mission)
    db.refresh(mission)
    return mission
