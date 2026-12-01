from typing import Any, Dict, List

from app.agents.base import AgentOutput, BaseAgent
from app.database.models import Mission, RescueResource, RiskAssessment
from app.database.session import SessionLocal
from app.resources.allocator import generate_allocation_recommendations


class ResourceAllocationAgent(BaseAgent):
    agent_name = "ResourceAllocationAgent"
    stage_order = 6

    def _run(self, payload: Dict[str, Any], logs: List[str]) -> AgentOutput:
        mission_id = int(payload["mission_id"])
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
            inventory = db.query(RescueResource).all()
            total_avail = sum(r.available_quantity for r in inventory)

            if not risks or not inventory or total_avail == 0:
                return AgentOutput(
                    agent_name=self.agent_name,
                    stage_order=self.stage_order,
                    status="skipped",
                    input_summary={
                        "risk_zones": len(risks),
                        "inventory_items": len(inventory),
                        "available_units": total_avail,
                    },
                    output_summary={"proposals_created": 0},
                    findings=["Resource allocation skipped due to missing risk assessments or empty inventory."],
                    evidence=[f"Available inventory units = {total_avail}."],
                    recommendations=["Add rescue inventory in Resource Allocation and run RiskAnalysisAgent first."],
                    logs=logs + ["Skipped: insufficient inventory or risk records."],
                )

            created = generate_allocation_recommendations(db, mission, risks)
            total_units = sum(d.quantity_recommended for d in created)
            logs.append(
                f"Generated {len(created)} pending_approval deployment proposal(s) covering {total_units} unit(s)."
            )

            return AgentOutput(
                agent_name=self.agent_name,
                stage_order=self.stage_order,
                status="completed",
                input_summary={
                    "risk_zones": len(risks),
                    "available_inventory_units": total_avail,
                },
                output_summary={
                    "proposals_created": len(created),
                    "total_units_proposed": total_units,
                    "approval_required": True,
                },
                findings=[
                    f"Proposed {len(created)} resource deployment(s) ({total_units} total units) prioritized by risk score.",
                    "All allocations stay strictly within available inventory quantities.",
                ],
                evidence=[
                    f"Proposed across {len({d.zone_name for d in created})} zone(s).",
                    "Status of all new deployments: 'pending_approval' (awaiting human commander sign-off).",
                ],
                recommendations=[
                    "Review and approve/reject pending deployment proposals in Resource Allocation before field dispatch."
                ],
                logs=logs,
            )
        finally:
            db.close()
