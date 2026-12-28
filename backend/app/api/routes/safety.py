from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.entities import AuditLog, SafetyEvent, SafetyRule
from app.schemas.common import SafetyRuleUpdate, SafetyValidateIn, SafetyValidationResult
from app.services.safety_service import safety_service

router = APIRouter(prefix="/safety", tags=["Safety Validation"])


@router.get("/rules")
def list_rules(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    return safety_service.get_rules(db)


@router.put("/rules/{rule_id}")
def update_rule(
    rule_id: str,
    payload: SafetyRuleUpdate,
    db: Session = Depends(get_db),
    _admin=Depends(require_roles("ADMIN")),
):
    rule = db.query(SafetyRule).filter(SafetyRule.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Safety rule not found")
    rule.threshold_value = payload.threshold_value
    db.commit()
    db.refresh(rule)
    return rule


@router.get("/events")
def list_safety_events(limit: int = 50, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    return db.query(SafetyEvent).order_by(SafetyEvent.timestamp.desc()).limit(limit).all()


@router.post("/validate", response_model=SafetyValidationResult)
def validate_action(
    payload: SafetyValidateIn,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    return safety_service.validate_action(db, payload)


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = 50,
    db: Session = Depends(get_db),
    _user=Depends(require_roles("ADMIN", "OPERATOR")),
):
    return db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
