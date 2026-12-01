from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.missions import serialize_mission
from app.database.session import get_db
from app.services.demo_loader import load_chennai_demo_mission

router = APIRouter(prefix="/api/demo", tags=["demo"])


@router.post("/load")
async def load_demo_mission(db: Session = Depends(get_db)):
    mission = await load_chennai_demo_mission(db)
    return {
        "mission": serialize_mission(mission, db),
        "message": "Chennai Flood Emergency Response demonstration mission loaded (SIMULATION MODE).",
        "is_demo": True,
    }
