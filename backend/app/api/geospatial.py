from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse, PlainTextResponse
from sqlalchemy.orm import Session

from app.agents.geo_agent import GeoIntelligenceAgent
from app.config import settings
from app.database.models import GeospatialRecord, Mission, RiskAssessment
from app.database.session import get_db
from app.geospatial.geo_engine import (
    CameraParams,
    evaluate_georeferencing_accuracy,
    records_to_csv_string,
    records_to_geojson,
)
from app.routing.router import load_road_network
from app.schemas.schemas import GeoAccuracyRequest, GeoProjectRequest, GeospatialRecordOut

router = APIRouter(prefix="/api/geospatial", tags=["geospatial"])


def serialize_geo(r: GeospatialRecord) -> GeospatialRecordOut:
    return GeospatialRecordOut(
        id=r.id,
        mission_id=r.mission_id,
        detection_id=r.detection_id,
        file_id=r.file_id,
        record_type=r.record_type,
        object_class=r.object_class,
        confidence=r.confidence,
        pixel_x=r.pixel_x,
        pixel_y=r.pixel_y,
        estimated_lat=r.estimated_lat,
        estimated_lon=r.estimated_lon,
        georef_status=r.georef_status,
        uncertainty_meters=r.uncertainty_meters,
        method=r.method,
        is_simulated=r.is_simulated,
        metadata_json=r.metadata_json or {},
        created_at=r.created_at,
    )


@router.get("/missions/{mission_id}/records", response_model=List[GeospatialRecordOut])
def get_mission_geo_records(mission_id: int, db: Session = Depends(get_db)):
    mission = db.query(Mission).filter(Mission.id == mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")
    rows = (
        db.query(GeospatialRecord)
        .filter(GeospatialRecord.mission_id == mission_id)
        .order_by(GeospatialRecord.id.asc())
        .all()
    )
    return [serialize_geo(r) for r in rows]


@router.post("/missions/{mission_id}/project")
def project_mission_detections(
    mission_id: int, payload: GeoProjectRequest, db: Session = Depends(get_db)
):
    mission = db.query(Mission).filter(Mission.id == mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")

    cam_dict = payload.model_dump(exclude_none=True)
    agent = GeoIntelligenceAgent()
    out = agent.execute({"mission_id": mission_id, "camera_params": cam_dict})
    rows = (
        db.query(GeospatialRecord)
        .filter(GeospatialRecord.mission_id == mission_id)
        .order_by(GeospatialRecord.id.asc())
        .all()
    )
    return {
        "mission_id": mission_id,
        "records": [serialize_geo(r) for r in rows],
        "georeferenced_count": out.output_summary.get("georeferenced_count", 0),
        "approximate_count": out.output_summary.get("approximate_count", 0),
        "unreferenced_count": out.output_summary.get("unreferenced_count", 0),
    }


@router.get("/missions/{mission_id}/map")
def get_mission_map_layers(mission_id: int, db: Session = Depends(get_db)):
    mission = db.query(Mission).filter(Mission.id == mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")

    geo_rows = (
        db.query(GeospatialRecord)
        .filter(
            GeospatialRecord.mission_id == mission_id,
            GeospatialRecord.estimated_lat.isnot(None),
            GeospatialRecord.estimated_lon.isnot(None),
        )
        .all()
    )
    risk_rows = db.query(RiskAssessment).filter(RiskAssessment.mission_id == mission_id).all()
    net = load_road_network(mission.latitude, mission.longitude)

    markers: List[Dict[str, Any]] = []
    for g in geo_rows:
        cat = "person" if g.object_class == "person" else ("building" if g.record_type == "building" else "vehicle")
        markers.append(
            {
                "id": f"geo-{g.id}",
                "category": cat,
                "label": f"{g.object_class.title()} ({g.georef_status})",
                "lat": g.estimated_lat,
                "lon": g.estimated_lon,
                "georef_status": g.georef_status,
                "uncertainty_meters": g.uncertainty_meters,
                "is_simulated": g.is_simulated,
                "details": {"confidence": g.confidence, "method": g.method},
            }
        )

    for r in risk_rows:
        if r.latitude is None or r.longitude is None:
            continue
        markers.append(
            {
                "id": f"risk-{r.id}",
                "category": "high_risk" if r.risk_level in {"HIGH", "CRITICAL"} else "affected_region",
                "label": f"{r.zone_name} ({r.risk_score:.0f}/100)",
                "lat": r.latitude,
                "lon": r.longitude,
                "risk_level": r.risk_level,
                "is_simulated": r.is_simulated,
                "details": {"people": r.detected_people, "impact_pct": r.flood_extent_pct},
            }
        )

    for node in net["nodes"]:
        if node["type"] in {"hospital", "shelter", "rescue_station"}:
            markers.append(
                {
                    "id": f"node-{node['id']}",
                    "category": node["type"],
                    "label": node["name"],
                    "lat": node["lat"],
                    "lon": node["lon"],
                    "is_simulated": mission.is_demo,
                    "details": {},
                }
            )

    return {
        "mission": {
            "id": mission.id,
            "mission_code": mission.mission_code,
            "name": mission.name,
            "disaster_type": mission.disaster_type,
            "location_name": mission.location_name,
            "latitude": mission.latitude,
            "longitude": mission.longitude,
            "description": mission.description,
            "status": mission.status,
            "is_demo": mission.is_demo,
            "valid_building_count": mission.valid_building_count,
            "incident_datetime": mission.incident_datetime,
            "created_at": mission.created_at,
            "updated_at": mission.updated_at,
        },
        "markers": markers,
        "road_segments": net["segments"],
    }


@router.post("/evaluate-accuracy")
def evaluate_accuracy(payload: GeoAccuracyRequest):
    params = CameraParams(
        drone_lat=payload.drone_lat,
        drone_lon=payload.drone_lon,
        drone_alt=payload.drone_alt,
        heading=payload.heading,
        pitch=payload.pitch,
        roll=payload.roll,
        focal_length_mm=payload.focal_length_mm,
        sensor_width_mm=payload.sensor_width_mm,
        image_width=payload.image_width,
        image_height=payload.image_height,
    )
    return evaluate_georeferencing_accuracy(
        params,
        [s.model_dump() for s in payload.samples],
        target_meters=settings.GEO_TARGET_ERROR_M,
    )


@router.get("/missions/{mission_id}/export/geojson")
def export_geojson(mission_id: int, db: Session = Depends(get_db)):
    mission = db.query(Mission).filter(Mission.id == mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")
    rows = db.query(GeospatialRecord).filter(GeospatialRecord.mission_id == mission_id).all()
    fc = records_to_geojson(rows)
    return JSONResponse(
        content=fc,
        headers={
            "Content-Disposition": f'attachment; filename="{mission.mission_code}_detections.geojson"'
        },
    )


@router.get("/missions/{mission_id}/export/csv")
def export_csv(mission_id: int, db: Session = Depends(get_db)):
    mission = db.query(Mission).filter(Mission.id == mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")
    rows = db.query(GeospatialRecord).filter(GeospatialRecord.mission_id == mission_id).all()
    csv_text = records_to_csv_string(rows)
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{mission.mission_code}_detections.csv"'
        },
    )
