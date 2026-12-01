import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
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
from app.geospatial.geo_engine import records_to_csv_string, records_to_geojson
from app.routing.router import compute_emergency_routes, load_road_network


def generate_mission_report_bundle(db: Session, mission: Mission) -> Report:
    """Generates PDF, JSON, CSV, and GeoJSON report bundle for a mission."""
    files = db.query(UploadedFile).filter(UploadedFile.mission_id == mission.id).all()
    detections = db.query(Detection).filter(Detection.mission_id == mission.id).all()
    geos = db.query(GeospatialRecord).filter(GeospatialRecord.mission_id == mission.id).all()
    damages = (
        db.query(DamageAssessment)
        .filter(DamageAssessment.mission_id == mission.id)
        .order_by(DamageAssessment.created_at.desc())
        .all()
    )
    risks = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.mission_id == mission.id)
        .order_by(RiskAssessment.risk_score.desc())
        .all()
    )
    deployments = (
        db.query(ResourceDeployment)
        .filter(ResourceDeployment.mission_id == mission.id)
        .all()
    )
    resources = db.query(RescueResource).all()

    latest_exec_row = (
        db.query(AgentExecution)
        .filter(AgentExecution.mission_id == mission.id)
        .order_by(AgentExecution.id.desc())
        .first()
    )
    executions: List[AgentExecution] = []
    if latest_exec_row:
        executions = (
            db.query(AgentExecution)
            .filter(
                AgentExecution.mission_id == mission.id,
                AgentExecution.run_id == latest_exec_row.run_id,
            )
            .order_by(AgentExecution.stage_order.asc())
            .all()
        )

    out_dir = settings.OUTPUT_DIR / f"mission_{mission.id}" / "reports"
    out_dir.mkdir(parents=True, exist_ok=True)
    ts_tag = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    pdf_path = out_dir / f"{mission.mission_code}_report_{ts_tag}.pdf"
    json_path = out_dir / f"{mission.mission_code}_report_{ts_tag}.json"
    csv_path = out_dir / f"{mission.mission_code}_detections_{ts_tag}.csv"
    geojson_path = out_dir / f"{mission.mission_code}_detections_{ts_tag}.geojson"

    # CSV & GeoJSON exports
    csv_path.write_text(records_to_csv_string(geos), encoding="utf-8")
    geojson_path.write_text(json.dumps(records_to_geojson(geos), indent=2), encoding="utf-8")

    # Route accessibility summary
    net = load_road_network(mission.latitude, mission.longitude)
    stations = [n for n in net["nodes"] if n["type"] == "rescue_station"]
    dests = [n for n in net["nodes"] if n["type"] == "affected_zone"]
    route_summary = None
    if stations and dests:
        route_summary = compute_emergency_routes(
            mission.id,
            stations[0]["id"],
            dests[0]["id"],
            center_lat=mission.latitude,
            center_lon=mission.longitude,
        )

    class_counts = dict(Counter(d.class_name for d in detections))
    georef_cnt = sum(1 for g in geos if g.georef_status == "georeferenced")
    approx_cnt = sum(1 for g in geos if g.georef_status == "approximate")
    unref_cnt = sum(1 for g in geos if g.georef_status == "unreferenced")

    limitations = [
        "Standard YOLOv8n COCO weights detect supported object classes (person, car, truck, bus, boat, etc.) and do NOT detect collapsed buildings or floodwater masks.",
        "Before/after image comparisons capture visual pixel & SSIM anomalies; visual differences alone do not confirm structural engineering failure.",
        "Road conditions and rescue routes without live verified sensor telemetry are explicitly labelled PROVISIONAL.",
        "Risk scores (0-100) are transparent heuristic decision-support indices, not validated predictive disaster forecasts.",
    ]
    if mission.is_demo:
        limitations.insert(
            0,
            "SIMULATION MODE: This mission uses simulated Chennai flood demonstration datasets and sample imagery.",
        )

    report_payload: Dict[str, Any] = {
        "mission": {
            "code": mission.mission_code,
            "name": mission.name,
            "disaster_type": mission.disaster_type,
            "location": mission.location_name,
            "coordinates": [mission.latitude, mission.longitude],
            "is_demo": mission.is_demo,
            "valid_building_count": mission.valid_building_count,
            "status": mission.status,
        },
        "data_sources": [
            {
                "filename": f.original_filename,
                "role": f.file_role,
                "media_type": f.media_type,
                "gps": [f.gps_lat, f.gps_lon, f.gps_alt],
            }
            for f in files
        ],
        "object_detections": {
            "total": len(detections),
            "class_counts": class_counts,
        },
        "damage_assessments": [
            {
                "concern_level": d.concern_level,
                "change_percentage": d.change_percentage,
                "ssim_score": d.ssim_score,
                "alignment_method": d.alignment_method,
                "evidence": d.evidence_json,
            }
            for d in damages
        ],
        "georeferencing": {
            "total_records": len(geos),
            "georeferenced": georef_cnt,
            "approximate": approx_cnt,
            "unreferenced": unref_cnt,
        },
        "risk_prioritization": [
            {
                "zone_name": r.zone_name,
                "risk_score": r.risk_score,
                "risk_level": r.risk_level,
                "recommended_response": r.recommended_response,
            }
            for r in risks
        ],
        "route_accessibility": route_summary["primary_route"] if route_summary else None,
        "available_resources": [
            {
                "name": r.name,
                "category": r.category,
                "available": r.available_quantity,
                "total": r.total_quantity,
            }
            for r in resources
        ],
        "recommended_deployments": [
            {
                "zone": dep.zone_name,
                "resource": dep.resource_name,
                "quantity": dep.quantity_recommended,
                "status": dep.status,
                "rationale": dep.rationale,
            }
            for dep in deployments
        ],
        "agent_executions": [
            {
                "agent": ex.agent_name,
                "status": ex.status,
                "duration_ms": ex.duration_ms,
                "findings": ex.findings_json,
            }
            for ex in executions
        ],
        "limitations": limitations,
    }
    json_path.write_text(json.dumps(report_payload, indent=2, default=str), encoding="utf-8")

    # Build PDF Report via ReportLab
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        rightMargin=1.5 * cm,
        leftMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
    )
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("H1", parent=styles["Heading1"], textColor=colors.HexColor("#0f172a"), fontSize=16)
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], textColor=colors.HexColor("#0284c7"), fontSize=12, spaceBefore=10)
    body = styles["BodyText"]

    story: List[Any] = [
        Paragraph(f"RESQ-AI Disaster Intelligence Report — {mission.mission_code}", h1),
        Paragraph(
            f"<b>Mission:</b> {mission.name} | <b>Type:</b> {mission.disaster_type.upper()} | "
            f"<b>Location:</b> {mission.location_name} | <b>Mode:</b> {'SIMULATION DEMO' if mission.is_demo else 'OPERATIONAL'}",
            body,
        ),
        Spacer(1, 8),
        Paragraph("1. Object Detection & Data Sources", h2),
        Paragraph(
            f"Files uploaded: {len(files)}. Total detections: {len(detections)}. "
            f"Class breakdown: {json.dumps(class_counts)}. Valid GIS building count input: {mission.valid_building_count}.",
            body,
        ),
    ]

    # Embed up to 2 annotated/damage images if present on disk
    img_candidates: List[tuple[str, Path]] = []
    for f in files:
        if f.annotated_path and Path(f.annotated_path).exists() and Path(f.annotated_path).suffix.lower() in {".jpg", ".jpeg", ".png"}:
            img_candidates.append((f"Annotated Detection: {f.original_filename}", Path(f.annotated_path)))
            break
    if damages and damages[0].overlay_image_path and Path(damages[0].overlay_image_path).exists():
        img_candidates.append(("Before/After Visual Change Overlay", Path(damages[0].overlay_image_path)))

    for caption, img_p in img_candidates:
        try:
            story.append(Spacer(1, 6))
            story.append(Paragraph(f"<i>{caption}</i>", body))
            story.append(RLImage(str(img_p), width=14 * cm, height=8 * cm, kind="proportional"))
        except Exception:
            pass

    story.append(Paragraph("2. Visual Damage & Georeferencing Summary", h2))
    if damages:
        d0 = damages[0]
        story.append(
            Paragraph(
                f"Latest assessment: <b>{d0.concern_level}</b> ({d0.change_percentage:.2f}% changed pixels, "
                f"SSIM={d0.ssim_score:.3f}, alignment={d0.alignment_method}).",
                body,
            )
        )
    else:
        story.append(Paragraph("No before/after comparison recorded.", body))

    story.append(
        Paragraph(
            f"Georeferencing records: {len(geos)} total — {georef_cnt} georeferenced, "
            f"{approx_cnt} approximate, {unref_cnt} unreferenced.",
            body,
        )
    )

    story.append(Paragraph("3. Risk Prioritization Ranking", h2))
    if risks:
        r_rows = [["Zone", "Score", "Level", "People", "Buildings", "Impact %"]]
        for r in risks:
            r_rows.append(
                [
                    r.zone_name[:32],
                    f"{r.risk_score:.1f}",
                    r.risk_level,
                    str(r.detected_people),
                    str(r.damaged_buildings_input),
                    f"{r.flood_extent_pct:.1f}%",
                ]
            )
        t = Table(r_rows, colWidths=[5.5 * cm, 2 * cm, 2.5 * cm, 2 * cm, 2.5 * cm, 2.5 * cm])
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(t)
    else:
        story.append(Paragraph("No risk assessments calculated.", body))

    story.append(Paragraph("4. Route Accessibility & Resource Deployment", h2))
    if route_summary and route_summary["primary_route"]["found"]:
        pr = route_summary["primary_route"]
        story.append(
            Paragraph(
                f"Primary route ({pr['station_name']} -> {pr['destination_name']}): "
                f"{pr['total_distance_km']:.2f} km (~{pr['estimated_time_min']:.0f} min) [{pr['condition_status']}].",
                body,
            )
        )
    story.append(
        Paragraph(
            f"Inventory items tracked: {len(resources)}. Deployment proposals for mission: {len(deployments)} "
            f"(Approved: {sum(1 for d in deployments if d.status == 'approved')}, "
            f"Pending approval: {sum(1 for d in deployments if d.status == 'pending_approval')}).",
            body,
        )
    )

    story.append(Paragraph("5. Seven-Agent Execution Log", h2))
    if executions:
        ag_rows = [["Agent", "Status", "Duration (ms)", "Key Finding"]]
        for ex in executions:
            first_finding = (ex.findings_json or [""])[0][:65]
            ag_rows.append([ex.agent_name, ex.status, str(ex.duration_ms or 0), first_finding])
        t2 = Table(ag_rows, colWidths=[4.2 * cm, 2.3 * cm, 2.3 * cm, 8.2 * cm])
        t2.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0284c7")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(t2)

    story.append(Paragraph("6. Documented Limitations & Assumptions", h2))
    for lim in limitations:
        story.append(Paragraph(f"• {lim}", body))

    doc.build(story)

    summary_text = (
        f"Report for {mission.name}: {len(detections)} object detections, "
        f"{len(risks)} scored zones, {len(deployments)} resource proposals."
    )
    rep = Report(
        mission_id=mission.id,
        title=f"{mission.mission_code} — {mission.name} Intelligence Report",
        summary=summary_text,
        pdf_path=str(pdf_path),
        json_path=str(json_path),
        csv_path=str(csv_path),
        geojson_path=str(geojson_path),
        limitations_json=limitations,
    )
    db.add(rep)
    db.commit()
    db.refresh(rep)
    return rep
