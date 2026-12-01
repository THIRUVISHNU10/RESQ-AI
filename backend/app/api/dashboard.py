from collections import defaultdict
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy import func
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
from app.schemas.schemas import RuntimeSettingsUpdate
from app.utils.file_utils import path_to_media_url

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/dashboard")
def get_dashboard(mission_id: Optional[int] = None, db: Session = Depends(get_db)):
    """Aggregates operational dashboard telemetry via SQL COUNT/GROUP BY queries."""
    missions = db.query(Mission).all()
    mission_map = {m.id: m for m in missions}

    def scope(query, model):
        return query.filter(model.mission_id == mission_id) if mission_id is not None else query

    media_rows = (
        scope(
            db.query(UploadedFile.media_type, func.count(UploadedFile.id)).filter(
                UploadedFile.processed.is_(True)
            ),
            UploadedFile,
        )
        .group_by(UploadedFile.media_type)
        .all()
    )
    media_counts = dict(media_rows)
    images_analyzed = media_counts.get("image", 0)
    videos_analyzed = media_counts.get("video", 0)

    class_rows = (
        scope(db.query(Detection.class_name, func.count(Detection.id)), Detection)
        .group_by(Detection.class_name)
        .all()
    )
    class_counts = dict(class_rows)
    people_detected = class_counts.get("person", 0)
    vehicles_detected = sum(
        class_counts.get(k, 0) for k in ("car", "truck", "bus", "motorcycle")
    )
    detection_stats = [
        {"class_name": k, "count": v}
        for k, v in sorted(class_counts.items(), key=lambda x: x[1], reverse=True)[:8]
    ]

    valid_buildings_count = (
        mission_map[mission_id].valid_building_count
        if mission_id is not None and mission_id in mission_map
        else sum(m.valid_building_count for m in missions)
    )

    damages = scope(db.query(DamageAssessment.affected_regions_json), DamageAssessment).all()
    potentially_damaged_areas = sum(len(d[0] or []) for d in damages)

    risks = scope(db.query(RiskAssessment), RiskAssessment).order_by(RiskAssessment.created_at.desc()).all()
    risk_counts = defaultdict(int)
    for r in risks:
        risk_counts[r.risk_level] += 1
    high_priority_locations = risk_counts["HIGH"] + risk_counts["CRITICAL"]

    active_rescue_teams = (
        scope(
            db.query(func.coalesce(func.sum(ResourceDeployment.quantity_recommended), 0)).filter(
                ResourceDeployment.status == "approved",
                ResourceDeployment.resource_category == "Rescue teams",
            ),
            ResourceDeployment,
        ).scalar()
        or 0
    )
    available_resources = (
        db.query(func.coalesce(func.sum(RescueResource.available_quantity), 0)).scalar() or 0
    )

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

    # Timeline aggregated via SQL date grouping on detections + missions
    timeline_bucket = defaultdict(lambda: {"missions": 0, "detections": 0})
    for m in missions:
        timeline_bucket[m.created_at.strftime("%m-%d")]["missions"] += 1
    det_dates = scope(db.query(Detection.created_at), Detection).all()
    for (created_at,) in det_dates:
        timeline_bucket[created_at.strftime("%m-%d")]["detections"] += 1
    mission_timeline = [
        {"date": day, **vals} for day, vals in sorted(timeline_bucket.items())
    ]

    # Latest execution per agent fetched in a single ordered query
    agent_names = [
        "VisionAgent",
        "DamageAssessmentAgent",
        "GeoIntelligenceAgent",
        "RiskAnalysisAgent",
        "RouteIntelligenceAgent",
        "ResourceAllocationAgent",
        "MissionCommanderAgent",
    ]
    all_agent_rows = (
        scope(db.query(AgentExecution), AgentExecution)
        .filter(AgentExecution.agent_name.in_(agent_names))
        .order_by(AgentExecution.id.desc())
        .all()
    )
    latest_by_agent = {}
    for row in all_agent_rows:
        if row.agent_name not in latest_by_agent:
            latest_by_agent[row.agent_name] = row

    agent_statuses = [
        {
            "agent_name": ag,
            "status": latest_by_agent[ag].status if ag in latest_by_agent else "pending",
            "last_duration_ms": latest_by_agent[ag].duration_ms if ag in latest_by_agent else None,
            "mission_id": latest_by_agent[ag].mission_id if ag in latest_by_agent else None,
        }
        for ag in agent_names
    ]

    recent_alerts = [
        {
            "id": f"risk-{r.id}",
            "mission_id": r.mission_id,
            "mission_name": mission_map[r.mission_id].name
            if r.mission_id in mission_map
            else f"Mission #{r.mission_id}",
            "severity": r.risk_level,
            "message": f"{r.zone_name}: score {r.risk_score:.1f}/100 ({r.detected_people} people, {r.flood_extent_pct:.1f}% visual impact).",
            "timestamp": r.created_at.isoformat(),
            "is_demo": r.is_simulated,
        }
        for r in risks[:6]
    ]

    reports = scope(db.query(Report), Report).order_by(Report.created_at.desc()).limit(5).all()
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

    geos = (
        scope(
            db.query(GeospatialRecord).filter(
                GeospatialRecord.estimated_lat.isnot(None),
                GeospatialRecord.estimated_lon.isnot(None),
            ),
            GeospatialRecord,
        )
        .limit(60)
        .all()
    )
    map_preview_points = [
        {
            "id": f"g-{g.id}",
            "category": "person" if g.object_class == "person" else "vehicle",
            "label": g.object_class.title(),
            "lat": g.estimated_lat,
            "lon": g.estimated_lon,
            "georef_status": g.georef_status,
            "uncertainty_meters": g.uncertainty_meters,
            "is_simulated": g.is_simulated,
            "details": {},
        }
        for g in geos
    ]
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
        "active_rescue_teams": int(active_rescue_teams),
        "available_resources": int(available_resources),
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
    """Returns current CPU inference and upload policy configuration."""
    return {
        "default_conf_threshold": settings.DEFAULT_CONF_THRESHOLD,
        "default_frame_stride": settings.DEFAULT_FRAME_STRIDE,
        "max_upload_mb": settings.MAX_UPLOAD_MB,
        "geo_target_error_m": settings.GEO_TARGET_ERROR_M,
    }


@router.patch("/settings")
def update_runtime_settings(payload: RuntimeSettingsUpdate):
    """Updates validated CPU inference and upload configuration bounds."""
    if payload.default_conf_threshold is not None:
        settings.DEFAULT_CONF_THRESHOLD = payload.default_conf_threshold
    if payload.default_frame_stride is not None:
        settings.DEFAULT_FRAME_STRIDE = payload.default_frame_stride
    if payload.max_upload_mb is not None:
        settings.MAX_UPLOAD_MB = payload.max_upload_mb
    if payload.geo_target_error_m is not None:
        settings.GEO_TARGET_ERROR_M = payload.geo_target_error_m
    return get_runtime_settings()
