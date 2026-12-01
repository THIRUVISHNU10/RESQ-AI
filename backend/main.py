import os

os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT", "1")

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

from app.api import (
    agents,
    damage,
    dashboard,
    demo,
    geospatial,
    missions,
    reports,
    resources,
    risk,
    routes,
    vision,
)
from app.config import settings
from app.database.models import User
from app.database.session import SessionLocal, init_db
from app.services.ws_manager import ws_manager
from app.vision.detector import detector_registry


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        if not db.query(User).filter(User.username == "commander").first():
            db.add(
                User(
                    username="commander",
                    full_name="Emergency Operations Commander",
                    role="commander",
                )
            )
            db.commit()
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="RESQ-AI — Agentic AI-Powered Disaster Intelligence and Emergency Response System",
    lifespan=lifespan,
)

class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Applies baseline HTTP security headers across all responses."""

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
        )
        return response


raw_origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()]
allow_all = "*" in raw_origins
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(GZipMiddleware, minimum_size=500)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if allow_all else raw_origins,
    allow_credentials=False if allow_all else True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

# Mount uploads and outputs for image/video/report retrieval
app.mount("/media/uploads", StaticFiles(directory=str(settings.UPLOAD_DIR)), name="uploads")
app.mount("/media/outputs", StaticFiles(directory=str(settings.OUTPUT_DIR)), name="outputs")

app.include_router(missions.router)
app.include_router(vision.router)
app.include_router(damage.router)
app.include_router(geospatial.router)
app.include_router(agents.router)
app.include_router(risk.router)
app.include_router(routes.router)
app.include_router(resources.router)
app.include_router(reports.router)
app.include_router(dashboard.router)
app.include_router(demo.router)


@app.get("/api/health")
def health_check():
    yolo_det = detector_registry.get("yolov8n")
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "cpu_only": True,
        "yolo_available": yolo_det.is_loaded(),
    }


@app.websocket("/ws/missions/{mission_id}")
async def mission_websocket(websocket: WebSocket, mission_id: int):
    await ws_manager.connect(mission_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(mission_id, websocket)
    except Exception:
        ws_manager.disconnect(mission_id, websocket)
