from collections import Counter
from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.database.models import Detection, Mission, UploadedFile
from app.database.session import get_db
from app.schemas.schemas import DetectionOut, VisionDetectRequest
from app.utils.file_utils import path_to_media_url
from app.vision.detector import detector_registry

router = APIRouter(prefix="/api/vision", tags=["vision"])


def serialize_detection(d: Detection) -> DetectionOut:
    return DetectionOut(
        id=d.id,
        mission_id=d.mission_id,
        file_id=d.file_id,
        class_name=d.class_name,
        confidence=d.confidence,
        bbox=[d.bbox_x1, d.bbox_y1, d.bbox_x2, d.bbox_y2],
        frame_index=d.frame_index,
        model_name=d.model_name,
        created_at=d.created_at,
    )


@router.get("/missions/{mission_id}/detections", response_model=List[DetectionOut])
def list_mission_detections(mission_id: int, db: Session = Depends(get_db)):
    mission = db.query(Mission).filter(Mission.id == mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")
    rows = (
        db.query(Detection)
        .filter(Detection.mission_id == mission_id)
        .order_by(Detection.id.desc())
        .all()
    )
    return [serialize_detection(r) for r in rows]


@router.post("/detect/{file_id}")
def detect_file_objects(
    file_id: int,
    payload: VisionDetectRequest = VisionDetectRequest(),
    db: Session = Depends(get_db),
):
    uploaded = db.query(UploadedFile).filter(UploadedFile.id == file_id).first()
    if not uploaded:
        raise HTTPException(status_code=404, detail="Uploaded file not found")

    src_path = Path(uploaded.file_path)
    if not src_path.exists():
        raise HTTPException(status_code=404, detail="Source media file missing from disk")
    if uploaded.media_type not in {"image", "video"}:
        raise HTTPException(status_code=400, detail="Selected file is not an image or video")

    detector = detector_registry.get("yolov8n")
    out_dir = settings.OUTPUT_DIR / f"mission_{uploaded.mission_id}" / "vision"

    if uploaded.media_type == "video":
        out_path = out_dir / f"annotated_{Path(uploaded.stored_filename).stem}.mp4"
        res = detector.detect_video(
            src_path,
            out_path,
            conf_threshold=payload.conf_threshold,
            frame_stride=payload.frame_stride,
        )
    else:
        out_path = out_dir / f"annotated_{Path(uploaded.stored_filename).stem}.jpg"
        res = detector.detect_image(
            src_path,
            out_path,
            conf_threshold=payload.conf_threshold,
        )

    db.query(Detection).filter(Detection.file_id == uploaded.id).delete()
    saved_rows: List[Detection] = []
    for det in res["detections"]:
        row = Detection(
            mission_id=uploaded.mission_id,
            file_id=uploaded.id,
            class_name=det.class_name,
            confidence=det.confidence,
            bbox_x1=det.bbox[0],
            bbox_y1=det.bbox[1],
            bbox_x2=det.bbox[2],
            bbox_y2=det.bbox[3],
            frame_index=det.frame_index,
            model_name=detector.model_name,
        )
        db.add(row)
        saved_rows.append(row)

    uploaded.annotated_path = res["annotated_path"]
    uploaded.processed = True
    uploaded.frame_count = res["frames_processed"]
    db.commit()
    for r in saved_rows:
        db.refresh(r)

    return {
        "file_id": uploaded.id,
        "mission_id": uploaded.mission_id,
        "media_type": res["media_type"],
        "model_name": res["model_name"],
        "supported_classes": res["supported_classes"],
        "total_detections": res["total_detections"],
        "class_counts": dict(Counter(d.class_name for d in saved_rows)),
        "average_confidence": res["average_confidence"],
        "frames_processed": res["frames_processed"],
        "total_frames": res["total_frames"],
        "annotated_url": path_to_media_url(uploaded.annotated_path),
        "detections": [serialize_detection(d) for d in saved_rows[:120]],
        "limitation_note": res["limitation_note"],
    }
