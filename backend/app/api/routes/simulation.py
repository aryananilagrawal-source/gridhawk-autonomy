from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.entities import SimulationScenario
from app.simulation.adapters.mock_adapter import mock_simulator
from app.simulation.adapters.px4_adapter import px4_adapter

router = APIRouter(prefix="/simulation", tags=["Simulation"])


class SimStartIn(BaseModel):
    mission_id: str | None = None


class SimEventIn(BaseModel):
    event_type: str  # OBSTACLE|GNSS_DEGRADATION|COMMS_LOSS|LOW_BATTERY|DEFECT
    payload: dict | None = None


@router.get("/status")
def get_simulation_status(_user=Depends(get_current_user)):
    return {
        "active_adapter": mock_simulator.get_status(),
        "px4_sitl": px4_adapter.get_status(),
    }


@router.get("/scenarios")
def list_scenarios(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    return db.query(SimulationScenario).all()


@router.post("/start")
async def start_simulation(
    payload: SimStartIn | None = None,
    _user=Depends(require_roles("ADMIN", "OPERATOR")),
):
    try:
        return await mock_simulator.start(mission_id=payload.mission_id if payload else None)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/pause")
async def pause_simulation(_user=Depends(require_roles("ADMIN", "OPERATOR"))):
    return await mock_simulator.pause()


@router.post("/resume")
async def resume_simulation(_user=Depends(require_roles("ADMIN", "OPERATOR"))):
    return await mock_simulator.resume()


@router.post("/reset")
async def reset_simulation(_user=Depends(require_roles("ADMIN", "OPERATOR"))):
    return await mock_simulator.reset()


@router.post("/events")
async def trigger_simulation_event(
    payload: SimEventIn,
    _user=Depends(require_roles("ADMIN", "OPERATOR")),
):
    return await mock_simulator.trigger_event(payload.event_type, payload.payload)
