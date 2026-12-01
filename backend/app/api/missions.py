import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database.models import Detection, Mission, RiskAssessment, UploadedFile
from app.database.session import get_db
from app.geospatial.exif_utils import extract_exif_metadata
from app.schemas.schemas import MissionCreate, MissionOut, MissionUpdate, UploadedFileOut
from app.utils.file_utils import path_to_media_url, save_upload_file_safely

router = APIRouter(prefix="/api/missions", tags=["missions"])


def serialize_mission(
    m: Mission,
    db: Session,
    counts: Optional[dict[str, int]] = None,
) -> MissionOut:
    """Serializes a mission ORM object with pre-aggregated or queried counts."""
    if counts is not None:
        files_count = counts.get("files", 0)
        detections_count = counts.get("detections", 0)
        high_risk_count = counts.get("high_risk", 0)
    else:
        files_count = db.query(func.count(UploadedFile.id)).filter(UploadedFile.mission_id == m.id).scalar() or 0
        detections_count = db.query(func.count(Detection.id)).filter(Detection.mission_id == m.id).scalar() or 0
        high_risk_count = (
            db.query(func.count(RiskAssessment.id))
            .filter(
                RiskAssessment.mission_id == m.id,
                RiskAssessment.risk_level.in_(["HIGH", "CRITICAL"]),
            )
            .scalar()
            or 0
        )
    return MissionOut(
        id=m.id,
        mission_code=m.mission_code,
        name=m.name,
        disaster_type=m.disaster_type,
        location_name=m.location_name,
        latitude=m.latitude,
        longitude=m.longitude,
        description=m.description,
        status=m.status,
        is_demo=m.is_demo,
        valid_building_count=m.valid_building_count,
        incident_datetime=m.incident_datetime,
        created_at=m.created_at,
        updated_at=m.updated_at,
        files_count=files_count,
        detections_count=detections_count,
        high_risk_count=high_risk_count,
    )


def serialize_uploaded_file(f: UploadedFile) -> UploadedFileOut:
    return UploadedFileOut(
        id=f.id,
        mission_id=f.mission_id,
        file_role=f.file_role,
        original_filename=f.original_filename,
        stored_filename=f.stored_filename,
        media_type=f.media_type,
        file_size_bytes=f.file_size_bytes,
        media_url=path_to_media_url(f.file_path) or "",
        annotated_url=path_to_media_url(f.annotated_path),
        gps_lat=f.gps_lat,
        gps_lon=f.gps_lon,
        gps_alt=f.gps_alt,
        exif_json=f.exif_json or {},
        camera_params_json=f.camera_params_json or {},
        processed=f.processed,
        frame_count=f.frame_count,
        created_at=f.created_at,
    )


@router.get("", response_model=List[MissionOut])
def list_missions(db: Session = Depends(get_db)):
    """Lists all missions using batched SQL GROUP BY aggregations (no N+1 queries)."""
    missions = db.query(Mission).order_by(Mission.created_at.desc()).all()
    file_counts = dict(
        db.query(UploadedFile.mission_id, func.count(UploadedFile.id))
        .group_by(UploadedFile.mission_id)
        .all()
    )
    det_counts = dict(
        db.query(Detection.mission_id, func.count(Detection.id))
        .group_by(Detection.mission_id)
        .all()
    )
    risk_counts = dict(
        db.query(RiskAssessment.mission_id, func.count(RiskAssessment.id))
        .filter(RiskAssessment.risk_level.in_(["HIGH", "CRITICAL"]))
        .group_by(RiskAssessment.mission_id)
        .all()
    )
    return [
        serialize_mission(
            m,
            db,
            counts={
                "files": file_counts.get(m.id, 0),
                "detections": det_counts.get(m.id, 0),
                "high_risk": risk_counts.get(m.id, 0),
            },
        )
        for m in missions
    ]


@router.post("", response_model=MissionOut, status_code=201)
def create_mission(payload: MissionCreate, db: Session = Depends(get_db)):
    code = f"MSN-{uuid.uuid4().hex[:6].upper()}"
    mission = Mission(
        mission_code=code,
        name=payload.name.strip(),
        disaster_type=payload.disaster_type.lower().strip(),
        location_name=payload.location_name.strip(),
        latitude=payload.latitude,
        longitude=payload.longitude,
        description=payload.description.strip(),
        valid_building_count=payload.valid_building_count,
        incident_datetime=payload.incident_datetime or datetime.now(timezone.utc),
        status="created",
        is_demo=False,
    )
    db.add(mission)
    db.commit()
    db.refresh(mission)
    return serialize_mission(mission, db)


