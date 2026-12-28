from collections import Counter
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import Asset, Defect, Mission, MissionEvent, NavigationEvent, SafetyEvent, UAV

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/overview")
def get_overview(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    uavs = db.query(UAV).all()
    missions = db.query(Mission).all()
    assets = db.query(Asset).all()
    defects = db.query(Defect).all()

    return {
        "fleet": {
            "total": len(uavs),
            "active": sum(1 for u in uavs if u.status == "ON_MISSION"),
            "standby": sum(1 for u in uavs if u.status in ("AVAILABLE", "CHARGING")),
            "maintenance": sum(1 for u in uavs if u.status == "MAINTENANCE"),
        },
        "missions": {
            "total": len(missions),
            "completed": sum(1 for m in missions if m.status == "COMPLETED"),
            "active": sum(1 for m in missions if m.status == "RUNNING"),
            "scheduled": sum(1 for m in missions if m.status in ("PLANNED", "VALIDATED")),
            "failed_aborted": sum(1 for m in missions if m.status in ("ABORTED", "FAILED")),
        },
        "assets": {
            "total": len(assets),
            "critical": sum(1 for a in assets if a.health_status == "CRITICAL"),
            "healthy": sum(1 for a in assets if a.health_status == "HEALTHY"),
        },
        "defects": {
            "total": len(defects),
            "critical_unresolved": sum(1 for d in defects if d.severity == "CRITICAL" and d.review_status != "RESOLVED"),
        },
    }


@router.get("/analytics")
def get_analytics(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    defects = db.query(Defect).all()
    missions = db.query(Mission).all()
    uavs = db.query(UAV).all()

    cat_counts = Counter(d.class_label for d in defects)
    sev_counts = Counter(d.severity for d in defects)
    mission_status = Counter(m.status for m in missions)

    return {
        "defects_by_category": [{"category": k, "count": v} for k, v in cat_counts.items()],
        "defects_by_severity": [{"severity": k, "count": v} for k, v in sev_counts.items()],
        "missions_by_status": [{"status": k, "count": v} for k, v in mission_status.items()],
        "uav_utilization": [
            {"callsign": u.callsign, "battery_pct": u.battery_pct, "status": u.status} for u in uavs
        ],
        "inspection_coverage_pct": round(
            sum(m.progress_pct for m in missions) / max(1, len(missions)), 1
        ),
    }


@router.get("/recent-events")
def get_recent_events(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    safety = db.query(SafetyEvent).order_by(SafetyEvent.timestamp.desc()).limit(8).all()
    mission_evts = db.query(MissionEvent).order_by(MissionEvent.timestamp.desc()).limit(8).all()
    nav_evts = db.query(NavigationEvent).order_by(NavigationEvent.timestamp.desc()).limit(5).all()

    combined = []
    for s in safety:
        combined.append({
            "id": s.id,
            "source": "SAFETY",
            "severity": "CRITICAL" if s.validation_result in ("REJECTED", "EMERGENCY_ACTION") else "WARNING",
            "title": s.validation_result,
            "message": s.reason,
            "timestamp": s.timestamp,
        })
    for m in mission_evts:
        combined.append({
            "id": m.id,
            "source": "MISSION",
            "severity": m.severity,
            "title": m.event_type,
            "message": m.message,
            "timestamp": m.timestamp,
        })
    for n in nav_evts:
        combined.append({
            "id": n.id,
            "source": "NAVIGATION",
            "severity": "INFO",
            "title": n.event_type,
            "message": f"Localization: {n.localization_mode} (conf {n.confidence:.2f})",
            "timestamp": n.timestamp,
        })
    combined.sort(key=lambda x: x["timestamp"], reverse=True)
    return combined[:15]
