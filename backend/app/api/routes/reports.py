from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, get_db
from app.core.security import get_current_user, require_roles
from app.core.storage import storage
from app.models.entities import Report, User
from app.schemas.common import ReportGenerateIn
from app.services.reporting_service import reporting_service
from app.workers.job_queue import job_queue

router = APIRouter(prefix="/reports", tags=["Reporting"])


@router.get("")
def list_reports(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    return db.query(Report).order_by(Report.created_at.desc()).all()


@router.post("/generate", status_code=201)
def generate_report(
    payload: ReportGenerateIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "OPERATOR", "ANALYST")),
):
    try:
        return reporting_service.generate(db, payload.mission_id, payload.format, payload.title, current_user.id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/generate-async", status_code=202)
async def generate_report_async(
    payload: ReportGenerateIn,
    current_user: User = Depends(require_roles("ADMIN", "OPERATOR", "ANALYST")),
):
    def _run():
        db = SessionLocal()
        try:
            rep = reporting_service.generate(db, payload.mission_id, payload.format, payload.title, current_user.id)
            return {"report_id": rep.id, "format": rep.format}
        finally:
            db.close()

    return job_queue.submit("REPORT_GENERATION", _run)


@router.get("/jobs/{job_id}")
def get_report_job(job_id: str, _user=Depends(get_current_user)):
    job = job_queue.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.get("/{report_id}/download")
def download_report(report_id: str, db: Session = Depends(get_db)):
    rep = db.query(Report).filter(Report.id == report_id).first()
    if not rep:
        raise HTTPException(status_code=404, detail="Report not found")
    full = storage.resolve(rep.file_path)
    if not full.exists():
        raise HTTPException(status_code=404, detail="Report file missing on disk")
    media_type = "text/csv" if rep.format == "CSV" else "application/pdf"
    return FileResponse(full, media_type=media_type, filename=full.name)
