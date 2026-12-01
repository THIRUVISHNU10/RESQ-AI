from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.models import Mission, Report
from app.database.session import get_db
from app.services.report_generator import generate_mission_report_bundle
from app.utils.file_utils import path_to_media_url

router = APIRouter(prefix="/api/reports", tags=["reports"])


def serialize_report(rep: Report) -> dict:
    return {
        "id": rep.id,
        "mission_id": rep.mission_id,
        "title": rep.title,
        "summary": rep.summary,
        "pdf_url": path_to_media_url(rep.pdf_path),
        "json_url": path_to_media_url(rep.json_path),
        "csv_url": path_to_media_url(rep.csv_path),
        "geojson_url": path_to_media_url(rep.geojson_path),
        "limitations": rep.limitations_json or [],
        "created_at": rep.created_at,
    }


@router.get("")
def list_reports(mission_id: Optional[int] = None, db: Session = Depends(get_db)):
    q = db.query(Report)
    if mission_id is not None:
        q = q.filter(Report.mission_id == mission_id)
    rows = q.order_by(Report.created_at.desc()).all()
    return [serialize_report(r) for r in rows]


@router.post("/missions/{mission_id}/generate")
def generate_report(mission_id: int, db: Session = Depends(get_db)):
    mission = db.query(Mission).filter(Mission.id == mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")
    rep = generate_mission_report_bundle(db, mission)
    return serialize_report(rep)
