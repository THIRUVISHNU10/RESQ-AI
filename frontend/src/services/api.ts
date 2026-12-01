const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') ||
  '';

export function resolveMediaUrl(path?: string | null): string {
  if (!path) return '';
  if (path.startsWith('http://') || path.startsWith('https://')) return path;
  return `${API_BASE}${path.startsWith('/') ? '' : '/'}${path}`;
}

export function getWebSocketUrl(missionId: number): string {
  const configured = (import.meta.env.VITE_WS_BASE_URL as string | undefined)?.replace(
    /\/$/,
    ''
  );
  if (configured) {
    return `${configured}/ws/missions/${missionId}`;
  }
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${proto}//${window.location.host}/ws/missions/${missionId}`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${API_BASE}${path}`;
  const isFormData = init?.body instanceof FormData;
  const headers: HeadersInit = isFormData
    ? { ...(init?.headers || {}) }
    : { 'Content-Type': 'application/json', ...(init?.headers || {}) };

  const res = await fetch(url, { ...init, headers });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      detail = err.detail || err.message || detail;
    } catch {
      const txt = await res.text();
      if (txt) detail = txt;
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () =>
    request<{
      status: string;
      service: string;
      cpu_only: boolean;
      yolo_available: boolean;
      version: string;
    }>('/api/health'),

  getDashboard: (missionId?: number) =>
    request<import('../types').DashboardSummary>(
      missionId ? `/api/dashboard?mission_id=${missionId}` : '/api/dashboard'
    ),

  listMissions: () => request<import('../types').Mission[]>('/api/missions'),

  createMission: (payload: {
    name: string;
    disaster_type: string;
    location_name: string;
    latitude?: number | null;
    longitude?: number | null;
    description: string;
    valid_building_count?: number;
    incident_datetime?: string;
  }) =>
    request<import('../types').Mission>('/api/missions', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateMission: (id: number, payload: Record<string, unknown>) =>
    request<import('../types').Mission>(`/api/missions/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  deleteMission: (id: number) =>
    request<{ deleted: boolean; mission_id: number }>(`/api/missions/${id}`, {
      method: 'DELETE',
    }),

  loadDemoMission: () =>
    request<{
      mission: import('../types').Mission;
      message: string;
      is_demo: boolean;
    }>('/api/demo/load', { method: 'POST' }),

  listMissionFiles: (missionId: number) =>
    request<import('../types').UploadedFile[]>(`/api/missions/${missionId}/files`),

  uploadMissionFiles: (
    missionId: number,
    fileRole: string,
    files: File[],
    gpsOverride?: {
      gps_lat?: number;
      gps_lon?: number;
      gps_alt?: number;
      heading?: number;
      pitch?: number;
      roll?: number;
      focal_length_mm?: number;
      sensor_width_mm?: number;
    }
  ) => {
    const fd = new FormData();
    fd.append('file_role', fileRole);
    if (gpsOverride?.gps_lat !== undefined) fd.append('gps_lat', String(gpsOverride.gps_lat));
    if (gpsOverride?.gps_lon !== undefined) fd.append('gps_lon', String(gpsOverride.gps_lon));
    if (gpsOverride?.gps_alt !== undefined) fd.append('gps_alt', String(gpsOverride.gps_alt));
    if (gpsOverride?.heading !== undefined) fd.append('heading', String(gpsOverride.heading));
    if (gpsOverride?.pitch !== undefined) fd.append('pitch', String(gpsOverride.pitch));
    if (gpsOverride?.roll !== undefined) fd.append('roll', String(gpsOverride.roll));
    if (gpsOverride?.focal_length_mm !== undefined)
      fd.append('focal_length_mm', String(gpsOverride.focal_length_mm));
    if (gpsOverride?.sensor_width_mm !== undefined)
      fd.append('sensor_width_mm', String(gpsOverride.sensor_width_mm));
    files.forEach((f) => fd.append('files', f));
    return request<import('../types').UploadedFile[]>(`/api/missions/${missionId}/upload`, {
      method: 'POST',
      body: fd,
    });
  },

  runVisionDetection: (fileId: number, confThreshold = 0.25, frameStride = 5) =>
    request<import('../types').VisionProcessResult>(`/api/vision/detect/${fileId}`, {
      method: 'POST',
      body: JSON.stringify({ conf_threshold: confThreshold, frame_stride: frameStride }),
    }),

  listMissionDetections: (missionId: number) =>
    request<import('../types').Detection[]>(`/api/vision/missions/${missionId}/detections`),

  compareBeforeAfter: (payload: {
    mission_id: number;
    before_file_id: number;
    after_file_id: number;
  }) =>
    request<import('../types').DamageAssessment>('/api/damage/compare', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listDamageAssessments: (missionId: number) =>
    request<import('../types').DamageAssessment[]>(`/api/damage/missions/${missionId}`),

  georeferenceMission: (
    missionId: number,
    cameraParams?: {
      drone_lat?: number;
      drone_lon?: number;
      drone_alt?: number;
      heading?: number;
      pitch?: number;
      roll?: number;
      focal_length_mm?: number;
      sensor_width_mm?: number;
      file_id?: number;
    }
  ) =>
    request<{
      mission_id: number;
      records: import('../types').GeospatialRecord[];
      georeferenced_count: number;
      approximate_count: number;
      unreferenced_count: number;
    }>(`/api/geospatial/missions/${missionId}/project`, {
      method: 'POST',
      body: JSON.stringify(cameraParams || {}),
    }),

  getMissionGeoRecords: (missionId: number) =>
    request<import('../types').GeospatialRecord[]>(
      `/api/geospatial/missions/${missionId}/records`
    ),

  getMissionMapLayers: (missionId: number) =>
    request<{
      mission: import('../types').Mission;
      markers: import('../types').MapMarkerFeature[];
      road_segments: import('../types').RouteSegment[];
    }>(`/api/geospatial/missions/${missionId}/map`),

  evaluateGeoAccuracy: (payload: {
    drone_lat: number;
    drone_lon: number;
    drone_alt: number;
    heading: number;
    pitch: number;
    roll: number;
    focal_length_mm: number;
    sensor_width_mm: number;
    image_width: number;
    image_height: number;
    samples: Array<{
      id: string;
      label: string;
      pixel_x: number;
      pixel_y: number;
      ground_truth_lat: number;
      ground_truth_lon: number;
    }>;
  }) =>
    request<import('../types').GeoAccuracyEvaluation>('/api/geospatial/evaluate-accuracy', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  runOrchestration: (missionId: number, confThreshold = 0.25, frameStride = 5) =>
    request<{
      run_id: string;
      mission_id: number;
      status: string;
      agent_executions: import('../types').AgentExecution[];
      response_plan: Record<string, unknown>;
    }>(`/api/agents/missions/${missionId}/run`, {
      method: 'POST',
      body: JSON.stringify({ conf_threshold: confThreshold, frame_stride: frameStride }),
    }),

  getMissionAgentExecutions: (missionId: number) =>
    request<import('../types').AgentExecution[]>(`/api/agents/missions/${missionId}`),

  getMissionRisks: (missionId: number) =>
    request<import('../types').RiskAssessment[]>(`/api/risk/missions/${missionId}`),

  recalculateMissionRisk: (missionId: number) =>
    request<import('../types').RiskAssessment[]>(`/api/risk/missions/${missionId}/score`, {
      method: 'POST',
    }),

  getRouteOptions: (missionId: number) =>
    request<{
      stations: Array<{ id: string; name: string; lat: number; lon: number }>;
      destinations: Array<{ id: string; name: string; lat: number; lon: number }>;
      road_network: import('../types').RouteSegment[];
    }>(`/api/routes/missions/${missionId}/network`),

  planRoute: (payload: {
    mission_id: number;
    station_id: string;
    destination_id: string;
    algorithm?: 'dijkstra' | 'astar';
    blocked_segment_ids?: string[];
    flooded_segment_ids?: string[];
  }) =>
    request<import('../types').RoutePlanResponse>('/api/routes/plan', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listResources: () => request<import('../types').RescueResource[]>('/api/resources'),

  createResource: (payload: {
    name: string;
    category: string;
    total_quantity: number;
    available_quantity: number;
    station_name: string;
    station_lat?: number;
    station_lon?: number;
  }) =>
    request<import('../types').RescueResource>('/api/resources', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateResource: (id: number, payload: { total_quantity?: number; available_quantity?: number }) =>
    request<import('../types').RescueResource>(`/api/resources/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  listDeployments: (missionId?: number) =>
    request<import('../types').ResourceDeployment[]>(
      missionId ? `/api/resources/deployments?mission_id=${missionId}` : '/api/resources/deployments'
    ),

  recommendDeployments: (missionId: number) =>
    request<import('../types').ResourceDeployment[]>(
      `/api/resources/missions/${missionId}/recommend`,
      { method: 'POST' }
    ),

  approveDeployment: (deploymentId: number, decision: 'approved' | 'rejected', approvedBy: string) =>
    request<import('../types').ResourceDeployment>(
      `/api/resources/deployments/${deploymentId}/decision`,
      {
        method: 'POST',
        body: JSON.stringify({ decision, approved_by: approvedBy }),
      }
    ),

  generateReport: (missionId: number) =>
    request<import('../types').ReportRecord>(`/api/reports/missions/${missionId}/generate`, {
      method: 'POST',
    }),

  listReports: (missionId?: number) =>
    request<import('../types').ReportRecord[]>(
      missionId ? `/api/reports?mission_id=${missionId}` : '/api/reports'
    ),

  getSettings: () =>
    request<Record<string, unknown>>('/api/settings'),

  updateSettings: (payload: Record<string, unknown>) =>
    request<Record<string, unknown>>('/api/settings', {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
};
