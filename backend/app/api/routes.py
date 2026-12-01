from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.models import Mission
from app.database.session import get_db
from app.routing.router import compute_emergency_routes, load_road_network
from app.schemas.schemas import RoutePlanRequest

router = APIRouter(prefix="/api/routes", tags=["routes"])


@router.get("/missions/{mission_id}/network")
def get_mission_road_network(mission_id: int, db: Session = Depends(get_db)):
    mission = db.query(Mission).filter(Mission.id == mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")
    net = load_road_network(mission.latitude, mission.longitude)
    stations = [n for n in net["nodes"] if n["type"] == "rescue_station"]
    destinations = [n for n in net["nodes"] if n["type"] in {"affected_zone", "hospital", "shelter"}]
    return {
        "stations": stations,
        "destinations": destinations,
        "road_network": net["segments"],
        "metadata": net["metadata"],
    }


@router.post("/plan")
def plan_emergency_route(payload: RoutePlanRequest, db: Session = Depends(get_db)):
    mission = db.query(Mission).filter(Mission.id == payload.mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")
    try:
        return compute_emergency_routes(
            mission_id=mission.id,
            station_id=payload.station_id,
            destination_id=payload.destination_id,
            algorithm=payload.algorithm,
            blocked_segment_ids=payload.blocked_segment_ids,
            flooded_segment_ids=payload.flooded_segment_ids,
            center_lat=mission.latitude,
            center_lon=mission.longitude,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
