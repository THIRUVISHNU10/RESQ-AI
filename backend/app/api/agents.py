from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.models import AgentExecution, Mission
from app.database.session import get_db
from app.orchestration.workflow import run_mission_workflow
from app.schemas.schemas import OrchestrationRunRequest

router = APIRouter(prefix="/api/agents", tags=["agents"])


def serialize_execution(e: AgentExecution) -> dict:
    return {
        "id": e.id,
        "mission_id": e.mission_id,
        "run_id": e.run_id,
        "agent_name": e.agent_name,
        "stage_order": e.stage_order,
        "status": e.status,
        "started_at": e.started_at,
        "completed_at": e.completed_at,
        "duration_ms": e.duration_ms,
        "input_summary": e.input_summary_json or {},
        "output_summary": e.output_summary_json or {},
        "findings": e.findings_json or [],
        "evidence": e.evidence_json or [],
        "errors": e.errors_json or [],
        "recommendations": e.recommendations_json or [],
        "logs": e.logs_json or [],
    }


@router.get("/missions/{mission_id}")
def get_mission_agent_executions(mission_id: int, db: Session = Depends(get_db)):
    mission = db.query(Mission).filter(Mission.id == mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")

    latest = (
        db.query(AgentExecution)
        .filter(AgentExecution.mission_id == mission_id)
        .order_by(AgentExecution.id.desc())
        .first()
    )
    if not latest:
        return []
    rows = (
        db.query(AgentExecution)
        .filter(
            AgentExecution.mission_id == mission_id,
            AgentExecution.run_id == latest.run_id,
        )
        .order_by(AgentExecution.stage_order.asc())
        .all()
    )
    return [serialize_execution(r) for r in rows]


@router.post("/missions/{mission_id}/run")
async def run_agents_pipeline(
    mission_id: int,
    payload: OrchestrationRunRequest = OrchestrationRunRequest(),
    db: Session = Depends(get_db),
):
    mission = db.query(Mission).filter(Mission.id == mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")

    res = await run_mission_workflow(
        mission_id=mission_id,
        conf_threshold=payload.conf_threshold,
        frame_stride=payload.frame_stride,
    )
    return {
        "run_id": res["run_id"],
        "mission_id": res["mission_id"],
        "status": res["status"],
        "agent_executions": [serialize_execution(r) for r in res["agent_executions"]],
        "response_plan": res["response_plan"],
    }
