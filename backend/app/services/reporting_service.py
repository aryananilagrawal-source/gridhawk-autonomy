import csv
import io
from datetime import datetime, timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.core.storage import storage
from app.models.entities import Corridor, Defect, Mission, Report, UAV


def _recommendation_for_defect(defect: Defect) -> str:
    mapping = {
        "broken_conductor": "Automated recommendation: Urgent engineering inspection & conductor splice assessment.",
        "damaged_insulator": "Automated recommendation: Maintenance review and insulator string replacement scheduling.",
        "cracked_insulator": "Automated recommendation: High-voltage dielectric integrity check.",
        "corroded_conductor": "Automated recommendation: Conductance & tensile corrosion evaluation.",
        "vegetation_encroachment": "Automated recommendation: Vegetation clearance assessment within right-of-way.",
        "thermal_hotspot": "Automated recommendation: Electrical engineering thermography verification (uncalibrated sensor notice).",
        "tower_structural_damage": "Automated recommendation: Civil/structural engineer tower integrity inspection.",
    }
    return mapping.get(defect.class_label, "Automated recommendation: Engineering review required.")


class ReportingService:
    """Generates PDF and CSV inspection reports from actual database records."""

    def generate(self, db: Session, mission_id: str, fmt: str, title: str | None, user_id: str | None) -> Report:
        mission = db.query(Mission).filter(Mission.id == mission_id).first()
        if not mission:
            raise ValueError("Mission not found")
        uav = db.query(UAV).filter(UAV.id == mission.uav_id).first()
        corridor = db.query(Corridor).filter(Corridor.id == mission.corridor_id).first()
        defects = db.query(Defect).filter(Defect.mission_id == mission.id).all()

        fmt_upper = fmt.upper()
        report_title = title or f"Inspection Report — {mission.name}"

        critical_cnt = sum(1 for d in defects if d.severity == "CRITICAL")
        major_cnt = sum(1 for d in defects if d.severity == "MAJOR")
        minor_cnt = sum(1 for d in defects if d.severity == "MINOR")

        summary = {
            "mission_name": mission.name,
            "uav_callsign": uav.callsign if uav else "Unknown",
            "corridor": corridor.name if corridor else "Unknown",
            "coverage_pct": mission.progress_pct,
            "total_defects": len(defects),
            "critical": critical_cnt,
            "major": major_cnt,
            "minor": minor_cnt,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

        if fmt_upper == "CSV":
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(["Defect ID", "Asset ID", "Class", "Severity", "Confidence", "Review Status", "Provenance", "Recommendation", "Remarks"])
            for d in defects:
                writer.writerow([
                    d.id, d.asset_id or "", d.class_label, d.severity, f"{d.confidence:.2f}",
                    d.review_status, d.provenance, _recommendation_for_defect(d), d.operator_remarks,
                ])
            rel_path = storage.save_bytes("reports", f"report_{mission.id[:8]}.csv", buf.getvalue().encode("utf-8"))
        else:
            buf = io.BytesIO()
            doc = SimpleDocTemplate(buf, pagesize=letter)
            styles = getSampleStyleSheet()
            story = [
                Paragraph(f"<b>{report_title}</b>", styles["Title"]),
                Spacer(1, 10),
                Paragraph(
                    f"<b>Mission ID:</b> {mission.id}<br/>"
                    f"<b>UAV:</b> {uav.callsign if uav else 'N/A'} ({uav.model if uav else ''})<br/>"
                    f"<b>Corridor:</b> {corridor.name if corridor else 'N/A'}<br/>"
                    f"<b>Status:</b> {mission.status} ({mission.progress_pct:.1f}% coverage)<br/>"
                    f"<b>Total Defects:</b> {len(defects)} (Critical: {critical_cnt}, Major: {major_cnt}, Minor: {minor_cnt})",
                    styles["Normal"],
                ),
                Spacer(1, 12),
                Paragraph("<b>Notice:</b> Automated recommendations are rule-based and must be verified by a licensed engineer.", styles["Italic"]),
                Spacer(1, 12),
            ]
            rows = [["Class", "Severity", "Conf.", "Status", "Provenance", "Automated Recommendation"]]
            for d in defects:
                rows.append([
                    d.class_label, d.severity, f"{d.confidence:.2f}", d.review_status, d.provenance, _recommendation_for_defect(d)
                ])
            if len(rows) == 1:
                rows.append(["None", "-", "-", "-", "-", "No defects recorded for this mission."])
            table = Table(rows, colWidths=[95, 55, 40, 65, 85, 160])
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#121E30")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]))
            story.append(table)
            doc.build(story)
            rel_path = storage.save_bytes("reports", f"report_{mission.id[:8]}.pdf", buf.getvalue())

        rec = Report(
            mission_id=mission.id,
            title=report_title,
            format=fmt_upper,
            file_path=rel_path,
            summary_json=summary,
            generated_by=user_id,
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return rec


reporting_service = ReportingService()
