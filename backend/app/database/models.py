from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database.session import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(80), unique=True, nullable=False, index=True)
    full_name = Column(String(120), nullable=False)
    role = Column(String(40), nullable=False, default="commander")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    missions = relationship("Mission", back_populates="owner")


class Mission(Base):
    __tablename__ = "missions"

    id = Column(Integer, primary_key=True, index=True)
    mission_code = Column(String(32), unique=True, nullable=False, index=True)
    name = Column(String(200), nullable=False)
    disaster_type = Column(String(40), nullable=False, index=True)
    location_name = Column(String(200), nullable=False)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    description = Column(Text, default="", nullable=False)
    status = Column(String(40), default="created", nullable=False, index=True)
    is_demo = Column(Boolean, default=False, nullable=False, index=True)
    valid_building_count = Column(Integer, default=0, nullable=False)
    incident_datetime = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    owner = relationship("User", back_populates="missions")
    files = relationship("UploadedFile", back_populates="mission", cascade="all, delete-orphan")
    detections = relationship("Detection", back_populates="mission", cascade="all, delete-orphan")
    geospatial_records = relationship(
        "GeospatialRecord", back_populates="mission", cascade="all, delete-orphan"
    )
    damage_assessments = relationship(
        "DamageAssessment", back_populates="mission", cascade="all, delete-orphan"
    )
    risk_assessments = relationship(
        "RiskAssessment", back_populates="mission", cascade="all, delete-orphan"
    )
    deployments = relationship(
        "ResourceDeployment", back_populates="mission", cascade="all, delete-orphan"
    )
    agent_executions = relationship(
        "AgentExecution", back_populates="mission", cascade="all, delete-orphan"
    )
    reports = relationship("Report", back_populates="mission", cascade="all, delete-orphan")


