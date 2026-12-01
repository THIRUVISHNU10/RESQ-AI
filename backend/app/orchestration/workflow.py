import asyncio
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

from app.agents.base import AgentOutput
from app.agents.commander_agent import MissionCommanderAgent
from app.agents.damage_agent import DamageAssessmentAgent
from app.agents.geo_agent import GeoIntelligenceAgent
from app.agents.resource_agent import ResourceAllocationAgent
from app.agents.risk_agent import RiskAnalysisAgent
from app.agents.route_agent import RouteIntelligenceAgent
from app.agents.vision_agent import VisionAgent
from app.database.models import AgentExecution, Mission, UploadedFile
from app.database.session import SessionLocal
from app.services.ws_manager import ws_manager


def _persist_execution(mission_id: int, run_id: str, out: AgentOutput) -> AgentExecution:
    db = SessionLocal()
    try:
        row = AgentExecution(
            mission_id=mission_id,
            run_id=run_id,
            agent_name=out.agent_name,
            stage_order=out.stage_order,
            status=out.status,
            started_at=out.started_at,
            completed_at=out.completed_at,
            duration_ms=out.duration_ms,
            input_summary_json=out.input_summary,
            output_summary_json=out.output_summary,
            findings_json=out.findings,
            evidence_json=out.evidence,
            errors_json=out.errors,
            recommendations_json=out.recommendations,
            logs_json=out.logs,
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return row
    finally:
        db.close()


def _run_data_validation(mission_id: int) -> AgentOutput:
    started = datetime.now(timezone.utc)
    db = SessionLocal()
    try:
        mission = db.query(Mission).filter(Mission.id == mission_id).first()
        if not mission:
            raise ValueError(f"Mission {mission_id} not found")
        files = db.query(UploadedFile).filter(UploadedFile.mission_id == mission_id).all()
        completed = datetime.now(timezone.utc)
        gps_files = sum(1 for f in files if f.gps_lat is not None and f.gps_lon is not None)
        return AgentOutput(
            agent_name="DataValidation",
            stage_order=0,
            status="completed",
            started_at=started,
            completed_at=completed,
            duration_ms=max(1, int((completed - started).total_seconds() * 1000)),
            input_summary={"mission_id": mission_id, "mission_code": mission.mission_code},
            output_summary={
                "files_count": len(files),
                "gps_tagged_files": gps_files,
                "valid_building_count": mission.valid_building_count,
            },
            findings=[
                f"Validated mission '{mission.name}' ({mission.disaster_type}) with {len(files)} uploaded asset(s).",
                f"{gps_files} asset(s) contain EXIF or manual GPS coordinates.",
            ],
            evidence=[f"Mission coordinates: ({mission.latitude}, {mission.longitude})."],
            recommendations=["Proceeding to concurrent VisionAgent and DamageAssessmentAgent stages."],
            logs=[f"[{completed.isoformat()}] DataValidation passed."],
        )
    finally:
        db.close()


async def run_mission_workflow(
    mission_id: int,
    conf_threshold: float = 0.25,
    frame_stride: int = 5,
) -> Dict[str, Any]:
    run_id = f"RUN-{uuid.uuid4().hex[:8].upper()}"
    persisted_rows: List[AgentExecution] = []

    await ws_manager.broadcast(
        mission_id,
        {
            "type": "workflow_started",
            "agent_name": "Orchestrator",
            "status": "running",
            "message": f"Started 7-agent disaster intelligence workflow ({run_id}).",
        },
    )

    val_out = await asyncio.to_thread(_run_data_validation, mission_id)
    persisted_rows.append(_persist_execution(mission_id, run_id, val_out))
    await ws_manager.broadcast(
        mission_id,
        {
            "type": "agent_completed",
            "agent_name": val_out.agent_name,
            "status": val_out.status,
            "message": val_out.findings[0] if val_out.findings else "Data validated",
        },
    )

    vision_agent = VisionAgent()
    damage_agent = DamageAssessmentAgent()
    await ws_manager.broadcast(
        mission_id,
        {
            "type": "stage_started",
            "agent_name": "VisionAgent + DamageAssessmentAgent",
            "status": "running",
            "message": "Executing VisionAgent and DamageAssessmentAgent concurrently on CPU...",
        },
    )
    vision_out, damage_out = await asyncio.gather(
        asyncio.to_thread(
            vision_agent.execute,
            {
                "mission_id": mission_id,
                "conf_threshold": conf_threshold,
                "frame_stride": frame_stride,
            },
        ),
        asyncio.to_thread(damage_agent.execute, {"mission_id": mission_id}),
    )
    persisted_rows.append(_persist_execution(mission_id, run_id, vision_out))
    persisted_rows.append(_persist_execution(mission_id, run_id, damage_out))
    await ws_manager.broadcast(
        mission_id,
        {
            "type": "agent_completed",
            "agent_name": "VisionAgent & DamageAssessmentAgent",
            "status": "completed",
            "message": f"Vision: {vision_out.status} | Damage: {damage_out.status}",
        },
    )

    geo_agent = GeoIntelligenceAgent()
    geo_out = await asyncio.to_thread(geo_agent.execute, {"mission_id": mission_id})
    persisted_rows.append(_persist_execution(mission_id, run_id, geo_out))
    await ws_manager.broadcast(
        mission_id,
        {
            "type": "agent_completed",
            "agent_name": geo_out.agent_name,
            "status": geo_out.status,
            "message": geo_out.findings[1] if len(geo_out.findings) > 1 else "Georeferencing finished.",
        },
    )

    risk_agent = RiskAnalysisAgent()
    risk_out = await asyncio.to_thread(risk_agent.execute, {"mission_id": mission_id})
    persisted_rows.append(_persist_execution(mission_id, run_id, risk_out))
    await ws_manager.broadcast(
        mission_id,
        {
            "type": "agent_completed",
            "agent_name": risk_out.agent_name,
            "status": risk_out.status,
            "message": risk_out.findings[0] if risk_out.findings else "Risk scoring finished.",
        },
    )

    route_agent = RouteIntelligenceAgent()
    resource_agent = ResourceAllocationAgent()
    route_out, resource_out = await asyncio.gather(
        asyncio.to_thread(route_agent.execute, {"mission_id": mission_id}),
        asyncio.to_thread(resource_agent.execute, {"mission_id": mission_id}),
    )
    persisted_rows.append(_persist_execution(mission_id, run_id, route_out))
    persisted_rows.append(_persist_execution(mission_id, run_id, resource_out))
    await ws_manager.broadcast(
        mission_id,
        {
            "type": "agent_completed",
            "agent_name": "RouteIntelligenceAgent & ResourceAllocationAgent",
            "status": "completed",
            "message": f"Route: {route_out.status} | Resources: {resource_out.status}",
        },
    )

    specialist_outputs = {
        "VisionAgent": vision_out,
        "DamageAssessmentAgent": damage_out,
        "GeoIntelligenceAgent": geo_out,
        "RiskAnalysisAgent": risk_out,
        "RouteIntelligenceAgent": route_out,
        "ResourceAllocationAgent": resource_out,
    }
    commander = MissionCommanderAgent()
    cmd_out = await asyncio.to_thread(
        commander.execute,
        {"mission_id": mission_id, "specialist_outputs": specialist_outputs},
    )
    persisted_rows.append(_persist_execution(mission_id, run_id, cmd_out))
    await ws_manager.broadcast(
        mission_id,
        {
            "type": "workflow_completed",
            "agent_name": cmd_out.agent_name,
            "status": cmd_out.status,
            "message": f"Final Emergency Response Plan ready ({run_id}).",
        },
    )

    return {
        "run_id": run_id,
        "mission_id": mission_id,
        "status": cmd_out.status,
        "agent_executions": persisted_rows,
        "response_plan": cmd_out.output_summary,
    }
