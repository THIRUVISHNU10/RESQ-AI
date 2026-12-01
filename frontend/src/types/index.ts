export type DisasterType = 'flood' | 'earthquake' | 'cyclone' | 'landslide' | 'other';
export type RiskLevel = 'LOW' | 'MODERATE' | 'HIGH' | 'CRITICAL';
export type ConcernLevel =
  | 'Low concern'
  | 'Moderate concern'
  | 'High concern'
  | 'Critical concern';

export interface Mission {
  id: number;
  mission_code: string;
  name: string;
  disaster_type: DisasterType;
  location_name: string;
  latitude: number | null;
  longitude: number | null;
  description: string;
  status: string;
  is_demo: boolean;
  valid_building_count: number;
  incident_datetime: string;
  created_at: string;
  updated_at: string;
  files_count?: number;
  detections_count?: number;
  high_risk_count?: number;
}

export interface UploadedFile {
  id: number;
  mission_id: number;
  file_role:
    | 'before'
    | 'after'
    | 'drone_image'
    | 'drone_video'
    | 'building_data'
    | 'road_network';
  original_filename: string;
  stored_filename: string;
  media_type: 'image' | 'video' | 'data';
  file_size_bytes: number;
  media_url: string;
  annotated_url: string | null;
  gps_lat: number | null;
  gps_lon: number | null;
  gps_alt: number | null;
  exif_json: Record<string, unknown>;
  camera_params_json: Record<string, unknown>;
  processed: boolean;
  frame_count: number | null;
  created_at: string;
}

export interface Detection {
  id: number;
  mission_id: number;
  file_id: number;
  class_name: string;
  confidence: number;
  bbox: [number, number, number, number];
  frame_index: number;
  model_name: string;
  created_at: string;
}

export interface VisionProcessResult {
  file_id: number;
  mission_id: number;
  media_type: 'image' | 'video';
  model_name: string;
  supported_classes: string[];
  total_detections: number;
  class_counts: Record<string, number>;
  average_confidence: number;
  frames_processed: number;
  total_frames: number;
  annotated_url: string | null;
  detections: Detection[];
  limitation_note: string;
}

export interface DamageRegion {
  id: number;
  bbox: [number, number, number, number];
  area_px: number;
  area_pct: number;
  mean_intensity_delta: number;
}

export interface DamageAssessment {
  id: number;
  mission_id: number;
  before_file_id: number;
  after_file_id: number;
  alignment_method: string;
  alignment_score: number;
  change_percentage: number;
  ssim_score: number;
  concern_level: ConcernLevel;
  affected_regions: DamageRegion[];
  evidence: string[];
  diff_image_url: string | null;
  overlay_image_url: string | null;
  before_image_url?: string | null;
  after_image_url?: string | null;
  methodology_note: string;
  disclaimer: string;
  created_at: string;
}

export interface GeospatialRecord {
  id: number;
  mission_id: number;
  detection_id: number | null;
  file_id: number | null;
  record_type: string;
  object_class: string;
  confidence: number | null;
  pixel_x: number | null;
  pixel_y: number | null;
  estimated_lat: number | null;
  estimated_lon: number | null;
  georef_status: 'georeferenced' | 'approximate' | 'unreferenced';
  uncertainty_meters: number | null;
  method: string;
  is_simulated: boolean;
  metadata_json: Record<string, unknown>;
  created_at: string;
}

export interface GeoAccuracyPoint {
  id: string;
  label: string;
  pixel_x: number;
  pixel_y: number;
  estimated_lat: number;
  estimated_lon: number;
  ground_truth_lat: number;
  ground_truth_lon: number;
  error_meters: number;
}

export interface GeoAccuracyEvaluation {
  sample_count: number;
  mean_error_meters: number;
  max_error_meters: number;
  min_error_meters: number;
  target_meters: number;
  target_met: boolean;
  summary: string;
  results: GeoAccuracyPoint[];
}

export interface RiskAssessment {
  id: number;
  mission_id: number;
  zone_name: string;
  latitude: number | null;
  longitude: number | null;
  risk_score: number;
  risk_level: RiskLevel;
  detected_people: number;
  damaged_buildings_input: number;
  flood_extent_pct: number;
  road_accessibility_score: number;
  nearest_hospital_km: number;
  nearest_shelter_km: number;
  factors: Array<{ factor: string; contribution: number; detail: string }>;
  evidence: string[];
  recommended_response: string;
  disclaimer: string;
  is_simulated: boolean;
  created_at: string;
}

