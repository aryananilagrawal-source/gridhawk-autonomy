from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.entities import NavigationEvent
from app.schemas.common import PlanRouteIn
from app.services.navigation_service import navigation_service

router = APIRouter(prefix="/autonomy", tags=["Autonomous Navigation"])


class LocalizationModeIn(BaseModel):
    mode: str


@router.get("/state")
def get_autonomy_state(_user=Depends(get_current_user)):
    return navigation_service.get_state()


@router.post("/localization-mode")
def set_localization_mode(payload: LocalizationModeIn, _user=Depends(require_roles("ADMIN", "OPERATOR"))):
    try:
        return navigation_service.set_localization_mode(payload.mode)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/plan")
def plan_route(payload: PlanRouteIn, db: Session = Depends(get_db), _user=Depends(require_roles("ADMIN", "OPERATOR"))):
    return navigation_service.plan_and_validate(db, payload)


@router.get("/events")
def list_navigation_events(limit: int = 30, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    return db.query(NavigationEvent).order_by(NavigationEvent.timestamp.desc()).limit(limit).all()
