from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.agents.risk_agent import RiskAnalysisAgent
from app.database.models import Mission, RiskAssessment
from app.database.session import get_db
from app.schemas.schemas import RiskAssessmentOut

router = APIRouter(prefix="/api/risk", tags=["risk"])


def serialize_risk(r: RiskAssessment) -> RiskAssessmentOut:
    return RiskAssessmentOut(
        id=r.id,
        mission_id=r.mission_id,
        zone_name=r.zone_name,
        latitude=r.latitude,
        longitude=r.longitude,
        risk_score=r.risk_score,
        risk_level=r.risk_level,
        detected_people=r.detected_people,
        damaged_buildings_input=r.damaged_buildings_input,
        flood_extent_pct=r.flood_extent_pct,
        road_accessibility_score=r.road_accessibility_score,
        nearest_hospital_km=r.nearest_hospital_km,
        nearest_shelter_km=r.nearest_shelter_km,
        factors=r.factors_json or [],
        evidence=r.evidence_json or [],
        recommended_response=r.recommended_response,
        disclaimer=r.disclaimer,
        is_simulated=r.is_simulated,
        created_at=r.created_at,
    )


@router.get("/missions/{mission_id}", response_model=List[RiskAssessmentOut])
def get_mission_risks(mission_id: int, db: Session = Depends(get_db)):
    mission = db.query(Mission).filter(Mission.id == mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")
    rows = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.mission_id == mission_id)
        .order_by(RiskAssessment.risk_score.desc())
        .all()
    )
    return [serialize_risk(r) for r in rows]


@router.post("/missions/{mission_id}/score", response_model=List[RiskAssessmentOut])
def recalculate_mission_risks(mission_id: int, db: Session = Depends(get_db)):
    mission = db.query(Mission).filter(Mission.id == mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")
    agent = RiskAnalysisAgent()
    agent.execute({"mission_id": mission_id})
    rows = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.mission_id == mission_id)
        .order_by(RiskAssessment.risk_score.desc())
        .all()
    )
    return [serialize_risk(r) for r in rows]
