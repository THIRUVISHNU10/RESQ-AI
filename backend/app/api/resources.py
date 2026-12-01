from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.models import Mission, RescueResource, ResourceDeployment, RiskAssessment
from app.database.session import get_db
from app.resources.allocator import generate_allocation_recommendations
from app.schemas.schemas import DeploymentDecision, ResourceCreate, ResourceUpdate

router = APIRouter(prefix="/api/resources", tags=["resources"])


@router.get("")
def list_resources(db: Session = Depends(get_db)):
    return db.query(RescueResource).order_by(RescueResource.category.asc(), RescueResource.id.asc()).all()


@router.post("", status_code=201)
def create_resource(payload: ResourceCreate, db: Session = Depends(get_db)):
    if payload.available_quantity > payload.total_quantity:
        raise HTTPException(
            status_code=400, detail="available_quantity cannot exceed total_quantity"
        )
    res = RescueResource(
        name=payload.name.strip(),
        category=payload.category.strip(),
        total_quantity=payload.total_quantity,
        available_quantity=payload.available_quantity,
        station_name=payload.station_name.strip(),
        station_lat=payload.station_lat,
        station_lon=payload.station_lon,
        is_demo=False,
    )
    db.add(res)
    db.commit()
    db.refresh(res)
    return res


@router.patch("/{resource_id}")
def update_resource(resource_id: int, payload: ResourceUpdate, db: Session = Depends(get_db)):
    res = db.query(RescueResource).filter(RescueResource.id == resource_id).first()
    if not res:
        raise HTTPException(status_code=404, detail="Resource not found")
    new_total = payload.total_quantity if payload.total_quantity is not None else res.total_quantity
    new_avail = (
        payload.available_quantity
        if payload.available_quantity is not None
        else min(res.available_quantity, new_total)
    )
    if new_avail > new_total:
        raise HTTPException(status_code=400, detail="available_quantity cannot exceed total_quantity")
    res.total_quantity = new_total
    res.available_quantity = new_avail
    db.commit()
    db.refresh(res)
    return res


@router.get("/deployments")
def list_deployments(mission_id: Optional[int] = None, db: Session = Depends(get_db)):
    q = db.query(ResourceDeployment)
    if mission_id is not None:
        q = q.filter(ResourceDeployment.mission_id == mission_id)
    return q.order_by(ResourceDeployment.created_at.desc()).all()


@router.post("/missions/{mission_id}/recommend")
def recommend_deployments(mission_id: int, db: Session = Depends(get_db)):
    mission = db.query(Mission).filter(Mission.id == mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")
    risks = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.mission_id == mission_id)
        .order_by(RiskAssessment.risk_score.desc())
        .all()
    )
    if not risks:
        raise HTTPException(
            status_code=400,
            detail="Run Risk Analysis before generating resource allocation recommendations.",
        )
    return generate_allocation_recommendations(db, mission, risks)


@router.post("/deployments/{deployment_id}/decision")
def decide_deployment(
    deployment_id: int,
    payload: DeploymentDecision,
    db: Session = Depends(get_db),
):
    dep = db.query(ResourceDeployment).filter(ResourceDeployment.id == deployment_id).first()
    if not dep:
        raise HTTPException(status_code=404, detail="Deployment proposal not found")
    if dep.status != "pending_approval":
        raise HTTPException(
            status_code=400,
            detail=f"Deployment already finalized with status '{dep.status}'.",
        )

    if payload.decision == "approved":
        resource = db.query(RescueResource).filter(RescueResource.id == dep.resource_id).first()
        if not resource or resource.available_quantity < dep.quantity_recommended:
            raise HTTPException(
                status_code=409,
                detail="Insufficient available inventory to approve this deployment.",
            )
        resource.available_quantity -= dep.quantity_recommended

    dep.status = payload.decision
    dep.approved_by = payload.approved_by.strip()
    db.commit()
    db.refresh(dep)
    return dep