@router.get("/{mission_id}", response_model=MissionOut)
def get_mission(mission_id: int, db: Session = Depends(get_db)):
    mission = db.query(Mission).filter(Mission.id == mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")
    return serialize_mission(mission, db)


@router.patch("/{mission_id}", response_model=MissionOut)
def update_mission(mission_id: int, payload: MissionUpdate, db: Session = Depends(get_db)):
    mission = db.query(Mission).filter(Mission.id == mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(mission, k, v)
    db.commit()
    db.refresh(mission)
    return serialize_mission(mission, db)


@router.delete("/{mission_id}")
def delete_mission(mission_id: int, db: Session = Depends(get_db)):
    mission = db.query(Mission).filter(Mission.id == mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")
    db.delete(mission)
    db.commit()
    return {"deleted": True, "mission_id": mission_id}


@router.get("/{mission_id}/files", response_model=List[UploadedFileOut])
def list_mission_files(mission_id: int, db: Session = Depends(get_db)):
    mission = db.query(Mission).filter(Mission.id == mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")
    files = (
        db.query(UploadedFile)
        .filter(UploadedFile.mission_id == mission_id)
        .order_by(UploadedFile.created_at.desc())
        .all()
    )
    return [serialize_uploaded_file(f) for f in files]


@router.post("/{mission_id}/upload", response_model=List[UploadedFileOut])
async def upload_mission_files(
    mission_id: int,
    file_role: str = Form("drone_image"),
    gps_lat: Optional[float] = Form(None),
    gps_lon: Optional[float] = Form(None),
    gps_alt: Optional[float] = Form(None),
    heading: Optional[float] = Form(None),
    pitch: Optional[float] = Form(None),
    roll: Optional[float] = Form(None),
    focal_length_mm: Optional[float] = Form(None),
    sensor_width_mm: Optional[float] = Form(None),
    files: List[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    mission = db.query(Mission).filter(Mission.id == mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")

    allowed_roles = {"before", "after", "drone_image", "drone_video", "building_data", "road_network"}
    if file_role not in allowed_roles:
        raise HTTPException(status_code=400, detail=f"Invalid file_role '{file_role}'")

    created: List[UploadedFileOut] = []
    for up in files:
        stored_name, dest_path, size_bytes, media_type = await save_upload_file_safely(
            up, mission_id
        )
        exif_info = extract_exif_metadata(dest_path) if media_type == "image" else {}

        resolved_lat = gps_lat if gps_lat is not None else exif_info.get("gps_lat")
        resolved_lon = gps_lon if gps_lon is not None else exif_info.get("gps_lon")
        resolved_alt = gps_alt if gps_alt is not None else exif_info.get("gps_alt")

        camera_params = {}
        if heading is not None:
            camera_params["heading"] = heading
        if pitch is not None:
            camera_params["pitch"] = pitch
        if roll is not None:
            camera_params["roll"] = roll
        if focal_length_mm is not None:
            camera_params["focal_length_mm"] = focal_length_mm
        elif exif_info.get("focal_length_mm"):
            camera_params["focal_length_mm"] = exif_info["focal_length_mm"]
        if sensor_width_mm is not None:
            camera_params["sensor_width_mm"] = sensor_width_mm
        if exif_info.get("image_width"):
            camera_params["image_width"] = exif_info["image_width"]
        if exif_info.get("image_height"):
            camera_params["image_height"] = exif_info["image_height"]

        record = UploadedFile(
            mission_id=mission_id,
            file_role=file_role,
            original_filename=up.filename or stored_name,
            stored_filename=stored_name,
            media_type=media_type,
            file_size_bytes=size_bytes,
            file_path=str(dest_path),
            gps_lat=resolved_lat,
            gps_lon=resolved_lon,
            gps_alt=resolved_alt,
            exif_json=exif_info,
            camera_params_json=camera_params,
            processed=False,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        created.append(serialize_uploaded_file(record))

    return created
