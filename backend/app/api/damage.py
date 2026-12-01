from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.damage.comparator import compare_before_after_images
from app.database.models import DamageAssessment, Mission, UploadedFile
from app.database.session import get_db
from app.schemas.schemas import DamageAssessmentOut, DamageCompareRequest
from app.utils.file_utils import path_to_media_url

router = APIRouter(prefix="/api/damage", tags=["damage"])


def serialize_damage(a: DamageAssessment, db: Session) -> DamageAssessmentOut:
    bef = db.query(UploadedFile).filter(UploadedFile.id == a.before_file_id).first()
    aft = db.query(UploadedFile).filter(UploadedFile.id == a.after_file_id).first()
    return DamageAssessmentOut(
        id=a.id,
        mission_id=a.mission_id,
        before_file_id=a.before_file_id,
        after_file_id=a.after_file_id,
        alignment_method=a.alignment_method,
        alignment_score=a.alignment_score,
        change_percentage=a.change_percentage,
        ssim_score=a.ssim_score,
        concern_level=a.concern_level,
        affected_regions=a.affected_regions_json or [],
        evidence=a.evidence_json or [],
        diff_image_url=path_to_media_url(a.diff_image_path),
        overlay_image_url=path_to_media_url(a.overlay_image_path),
        before_image_url=path_to_media_url(bef.file_path) if bef else None,
        after_image_url=path_to_media_url(aft.file_path) if aft else None,
        methodology_note=a.methodology_note,
        disclaimer=a.disclaimer,
        created_at=a.created_at,
    )


@router.get("/missions/{mission_id}", response_model=List[DamageAssessmentOut])
def list_damage_assessments(mission_id: int, db: Session = Depends(get_db)):
    mission = db.query(Mission).filter(Mission.id == mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")
    rows = (
        db.query(DamageAssessment)
        .filter(DamageAssessment.mission_id == mission_id)
        .order_by(DamageAssessment.created_at.desc())
        .all()
    )
    return [serialize_damage(r, db) for r in rows]


@router.post("/compare", response_model=DamageAssessmentOut)
def compare_images(payload: DamageCompareRequest, db: Session = Depends(get_db)):
    mission = db.query(Mission).filter(Mission.id == payload.mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")

    bef = db.query(UploadedFile).filter(UploadedFile.id == payload.before_file_id).first()
    aft = db.query(UploadedFile).filter(UploadedFile.id == payload.after_file_id).first()
    if not bef or not aft:
        raise HTTPException(status_code=404, detail="Before or after image file not found")
    if bef.media_type != "image" or aft.media_type != "image":
        raise HTTPException(status_code=400, detail="Both inputs must be image files")

    out_dir = settings.OUTPUT_DIR / f"mission_{mission.id}" / "damage"
    diff_path = out_dir / f"diff_{bef.id}_{aft.id}.png"
    overlay_path = out_dir / f"overlay_{bef.id}_{aft.id}.png"

    res = compare_before_after_images(
        Path(bef.file_path), Path(aft.file_path), diff_path, overlay_path
    )
    row = DamageAssessment(
        mission_id=mission.id,
        before_file_id=bef.id,
        after_file_id=aft.id,
        alignment_method=res["alignment_method"],
        alignment_score=res["alignment_score"],
        change_percentage=res["change_percentage"],
        ssim_score=res["ssim_score"],
        concern_level=res["concern_level"],
        affected_regions_json=res["affected_regions"],
        evidence_json=res["evidence"],
        diff_image_path=res["diff_image_path"],
        overlay_image_path=res["overlay_image_path"],
        methodology_note=res["methodology_note"],
        disclaimer=res["disclaimer"],
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return serialize_damage(row, db)
