from typing import Any, Dict, List

from app.agents.base import AgentOutput, BaseAgent
from app.database.models import Mission, RiskAssessment
from app.database.session import SessionLocal
from app.routing.router import compute_emergency_routes, load_road_network


class RouteIntelligenceAgent(BaseAgent):
    agent_name = "RouteIntelligenceAgent"
    stage_order = 5

    def _run(self, payload: Dict[str, Any], logs: List[str]) -> AgentOutput:
        mission_id = int(payload["mission_id"])
        db = SessionLocal()
        try:
            mission = db.query(Mission).filter(Mission.id == mission_id).first()
            if not mission:
                raise ValueError(f"Mission {mission_id} not found")

            net = load_road_network(mission.latitude, mission.longitude)
            stations = [n for n in net["nodes"] if n["type"] == "rescue_station"]
            destinations = [n for n in net["nodes"] if n["type"] == "affected_zone"]

            top_risk = (
                db.query(RiskAssessment)
                .filter(RiskAssessment.mission_id == mission_id)
                .order_by(RiskAssessment.risk_score.desc())
                .first()
            )
            dest_node = destinations[0]
            if top_risk:
                for d in destinations:
                    if d["name"] == top_risk.zone_name:
                        dest_node = d
                        break

            station_node = stations[0]
            route_plan = compute_emergency_routes(
                mission_id=mission_id,
                station_id=station_node["id"],
                destination_id=dest_node["id"],
                algorithm="dijkstra",
                center_lat=mission.latitude,
                center_lon=mission.longitude,
            )
            prim = route_plan["primary_route"]
            alt = route_plan["alternative_route"]
            blocked_cnt = sum(1 for s in route_plan["road_network"] if s["status"] == "blocked")
            flooded_cnt = sum(1 for s in route_plan["road_network"] if s["status"] == "flooded")

            findings = [
                f"Evaluated {len(route_plan['road_network'])} corridor segment(s): {blocked_cnt} blocked, {flooded_cnt} flooded.",
                (
                    f"Primary route from {station_node['name']} to {dest_node['name']}: "
                    f"{prim['total_distance_km']:.2f} km (~{prim['estimated_time_min']:.0f} min) [{prim['condition_status']}]."
                )
                if prim["found"]
                else "No accessible primary route under current closures.",
            ]
            if alt and alt.get("found"):
                findings.append(
                    f"Alternative detour route identified: {alt['total_distance_km']:.2f} km (~{alt['estimated_time_min']:.0f} min)."
                )

            evidence = prim["notes"] + [route_plan["disclaimer"]]
            recs = [
                "Dispatch convoy along primary provisional corridor while avoiding flooded/blocked segments; verify ground passability via forward scout."
            ]

            logs.append(f"RouteIntelligence computed primary={prim['total_distance_km']}km, provisional={prim['is_provisional']}.")

            return AgentOutput(
                agent_name=self.agent_name,
                stage_order=self.stage_order,
                status="completed",
                input_summary={
                    "station": station_node["name"],
                    "destination": dest_node["name"],
                    "algorithm": "dijkstra",
                },
                output_summary={
                    "primary_found": prim["found"],
                    "primary_distance_km": prim["total_distance_km"],
                    "alternative_distance_km": alt["total_distance_km"] if alt and alt.get("found") else None,
                    "blocked_segments": blocked_cnt,
                    "flooded_segments": flooded_cnt,
                    "is_provisional": route_plan["is_provisional"],
                },
                findings=findings,
                evidence=evidence,
                recommendations=recs,
                logs=logs,
            )
        finally:
            db.close()