export interface RouteSegment {
  id: string;
  name: string;
  from_node: string;
  to_node: string;
  distance_km: number;
  status: 'open' | 'blocked' | 'flooded' | 'restricted';
  verified: boolean;
  coordinates: [number, number][];
}

export interface ComputedRoute {
  found: boolean;
  algorithm: string;
  station_name: string;
  destination_name: string;
  total_distance_km: number;
  estimated_time_min: number;
  is_provisional: boolean;
  condition_status: string;
  node_path: string[];
  coordinates: [number, number][];
  segments_used: RouteSegment[];
  excluded_segments: RouteSegment[];
  notes: string[];
}

export interface RoutePlanResponse {
  mission_id: number;
  station: { id: string; name: string; lat: number; lon: number };
  destination: { id: string; name: string; lat: number; lon: number };
  primary_route: ComputedRoute;
  alternative_route: ComputedRoute | null;
  road_network: RouteSegment[];
  is_provisional: boolean;
  disclaimer: string;
}

export interface RescueResource {
  id: number;
  name: string;
  category:
    | 'Ambulances'
    | 'Rescue teams'
    | 'Boats'
    | 'Medical kits'
    | 'Food packets'
    | 'Water packets'
    | 'Emergency vehicles';
  total_quantity: number;
  available_quantity: number;
  station_name: string;
  station_lat: number | null;
  station_lon: number | null;
  is_demo: boolean;
  updated_at: string;
}

export interface ResourceDeployment {
  id: number;
  mission_id: number;
  risk_assessment_id: number | null;
  zone_name: string;
  resource_id: number;
  resource_name: string;
  resource_category: string;
  quantity_recommended: number;
  status: 'pending_approval' | 'approved' | 'rejected';
  rationale: string;
  approved_by: string | null;
  created_at: string;
  updated_at: string;
}

export interface AgentExecution {
  id: number;
  mission_id: number;
  run_id: string;
  agent_name: string;
  stage_order: number;
  status: 'pending' | 'running' | 'completed' | 'failed' | 'skipped';
  started_at: string | null;
  completed_at: string | null;
  duration_ms: number | null;
  input_summary: Record<string, unknown>;
  output_summary: Record<string, unknown>;
  findings: string[];
  evidence: string[];
  errors: string[];
  recommendations: string[];
  logs: string[];
}

export interface ReportRecord {
  id: number;
  mission_id: number;
  title: string;
  summary: string;
  pdf_url: string | null;
  json_url: string | null;
  csv_url: string | null;
  geojson_url: string | null;
  limitations: string[];
  created_at: string;
}

export interface MapMarkerFeature {
  id: string;
  category:
    | 'person'
    | 'vehicle'
    | 'building'
    | 'affected_region'
    | 'high_risk'
    | 'hospital'
    | 'shelter'
    | 'rescue_station';
  label: string;
  lat: number;
  lon: number;
  risk_level?: RiskLevel;
  georef_status?: string;
  uncertainty_meters?: number | null;
  is_simulated?: boolean;
  details: Record<string, unknown>;
}

export interface DashboardSummary {
  total_missions: number;
  images_analyzed: number;
  videos_analyzed: number;
  people_detected: number;
  vehicles_detected: number;
  valid_buildings_count: number;
  potentially_damaged_areas: number;
  high_priority_locations: number;
  active_rescue_teams: number;
  available_resources: number;
  demo_missions_count: number;
  severity_overview: Array<{ level: string; count: number }>;
  mission_timeline: Array<{ date: string; missions: number; detections: number }>;
  detection_stats: Array<{ class_name: string; count: number }>;
  risk_distribution: Array<{ level: string; count: number; color: string }>;
  agent_statuses: Array<{
    agent_name: string;
    status: string;
    last_duration_ms: number | null;
    mission_id: number | null;
  }>;
  recent_alerts: Array<{
    id: string;
    mission_id: number;
    mission_name: string;
    severity: RiskLevel;
    message: string;
    timestamp: string;
    is_demo: boolean;
  }>;
  latest_reports: ReportRecord[];
  map_preview_points: MapMarkerFeature[];
}
