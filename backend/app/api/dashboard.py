from collections import Counter, defaultdict
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import settings
from app.database.models import (
    AgentExecution,
    DamageAssessment,
    Detection,
    GeospatialRecord,
    Mission,
    Report,
    RescueResource,
    ResourceDeployment,
    RiskAssessment,
    UploadedFile,
)
from app.database.session import get_db
from app.routing.router import load_road_network
from app.utils.file_utils import path_to_media_url

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/dashboard")
def get_dashboard(mission_id: Optional[int] = None, db: Session = Depends(get_db)):
    missions = db.query(Mission).all()
    mission_map = {m.id: m for m in missions}

    files_q = db.query(UploadedFile).filter(UploadedFile.processed.is_(True))
    det_q = db.query(Detection)
    dmg_q = db.query(DamageAssessment)
    risk_q = db.query(RiskAssessment)
    geo_q = db.query(GeospatialRecord).filter(
        GeospatialRecord.estimated_lat.isnot(None),
        GeospatialRecord.estimated_lon.isnot(None),
    )
    dep_q = db.query(ResourceDeployment).filter(ResourceDeployment.status == "approved")
    rep_q = db.query(Report)

    if mission_id is not None:
        files_q = files_q.filter(UploadedFile.mission_id == mission_id)
        det_q = det_q.filter(Detection.mission_id == mission_id)
        dmg_q = dmg_q.filter(DamageAssessment.mission_id == mission_id)
        risk_q = risk_q.filter(RiskAssessment.mission_id == mission_id)
        geo_q = geo_q.filter(GeospatialRecord.mission_id == mission_id)
        dep_q = dep_q.filter(ResourceDeployment.mission_id == mission_id)
        rep_q = rep_q.filter(Report.mission_id == mission_id)

    processed_files = files_q.all()
    detections = det_q.all()
    damages = dmg_q.all()
    risks = risk_q.all()
    geos = geo_q.all()
    approved_deps = dep_q.all()
    reports = rep_q.order_by(Report.created_at.desc()).limit(5).all()
    resources = db.query(RescueResource).all()

    images_analyzed = sum(1 for f in processed_files if f.media_type == "image")
    videos_analyzed = sum(1 for f in processed_files if f.media_type == "video")
    people_detected = sum(1 for d in detections if d.class_name == "person")
    vehicles_detected = sum(
        1 for d in detections if d.class_name in {"car", "truck", "bus", "motorcycle"}
    )

    valid_buildings_count = (
        mission_map[mission_id].valid_building_count
        if mission_id is not None and mission_id in mission_map
        else sum(m.valid_building_count for m in missions)
    )
    potentially_damaged_areas = sum(len(d.affected_regions_json or []) for d in damages)
    high_priority_locations = sum(
        1 for r in risks if r.risk_level in {"HIGH", "CRITICAL"}
    )
    active_rescue_teams = sum(
        d.quantity_recommended for d in approved_deps if d.resource_category == "Rescue teams"
    )
    available_resources = sum(r.available_quantity for r in resources)

    class_counts = Counter(d.class_name for d in detections)
    detection_stats = [
        {"class_name": k, "count": v} for k, v in class_counts.most_common(8)
    ]

    risk_counts = Counter(r.risk_level for r in risks)
    risk_palette = {
        "CRITICAL": "#ef4444",
        "HIGH": "#f97316",
        "MODERATE": "#facc15",
        "LOW": "#10b981",
    }
    risk_distribution = [
        {"level": lvl, "count": risk_counts.get(lvl, 0), "color": color}
        for lvl, color in risk_palette.items()
    ]
    severity_overview = [
        {"level": lvl, "count": risk_counts.get(lvl, 0)}
        for lvl in ("CRITICAL", "HIGH", "MODERATE", "LOW")
    ]

    # Timeline grouped by mission date
    timeline_bucket = defaultdict(lambda: {"missions": 0, "detections": 0})
    for m in missions:
        day = m.created_at.strftime("%m-%d")
        timeline_bucket[day]["missions"] += 1
    for d in detections:
        day = d.created_at.strftime("%m-%d")
        timeline_bucket[day]["detections"] += 1
    mission_timeline = [
        {"date": day, **vals} for day, vals in sorted(timeline_bucket.items())
    ]

    # Latest agent execution status across 7 specialist agents
    agent_names = [
        "VisionAgent",
        "DamageAssessmentAgent",
        "GeoIntelligenceAgent",
        "RiskAnalysisAgent",
        "RouteIntelligenceAgent",
        "ResourceAllocationAgent",
        "MissionCommanderAgent",
    ]
    agent_statuses = []
    for ag in agent_names:
        aq = db.query(AgentExecution).filter(AgentExecution.agent_name == ag)
        if mission_id is not None:
            aq = aq.filter(AgentExecution.mission_id == mission_id)
        last_ex = aq.order_by(AgentExecution.id.desc()).first()
        agent_statuses.append(
            {
                "agent_name": ag,
                "status": last_ex.status if last_ex else "pending",
                "last_duration_ms": last_ex.duration_ms if last_ex else None,
                "mission_id": last_ex.mission_id if last_ex else None,
            }
        )

    recent_alerts = [
        {
            "id": f"risk-{r.id}",
            "mission_id": r.mission_id,
            "mission_name": mission_map.get(r.mission_id).name
            if r.mission_id in mission_map
            else f"Mission #{r.mission_id}",
            "severity": r.risk_level,
            "message": f"{r.zone_name}: score {r.risk_score:.1f}/100 ({r.detected_people} people, {r.flood_extent_pct:.1f}% visual impact).",
            "timestamp": r.created_at.isoformat(),
            "is_demo": r.is_simulated,
        }
        for r in sorted(risks, key=lambda x: x.created_at, reverse=True)[:6]
    ]

    latest_reports = [
        {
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
        for rep in reports
    ]

    map_preview_points = []
    for g in geos[:60]:
        map_preview_points.append(
            {
                "id": f"g-{g.id}",
                "category": "person" if g.object_class == "person" else "vehicle",
                "label": f"{g.object_class.title()}",
                "lat": g.estimated_lat,
                "lon": g.estimated_lon,
                "georef_status": g.georef_status,
                "uncertainty_meters": g.uncertainty_meters,
                "is_simulated": g.is_simulated,
                "details": {},
            }
        )
    for r in risks:
        if r.latitude is not None and r.longitude is not None:
            map_preview_points.append(
                {
                    "id": f"r-{r.id}",
                    "category": "high_risk" if r.risk_level in {"HIGH", "CRITICAL"} else "affected_region",
                    "label": r.zone_name,
                    "lat": r.latitude,
                    "lon": r.longitude,
                    "risk_level": r.risk_level,
                    "is_simulated": r.is_simulated,
                    "details": {},
                }
            )
    if mission_id and mission_id in mission_map:
        m_obj = mission_map[mission_id]
        net = load_road_network(m_obj.latitude, m_obj.longitude)
        for n in net["nodes"]:
            if n["type"] in {"hospital", "shelter", "rescue_station"}:
                map_preview_points.append(
                    {
                        "id": f"n-{n['id']}",
                        "category": n["type"],
                        "label": n["name"],
                        "lat": n["lat"],
                        "lon": n["lon"],
                        "is_simulated": m_obj.is_demo,
                        "details": {},
                    }
                )

    return {
        "total_missions": len(missions),
        "images_analyzed": images_analyzed,
        "videos_analyzed": videos_analyzed,
        "people_detected": people_detected,
        "vehicles_detected": vehicles_detected,
        "valid_buildings_count": valid_buildings_count,
        "potentially_damaged_areas": potentially_damaged_areas,
        "high_priority_locations": high_priority_locations,
        "active_rescue_teams": active_rescue_teams,
        "available_resources": available_resources,
        "demo_missions_count": sum(1 for m in missions if m.is_demo),
        "severity_overview": severity_overview,
        "mission_timeline": mission_timeline,
        "detection_stats": detection_stats,
        "risk_distribution": risk_distribution,
        "agent_statuses": agent_statuses,
        "recent_alerts": recent_alerts,
        "latest_reports": latest_reports,
        "map_preview_points": map_preview_points,
    }


@router.get("/settings")
def get_runtime_settings():
    return {
        "default_conf_threshold": settings.DEFAULT_CONF_THRESHOLD,
        "default_frame_stride": settings.DEFAULT_FRAME_STRIDE,
        "max_upload_mb": settings.MAX_UPLOAD_MB,
        "geo_target_error_m": settings.GEO_TARGET_ERROR_M,
    }


@router.patch("/settings")
def update_runtime_settings(payload: dict):
    if "default_conf_threshold" in payload:
        settings.DEFAULT_CONF_THRESHOLD = float(payload["default_conf_threshold"])
    if "default_frame_stride" in payload:
        settings.DEFAULT_FRAME_STRIDE = int(payload["default_frame_stride"])
    if "max_upload_mb" in payload:
        settings.MAX_UPLOAD_MB = int(payload["max_upload_mb"])
    if "geo_target_error_m" in payload:
        settings.GEO_TARGET_ERROR_M = float(payload["geo_target_error_m"])
    return get_runtime_settings()
