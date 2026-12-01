from typing import Any, Dict, List

from app.agents.base import AgentOutput, BaseAgent
from app.database.models import (
    DamageAssessment,
    GeospatialRecord,
    Mission,
    ResourceDeployment,
    RiskAssessment,
)
from app.database.session import SessionLocal


class MissionCommanderAgent(BaseAgent):
    agent_name = "MissionCommanderAgent"
    stage_order = 7

    def _run(self, payload: Dict[str, Any], logs: List[str]) -> AgentOutput:
        mission_id = int(payload["mission_id"])
        specialist_outputs: Dict[str, AgentOutput] = payload.get("specialist_outputs", {})

        db = SessionLocal()
        try:
            mission = db.query(Mission).filter(Mission.id == mission_id).first()
            if not mission:
                raise ValueError(f"Mission {mission_id} not found")

            risks = (
                db.query(RiskAssessment)
                .filter(RiskAssessment.mission_id == mission_id)
                .order_by(RiskAssessment.risk_score.desc())
                .all()
            )
            pending_deps = (
                db.query(ResourceDeployment)
                .filter(
                    ResourceDeployment.mission_id == mission_id,
                    ResourceDeployment.status == "pending_approval",
                )
                .count()
            )
            unref_geo = (
                db.query(GeospatialRecord)
                .filter(
                    GeospatialRecord.mission_id == mission_id,
                    GeospatialRecord.georef_status == "unreferenced",
                )
                .count()
            )
            damage_cnt = (
                db.query(DamageAssessment)
                .filter(DamageAssessment.mission_id == mission_id)
                .count()
            )

            missing_gaps: List[str] = []
            if damage_cnt == 0:
                missing_gaps.append("No before/after image comparison available for this mission.")
            if unref_geo > 0:
                missing_gaps.append(
                    f"{unref_geo} detection(s) lack GPS/camera metadata and remain marked unreferenced."
                )
            if mission.valid_building_count == 0:
                missing_gaps.append("No external GIS building-footprint count provided; building exposure weighted as 0.")

            ranked_zones = [
                {
                    "rank": idx + 1,
                    "zone_name": r.zone_name,
                    "risk_score": r.risk_score,
                    "risk_level": r.risk_level,
                    "recommended_response": r.recommended_response,
                }
                for idx, r in enumerate(risks)
            ]

            strategy_recs: List[str] = []
            if risks:
                top = risks[0]
                strategy_recs.append(
                    f"PRIORITY #1: Focus immediate rescue operations on '{top.zone_name}' (Score {top.risk_score:.1f}/100 — {top.risk_level})."
                )
            if pending_deps > 0:
                strategy_recs.append(
                    f"HUMAN APPROVAL GATE: {pending_deps} resource deployment proposal(s) await commander approval."
                )
            route_out = specialist_outputs.get("RouteIntelligenceAgent")
            if route_out and route_out.output_summary.get("primary_found"):
                strategy_recs.append(
                    f"LOGISTICS CORRIDOR: Use primary provisional route ({route_out.output_summary.get('primary_distance_km')} km) avoiding flooded/blocked segments."
                )
            for gap in missing_gaps:
                strategy_recs.append(f"DATA GAP NOTICE: {gap}")

            mission.status = "analyzed"
            db.commit()

            findings = [
                f"Mission Commander synthesized {len(specialist_outputs)} specialist agent reports for '{mission.name}'.",
                f"Ranked {len(ranked_zones)} emergency zone(s) by composite urgency.",
                f"Identified {len(missing_gaps)} information gap(s) for operator transparency.",
            ]
            evidence = [
                f"Specialist status summary: {{ {', '.join(f'{k}: {v.status}' for k, v in specialist_outputs.items())} }}.",
                "All recommendations trace directly to computed detections, OpenCV change metrics, ray-ground projections, and inventory limits.",
            ] + missing_gaps

            logs.append("Mission Commander completed integrated emergency response strategy.")

            return AgentOutput(
                agent_name=self.agent_name,
                stage_order=self.stage_order,
                status="completed",
                input_summary={
                    "mission_code": mission.mission_code,
                    "specialist_agents_received": list(specialist_outputs.keys()),
                },
                output_summary={
                    "mission_status": mission.status,
                    "ranked_locations": ranked_zones,
                    "pending_approvals": pending_deps,
                    "data_gaps": missing_gaps,
                },
                findings=findings,
                evidence=evidence,
                recommendations=strategy_recs,
                logs=logs,
            )
        finally:
            db.close()