class UploadedFile(Base):
    __tablename__ = "uploaded_files"

    id = Column(Integer, primary_key=True, index=True)
    mission_id = Column(Integer, ForeignKey("missions.id", ondelete="CASCADE"), nullable=False, index=True)
    file_role = Column(String(40), nullable=False, index=True)
    original_filename = Column(String(255), nullable=False)
    stored_filename = Column(String(255), unique=True, nullable=False)
    media_type = Column(String(20), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    file_path = Column(String(500), nullable=False)
    annotated_path = Column(String(500), nullable=True)
    gps_lat = Column(Float, nullable=True)
    gps_lon = Column(Float, nullable=True)
    gps_alt = Column(Float, nullable=True)
    exif_json = Column(JSON, default=dict, nullable=False)
    camera_params_json = Column(JSON, default=dict, nullable=False)
    processed = Column(Boolean, default=False, nullable=False)
    frame_count = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    mission = relationship("Mission", back_populates="files")
    detections = relationship("Detection", back_populates="file", cascade="all, delete-orphan")


class Detection(Base):
    __tablename__ = "detections"

    id = Column(Integer, primary_key=True, index=True)
    mission_id = Column(Integer, ForeignKey("missions.id", ondelete="CASCADE"), nullable=False, index=True)
    file_id = Column(Integer, ForeignKey("uploaded_files.id", ondelete="CASCADE"), nullable=False, index=True)
    class_name = Column(String(64), nullable=False, index=True)
    confidence = Column(Float, nullable=False)
    bbox_x1 = Column(Float, nullable=False)
    bbox_y1 = Column(Float, nullable=False)
    bbox_x2 = Column(Float, nullable=False)
    bbox_y2 = Column(Float, nullable=False)
    frame_index = Column(Integer, default=0, nullable=False)
    model_name = Column(String(64), default="yolov8n.pt", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    mission = relationship("Mission", back_populates="detections")
    file = relationship("UploadedFile", back_populates="detections")

    __table_args__ = (Index("ix_detections_mission_class", "mission_id", "class_name"),)


class GeospatialRecord(Base):
    __tablename__ = "geospatial_records"

    id = Column(Integer, primary_key=True, index=True)
    mission_id = Column(Integer, ForeignKey("missions.id", ondelete="CASCADE"), nullable=False, index=True)
    detection_id = Column(Integer, ForeignKey("detections.id", ondelete="SET NULL"), nullable=True)
    file_id = Column(Integer, ForeignKey("uploaded_files.id", ondelete="SET NULL"), nullable=True)
    record_type = Column(String(40), nullable=False)
    object_class = Column(String(64), nullable=False, index=True)
    confidence = Column(Float, nullable=True)
    pixel_x = Column(Float, nullable=True)
    pixel_y = Column(Float, nullable=True)
    estimated_lat = Column(Float, nullable=True)
    estimated_lon = Column(Float, nullable=True)
    georef_status = Column(String(32), nullable=False, index=True)
    uncertainty_meters = Column(Float, nullable=True)
    method = Column(String(100), nullable=False)
    is_simulated = Column(Boolean, default=False, nullable=False)
    metadata_json = Column(JSON, default=dict, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    mission = relationship("Mission", back_populates="geospatial_records")


class DamageAssessment(Base):
    __tablename__ = "damage_assessments"

    id = Column(Integer, primary_key=True, index=True)
    mission_id = Column(Integer, ForeignKey("missions.id", ondelete="CASCADE"), nullable=False, index=True)
    before_file_id = Column(Integer, ForeignKey("uploaded_files.id", ondelete="CASCADE"), nullable=False)
    after_file_id = Column(Integer, ForeignKey("uploaded_files.id", ondelete="CASCADE"), nullable=False)
    alignment_method = Column(String(80), nullable=False)
    alignment_score = Column(Float, default=0.0, nullable=False)
    change_percentage = Column(Float, nullable=False)
    ssim_score = Column(Float, nullable=False)
    concern_level = Column(String(40), nullable=False, index=True)
    affected_regions_json = Column(JSON, default=list, nullable=False)
    evidence_json = Column(JSON, default=list, nullable=False)
    diff_image_path = Column(String(500), nullable=True)
    overlay_image_path = Column(String(500), nullable=True)
    methodology_note = Column(Text, nullable=False)
    disclaimer = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    mission = relationship("Mission", back_populates="damage_assessments")


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"

    id = Column(Integer, primary_key=True, index=True)
    mission_id = Column(Integer, ForeignKey("missions.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_name = Column(String(120), nullable=False)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    risk_score = Column(Float, nullable=False)
    risk_level = Column(String(24), nullable=False, index=True)
    detected_people = Column(Integer, default=0, nullable=False)
    damaged_buildings_input = Column(Integer, default=0, nullable=False)
    flood_extent_pct = Column(Float, default=0.0, nullable=False)
    road_accessibility_score = Column(Float, default=1.0, nullable=False)
    nearest_hospital_km = Column(Float, default=2.0, nullable=False)
    nearest_shelter_km = Column(Float, default=1.5, nullable=False)
    factors_json = Column(JSON, default=list, nullable=False)
    evidence_json = Column(JSON, default=list, nullable=False)
    recommended_response = Column(Text, nullable=False)
    disclaimer = Column(Text, nullable=False)
    is_simulated = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    mission = relationship("Mission", back_populates="risk_assessments")


class RescueResource(Base):
    __tablename__ = "rescue_resources"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(160), nullable=False)
    category = Column(String(64), nullable=False, index=True)
    total_quantity = Column(Integer, nullable=False)
    available_quantity = Column(Integer, nullable=False)
    station_name = Column(String(160), nullable=False)
    station_lat = Column(Float, nullable=True)
    station_lon = Column(Float, nullable=True)
    is_demo = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class ResourceDeployment(Base):
    __tablename__ = "resource_deployments"

    id = Column(Integer, primary_key=True, index=True)
    mission_id = Column(Integer, ForeignKey("missions.id", ondelete="CASCADE"), nullable=False, index=True)
    risk_assessment_id = Column(Integer, ForeignKey("risk_assessments.id", ondelete="SET NULL"), nullable=True)
    zone_name = Column(String(120), nullable=False)
    resource_id = Column(Integer, ForeignKey("rescue_resources.id", ondelete="CASCADE"), nullable=False, index=True)
    resource_name = Column(String(160), nullable=False)
    resource_category = Column(String(64), nullable=False)
    quantity_recommended = Column(Integer, nullable=False)
    status = Column(String(32), default="pending_approval", nullable=False, index=True)
    rationale = Column(Text, nullable=False)
    approved_by = Column(String(120), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    mission = relationship("Mission", back_populates="deployments")


class AgentExecution(Base):
    __tablename__ = "agent_executions"

    id = Column(Integer, primary_key=True, index=True)
    mission_id = Column(Integer, ForeignKey("missions.id", ondelete="CASCADE"), nullable=False, index=True)
    run_id = Column(String(48), nullable=False, index=True)
    agent_name = Column(String(64), nullable=False, index=True)
    stage_order = Column(Integer, nullable=False)
    status = Column(String(24), nullable=False, index=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    duration_ms = Column(Integer, nullable=True)
    input_summary_json = Column(JSON, default=dict, nullable=False)
    output_summary_json = Column(JSON, default=dict, nullable=False)
    findings_json = Column(JSON, default=list, nullable=False)
    evidence_json = Column(JSON, default=list, nullable=False)
    errors_json = Column(JSON, default=list, nullable=False)
    recommendations_json = Column(JSON, default=list, nullable=False)
    logs_json = Column(JSON, default=list, nullable=False)

    mission = relationship("Mission", back_populates="agent_executions")


class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    mission_id = Column(Integer, ForeignKey("missions.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(220), nullable=False)
    summary = Column(Text, nullable=False)
    pdf_path = Column(String(500), nullable=True)
    json_path = Column(String(500), nullable=True)
    csv_path = Column(String(500), nullable=True)
    geojson_path = Column(String(500), nullable=True)
    limitations_json = Column(JSON, default=list, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    mission = relationship("Mission", back_populates="reports")
