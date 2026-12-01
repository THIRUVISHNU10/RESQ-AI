from typing import Any, Dict, List

from geopy.distance import geodesic

from app.agents.base import AgentOutput, BaseAgent
from app.database.models import (
    DamageAssessment,
    Detection,
    GeospatialRecord,
    Mission,
    RescueResource,
    RiskAssessment,
)
from app.database.session import SessionLocal
from app.risk.risk_engine import compute_zone_risk
from app.routing.router import load_road_network


class RiskAnalysisAgent(BaseAgent):
    agent_name = "RiskAnalysisAgent"
    stage_order = 4

    def _run(self, payload: Dict[str, Any], logs: List[str]) -> AgentOutput:
        mission_id = int(payload["mission_id"])
        db = SessionLocal()
        try:
            mission = db.query(Mission).filter(Mission.id == mission_id).first()
            if not mission:
                raise ValueError(f"Mission {mission_id} not found")

            people_total = (
                db.query(Detection)
                .filter(Detection.mission_id == mission_id, Detection.class_name == "person")
                .count()
            )
            latest_damage = (
                db.query(DamageAssessment)
                .filter(DamageAssessment.mission_id == mission_id)
                .order_by(DamageAssessment.created_at.desc())
                .first()
            )
            change_pct = float(latest_damage.change_percentage) if latest_damage else 0.0

            net = load_road_network(mission.latitude, mission.longitude)
            open_segs = sum(1 for s in net["segments"] if s["status"] == "open")
            road_access = open_segs / max(1, len(net["segments"]))

            hospitals = [n for n in net["nodes"] if n["type"] == "hospital"]
            shelters = [n for n in net["nodes"] if n["type"] == "shelter"]
            avail_units = sum(
                r.available_quantity for r in db.query(RescueResource).all()
            )

            def nearest_dist(lat: float | None, lon: float | None, targets: List[Dict[str, Any]]) -> float:
                if lat is None or lon is None or not targets:
                    return 2.5
                return round(
                    min(float(geodesic((lat, lon), (t["lat"], t["lon"])).kilometers) for t in targets),
                    2,
                )

            # Build zones from georeferenced records or affected network nodes + primary mission location
            geo_people = (
                db.query(GeospatialRecord)
                .filter(
                    GeospatialRecord.mission_id == mission_id,
                    GeospatialRecord.object_class == "person",
                    GeospatialRecord.estimated_lat.isnot(None),
                )
                .all()
            )

            zones_input: List[Dict[str, Any]] = []
            affected_nodes = [n for n in net["nodes"] if n["type"] == "affected_zone"]

            if mission.is_demo and len(affected_nodes) >= 2:
                # Multi-sector evaluation for Chennai Flood Demo
                sector_weights = [
                    (affected_nodes[0], max(people_total, 8), max(change_pct, 26.5), int(mission.valid_building_count * 0.45), 0.58),
                    (affected_nodes[1], max(people_total // 2, 5), max(change_pct * 0.8, 19.2), int(mission.valid_building_count * 0.30), 0.65),
                    (affected_nodes[2], max(people_total // 3, 3), max(change_pct * 0.55, 11.4), int(mission.valid_building_count * 0.15), 0.78),
                    (affected_nodes[3], 1, max(change_pct * 0.3, 4.5), max(0, mission.valid_building_count - int(mission.valid_building_count * 0.9)), 0.90),
                ]
                for node, ppl, imp, bldgs, r_acc in sector_weights:
                    zones_input.append(
                        {
                            "zone_name": node["name"],
                            "lat": node["lat"],
                            "lon": node["lon"],
                            "people": ppl,
                            "buildings": bldgs,
                            "impact_pct": imp,
                            "road_acc": r_acc,
                        }
                    )
            else:
                z_lat = mission.latitude if mission.latitude is not None else (
                    geo_people[0].estimated_lat if geo_people else None
                )
                z_lon = mission.longitude if mission.longitude is not None else (
                    geo_people[0].estimated_lon if geo_people else None
                )
                zones_input.append(
                    {
                        "zone_name": f"{mission.location_name} — Primary Zone",
                        "lat": z_lat,
                        "lon": z_lon,
                        "people": people_total,
                        "buildings": mission.valid_building_count,
                        "impact_pct": change_pct,
                        "road_acc": road_access,
                    }
                )

            # Replace existing risk scores for this mission
            db.query(RiskAssessment).filter(RiskAssessment.mission_id == mission_id).delete()

            created_rows: List[RiskAssessment] = []
            for z in zones_input:
                h_km = nearest_dist(z["lat"], z["lon"], hospitals)
                s_km = nearest_dist(z["lat"], z["lon"], shelters)
                scored = compute_zone_risk(
                    zone_name=z["zone_name"],
                    latitude=z["lat"],
                    longitude=z["lon"],
                    detected_people=z["people"],
                    damaged_buildings_input=z["buildings"],
                    flood_extent_pct=z["impact_pct"],
                    road_accessibility_score=z["road_acc"],
                    nearest_hospital_km=h_km,
                    nearest_shelter_km=s_km,
                    available_resource_units=avail_units,
                    is_simulated=mission.is_demo,
                )
                row = RiskAssessment(
                    mission_id=mission_id,
                    zone_name=scored["zone_name"],
                    latitude=scored["latitude"],
                    longitude=scored["longitude"],
                    risk_score=scored["risk_score"],
                    risk_level=scored["risk_level"],
                    detected_people=scored["detected_people"],
                    damaged_buildings_input=scored["damaged_buildings_input"],
                    flood_extent_pct=scored["flood_extent_pct"],
                    road_accessibility_score=scored["road_accessibility_score"],
                    nearest_hospital_km=scored["nearest_hospital_km"],
                    nearest_shelter_km=scored["nearest_shelter_km"],
                    factors_json=scored["factors"],
                    evidence_json=scored["evidence"],
                    recommended_response=scored["recommended_response"],
                    disclaimer=scored["disclaimer"],
                    is_simulated=scored["is_simulated"],
                )
                db.add(row)
                created_rows.append(row)

            db.commit()
            for r in created_rows:
                db.refresh(r)

            created_rows.sort(key=lambda r: r.risk_score, reverse=True)
            top = created_rows[0]
            logs.append(f"Scored {len(created_rows)} zone(s); top priority '{top.zone_name}' = {top.risk_score}/100 ({top.risk_level}).")

            return AgentOutput(
                agent_name=self.agent_name,
                stage_order=self.stage_order,
                status="completed",
                input_summary={
                    "mission_id": mission_id,
                    "people_detected": people_total,
                    "valid_building_count": mission.valid_building_count,
                    "visual_change_pct": change_pct,
                },
                output_summary={
                    "zones_scored": len(created_rows),
                    "top_zone": top.zone_name,
                    "top_score": top.risk_score,
                    "top_level": top.risk_level,
                },
                findings=[
                    f"Scored {len(created_rows)} zone(s). Highest urgency: '{top.zone_name}' ({top.risk_score:.1f}/100 — {top.risk_level})."
                ],
                evidence=top.evidence_json + [top.disclaimer],
                recommendations=[top.recommended_response],
                logs=logs,
            )
        finally:
            db.close()
