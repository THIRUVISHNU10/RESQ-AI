from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class MissionCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    disaster_type: Literal["flood", "earthquake", "cyclone", "landslide", "other"] = "flood"
    location_name: str = Field(..., min_length=2, max_length=200)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    description: str = Field(default="", max_length=2000)
    valid_building_count: int = Field(default=0, ge=0, le=1000000)
    incident_datetime: Optional[datetime] = None


class MissionUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    disaster_type: Optional[Literal["flood", "earthquake", "cyclone", "landslide", "other"]] = None
    location_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    description: Optional[str] = Field(default=None, max_length=2000)
    status: Optional[Literal["created", "processing", "analyzed", "archived"]] = None
    valid_building_count: Optional[int] = Field(default=None, ge=0, le=1000000)


class MissionOut(BaseModel):
    id: int
    mission_code: str
    name: str
    disaster_type: str
    location_name: str
    latitude: Optional[float]
    longitude: Optional[float]
    description: str
    status: str
    is_demo: bool
    valid_building_count: int
    incident_datetime: datetime
    created_at: datetime
    updated_at: datetime
    files_count: int = 0
    detections_count: int = 0
    high_risk_count: int = 0

    model_config = {"from_attributes": True}


class UploadedFileOut(BaseModel):
    id: int
    mission_id: int
    file_role: str
    original_filename: str
    stored_filename: str
    media_type: str
    file_size_bytes: int
    media_url: str
    annotated_url: Optional[str] = None
    gps_lat: Optional[float] = None
    gps_lon: Optional[float] = None
    gps_alt: Optional[float] = None
    exif_json: Dict[str, Any] = Field(default_factory=dict)
    camera_params_json: Dict[str, Any] = Field(default_factory=dict)
    processed: bool
    frame_count: Optional[int] = None
    created_at: datetime


class VisionDetectRequest(BaseModel):
    conf_threshold: float = Field(default=0.25, ge=0.05, le=0.95)
    frame_stride: int = Field(default=5, ge=1, le=30)


class DetectionOut(BaseModel):
    id: int
    mission_id: int
    file_id: int
    class_name: str
    confidence: float
    bbox: List[float]
    frame_index: int
    model_name: str
    created_at: datetime


class DamageCompareRequest(BaseModel):
    mission_id: int
    before_file_id: int
    after_file_id: int


class DamageAssessmentOut(BaseModel):
    id: int
    mission_id: int
    before_file_id: int
    after_file_id: int
    alignment_method: str
    alignment_score: float
    change_percentage: float
    ssim_score: float
    concern_level: str
    affected_regions: List[Dict[str, Any]]
    evidence: List[str]
    diff_image_url: Optional[str] = None
    overlay_image_url: Optional[str] = None
    before_image_url: Optional[str] = None
    after_image_url: Optional[str] = None
    methodology_note: str
    disclaimer: str
    created_at: datetime


class GeoProjectRequest(BaseModel):
    drone_lat: Optional[float] = Field(default=None, ge=-90, le=90)
    drone_lon: Optional[float] = Field(default=None, ge=-180, le=180)
    drone_alt: Optional[float] = Field(default=None, gt=0, le=15000)
    heading: Optional[float] = 0.0
    pitch: Optional[float] = -90.0
    roll: Optional[float] = 0.0
    focal_length_mm: Optional[float] = 24.0
    sensor_width_mm: Optional[float] = 36.0
    file_id: Optional[int] = None


class GeoAccuracySample(BaseModel):
    id: str
    label: str
    pixel_x: float
    pixel_y: float
    ground_truth_lat: float
    ground_truth_lon: float


class GeoAccuracyRequest(BaseModel):
    drone_lat: float = Field(..., ge=-90, le=90)
    drone_lon: float = Field(..., ge=-180, le=180)
    drone_alt: float = Field(..., gt=0, le=15000)
    heading: float = Field(default=0.0, ge=-360, le=360)
    pitch: float = Field(default=-90.0, ge=-90, le=0)
    roll: float = Field(default=0.0, ge=-90, le=90)
    focal_length_mm: float = Field(default=24.0, gt=0, le=500)
    sensor_width_mm: float = Field(default=36.0, gt=0, le=100)
    image_width: int = Field(default=1280, gt=0, le=16000)
    image_height: int = Field(default=720, gt=0, le=16000)
    samples: List[GeoAccuracySample] = Field(..., min_length=1, max_length=200)


class GeospatialRecordOut(BaseModel):
    id: int
    mission_id: int
    detection_id: Optional[int]
    file_id: Optional[int]
    record_type: str
    object_class: str
    confidence: Optional[float]
    pixel_x: Optional[float]
    pixel_y: Optional[float]
    estimated_lat: Optional[float]
    estimated_lon: Optional[float]
    georef_status: str
    uncertainty_meters: Optional[float]
    method: str
    is_simulated: bool
    metadata_json: Dict[str, Any]
    created_at: datetime


class RiskAssessmentOut(BaseModel):
    id: int
    mission_id: int
    zone_name: str
    latitude: Optional[float]
    longitude: Optional[float]
    risk_score: float
    risk_level: str
    detected_people: int
    damaged_buildings_input: int
    flood_extent_pct: float
    road_accessibility_score: float
    nearest_hospital_km: float
    nearest_shelter_km: float
    factors: List[Dict[str, Any]]
    evidence: List[str]
    recommended_response: str
    disclaimer: str
    is_simulated: bool
    created_at: datetime


class RoutePlanRequest(BaseModel):
    mission_id: int = Field(..., ge=1)
    station_id: str = Field(..., min_length=1, max_length=64)
    destination_id: str = Field(..., min_length=1, max_length=64)
    algorithm: Literal["dijkstra", "astar"] = "dijkstra"
    blocked_segment_ids: List[str] = Field(default_factory=list, max_length=100)
    flooded_segment_ids: List[str] = Field(default_factory=list, max_length=100)


class ResourceCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    category: Literal[
        "Ambulances",
        "Rescue teams",
        "Boats",
        "Medical kits",
        "Food packets",
        "Water packets",
        "Emergency vehicles",
    ]
    total_quantity: int = Field(..., ge=1, le=100000)
    available_quantity: int = Field(..., ge=0, le=100000)
    station_name: str = Field(..., min_length=2, max_length=160)
    station_lat: Optional[float] = Field(default=None, ge=-90, le=90)
    station_lon: Optional[float] = Field(default=None, ge=-180, le=180)


class ResourceUpdate(BaseModel):
    total_quantity: Optional[int] = Field(default=None, ge=1, le=100000)
    available_quantity: Optional[int] = Field(default=None, ge=0, le=100000)


class DeploymentDecision(BaseModel):
    decision: Literal["approved", "rejected"]
    approved_by: str = Field(default="Command Officer", min_length=2, max_length=120)


class OrchestrationRunRequest(BaseModel):
    conf_threshold: float = Field(default=0.25, ge=0.05, le=0.95)
    frame_stride: int = Field(default=5, ge=1, le=30)


class RuntimeSettingsUpdate(BaseModel):
    default_conf_threshold: Optional[float] = Field(default=None, ge=0.05, le=0.95)
    default_frame_stride: Optional[int] = Field(default=None, ge=1, le=30)
    max_upload_mb: Optional[int] = Field(default=None, ge=1, le=100)
    geo_target_error_m: Optional[float] = Field(default=None, ge=1.0, le=100.0)
