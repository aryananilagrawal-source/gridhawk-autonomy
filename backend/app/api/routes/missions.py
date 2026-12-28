from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.entities import Corridor, Mission, MissionEvent, MissionWaypoint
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
