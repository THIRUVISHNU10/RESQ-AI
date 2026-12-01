import React, { useEffect, useMemo, useState } from 'react';
import { Compass, Download, MapPin, Target } from 'lucide-react';
import {
  DisclaimerBanner,
  PageHeader,
  Panel,
  StatusPill,
} from '../components/TacticalUI';
import { useMissionStore } from '../hooks/useMissionStore';
import { DisasterMap } from '../maps/DisasterMap';
import { api, resolveMediaUrl } from '../services/api';
import type {
  GeoAccuracyEvaluation,
  GeospatialRecord,
  MapMarkerFeature,
  RouteSegment,
} from '../types';

export function GeoIntelligenceMapPage() {
  const { activeMission } = useMissionStore();
  const [markers, setMarkers] = useState<MapMarkerFeature[]>([]);
  const [roadSegments, setRoadSegments] = useState<RouteSegment[]>([]);
  const [records, setRecords] = useState<GeospatialRecord[]>([]);
  const [classFilter, setClassFilter] = useState<string>('all');
  const [riskFilter, setRiskFilter] = useState<string>('all');

  const [droneLat, setDroneLat] = useState('13.0418');
  const [droneLon, setDroneLon] = useState('80.2341');
  const [droneAlt, setDroneAlt] = useState('120');
  const [heading, setHeading] = useState('45');
  const [pitch, setPitch] = useState('-60');
  const [roll, setRoll] = useState('0');
  const [focalLength, setFocalLength] = useState('24');
  const [sensorWidth, setSensorWidth] = useState('36');

  const [accuracyEval, setAccuracyEval] = useState<GeoAccuracyEvaluation | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  const loadGeo = async (missionId: number) => {
    const [layerData, recData] = await Promise.all([
      api.getMissionMapLayers(missionId),
      api.getMissionGeoRecords(missionId),
    ]);
    setMarkers(layerData.markers);
    setRoadSegments(layerData.road_segments);
    setRecords(recData);
    if (layerData.mission.latitude && layerData.mission.longitude) {
      setDroneLat(String(layerData.mission.latitude));
      setDroneLon(String(layerData.mission.longitude));
    }
  };

  useEffect(() => {
    if (activeMission) void loadGeo(activeMission.id);
  }, [activeMission?.id]);

  const filteredMarkers = useMemo(() => {
    return markers.filter((m) => {
      if (classFilter !== 'all' && m.category !== classFilter) return false;
      if (riskFilter !== 'all' && m.risk_level && m.risk_level !== riskFilter) return false;
      if (riskFilter !== 'all' && !m.risk_level) return false;
      return true;
    });
  }, [markers, classFilter, riskFilter]);

  const handleProject = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeMission) return;
    setBusy(true);
    setMsg(null);
    try {
      const res = await api.georeferenceMission(activeMission.id, {
        drone_lat: Number(droneLat),
        drone_lon: Number(droneLon),
        drone_alt: Number(droneAlt),
        heading: Number(heading),
        pitch: Number(pitch),
        roll: Number(roll),
        focal_length_mm: Number(focalLength),
        sensor_width_mm: Number(sensorWidth),
      });
      await loadGeo(activeMission.id);
      setMsg(
        `Projected detections: ${res.georeferenced_count} georeferenced, ${res.approximate_count} approximate, ${res.unreferenced_count} unreferenced.`
      );
    } finally {
      setBusy(false);
    }
  };

  const handleRunAccuracyBench = async () => {
    setBusy(true);
    try {
      const res = await api.evaluateGeoAccuracy({
        drone_lat: 13.0418,
        drone_lon: 80.2341,
        drone_alt: 100,
        heading: 0,
        pitch: -90,
        roll: 0,
        focal_length_mm: 24,
        sensor_width_mm: 36,
        image_width: 1280,
        image_height: 720,
        samples: [
          {
            id: 'GCP-1',
            label: 'Center Nadir Point',
            pixel_x: 640,
            pixel_y: 360,
            ground_truth_lat: 13.0418,
            ground_truth_lon: 80.2341,
          },
          {
            id: 'GCP-2',
            label: 'North-East Offset (+45 m, +28 m)',
            pixel_x: 1024,
            pixel_y: 120,
            ground_truth_lat: 13.04205,
            ground_truth_lon: 80.23451,
          },
          {
            id: 'GCP-3',
            label: 'South-West Offset (-35 m, -22 m)',
            pixel_x: 340,
            pixel_y: 550,
            ground_truth_lat: 13.0416,
            ground_truth_lon: 80.23378,
          },
        ],
      });
      setAccuracyEval(res);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Geo-Intelligence Map & Camera Georeferencing"
        description="Pinhole camera ray-ground intersection, EXIF extraction, accuracy benchmarking, and GeoJSON/CSV exports."
        actions={
          activeMission && (
            <div className="flex gap-2">
              <a
                href={resolveMediaUrl(`/api/geospatial/missions/${activeMission.id}/export/geojson`)}
                download
                className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-500/40 bg-cyan-500/15 px-3 py-2 font-mono text-xs text-cyan-100 hover:bg-cyan-500/25"
              >
                <Download className="h-3.5 w-3.5" aria-hidden="true" /> GeoJSON
              </a>
              <a
                href={resolveMediaUrl(`/api/geospatial/missions/${activeMission.id}/export/csv`)}
                download
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-navy-900 px-3 py-2 font-mono text-xs text-slate-100 hover:border-cyan-400/50"
              >
                <Download className="h-3.5 w-3.5" aria-hidden="true" /> CSV
              </a>
            </div>
          )
        }
      />

      <DisclaimerBanner
        tone="info"
        title="Geospatial Transparency"
        text="Basemaps use OpenStreetMap and static Esri World Imagery tiles (not live satellite feeds). Detections lacking valid GPS/altitude/camera parameters remain marked unreferenced or approximate with positional uncertainty."
      />

      {msg && <DisclaimerBanner tone="info" title="Georeferencing" text={msg} />}

      <Panel
        title="Interactive Situational Map"
        subtitle="Filter markers by category or risk tier"
        rightSlot={
          <div className="flex flex-wrap gap-2 text-xs">
            <label htmlFor="geo-layer-filter" className="sr-only">
              Filter map layers
            </label>
            <select
              id="geo-layer-filter"
              value={classFilter}
              onChange={(e) => setClassFilter(e.target.value)}
              className="rounded border border-slate-700 bg-navy-900 px-2.5 py-1 text-slate-100"
            >
              <option value="all">All Layers</option>
              <option value="person">People</option>
              <option value="vehicle">Vehicles</option>
              <option value="building">Valid Buildings</option>
              <option value="high_risk">High-Risk Zones</option>
              <option value="hospital">Hospitals</option>
              <option value="shelter">Emergency Shelters</option>
              <option value="rescue_station">Rescue Stations</option>
            </select>
            <label htmlFor="geo-risk-filter" className="sr-only">
              Filter by risk level
            </label>
            <select
              id="geo-risk-filter"
              value={riskFilter}
              onChange={(e) => setRiskFilter(e.target.value)}
              className="rounded border border-slate-700 bg-navy-900 px-2.5 py-1 text-slate-100"
            >
              <option value="all">All Risk Levels</option>
              <option value="CRITICAL">CRITICAL</option>
              <option value="HIGH">HIGH</option>
              <option value="MODERATE">MODERATE</option>
              <option value="LOW">LOW</option>
            </select>
          </div>
        }
      >
        <DisasterMap
          center={
            activeMission?.latitude && activeMission?.longitude
              ? [activeMission.latitude, activeMission.longitude]
              : [13.0418, 80.2341]
          }
          zoom={12}
          heightClass="h-[460px]"
          markers={filteredMarkers}
          roadSegments={roadSegments}
        />
      </Panel>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Panel
          title="Camera Ray-Ground Projection"
          subtitle="Convert detection pixels to WGS84 coordinates using camera calibration"
          rightSlot={<Compass className="h-4 w-4 text-cyan-400" aria-hidden="true" />}
        >
          <form onSubmit={handleProject} className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
            <div>
              <label htmlFor="cam-drone-lat" className="mb-1 block text-slate-300">
                Drone Lat
              </label>
              <input
                id="cam-drone-lat"
                type="number"
                step="any"
                value={droneLat}
                onChange={(e) => setDroneLat(e.target.value)}
                className="w-full rounded border border-slate-700 bg-navy-900 px-2.5 py-1.5 font-mono text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="cam-drone-lon" className="mb-1 block text-slate-300">
                Drone Lon
              </label>
              <input
                id="cam-drone-lon"
                type="number"
                step="any"
                value={droneLon}
                onChange={(e) => setDroneLon(e.target.value)}
                className="w-full rounded border border-slate-700 bg-navy-900 px-2.5 py-1.5 font-mono text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="cam-drone-alt" className="mb-1 block text-slate-300">
                Altitude (m)
              </label>
              <input
                id="cam-drone-alt"
                type="number"
                step="any"
                value={droneAlt}
                onChange={(e) => setDroneAlt(e.target.value)}
                className="w-full rounded border border-slate-700 bg-navy-900 px-2.5 py-1.5 font-mono text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="cam-heading" className="mb-1 block text-slate-300">
                Heading (°)
              </label>
              <input
                id="cam-heading"
                type="number"
                step="any"
                value={heading}
                onChange={(e) => setHeading(e.target.value)}
                className="w-full rounded border border-slate-700 bg-navy-900 px-2.5 py-1.5 font-mono text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="cam-pitch" className="mb-1 block text-slate-300">
                Pitch (°)
              </label>
              <input
                id="cam-pitch"
                type="number"
                step="any"
                value={pitch}
                onChange={(e) => setPitch(e.target.value)}
                className="w-full rounded border border-slate-700 bg-navy-900 px-2.5 py-1.5 font-mono text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="cam-roll" className="mb-1 block text-slate-300">
                Roll (°)
              </label>
              <input
                id="cam-roll"
                type="number"
                step="any"
                value={roll}
                onChange={(e) => setRoll(e.target.value)}
                className="w-full rounded border border-slate-700 bg-navy-900 px-2.5 py-1.5 font-mono text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="cam-focal" className="mb-1 block text-slate-300">
                Focal (mm)
              </label>
              <input
                id="cam-focal"
                type="number"
                step="any"
                value={focalLength}
                onChange={(e) => setFocalLength(e.target.value)}
                className="w-full rounded border border-slate-700 bg-navy-900 px-2.5 py-1.5 font-mono text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="cam-sensor-w" className="mb-1 block text-slate-300">
                Sensor W (mm)
              </label>
              <input
                id="cam-sensor-w"
                type="number"
                step="any"
                value={sensorWidth}
                onChange={(e) => setSensorWidth(e.target.value)}
                className="w-full rounded border border-slate-700 bg-navy-900 px-2.5 py-1.5 font-mono text-slate-100"
              />
            </div>
            <div className="col-span-2 sm:col-span-4">
              <button
                type="submit"
                disabled={busy || !activeMission}
                aria-busy={busy}
                className="w-full rounded-lg bg-cyan-500 px-4 py-2 font-mono text-xs font-bold uppercase text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
              >
                COMPUTE GEOREFERENCED DETECTION COORDINATES
              </button>
            </div>
          </form>
        </Panel>

        <Panel
          title="Georeferencing Accuracy Evaluator"
          subtitle="Benchmark estimated ground coordinates vs ground-truth control points (<= 10 m target)"
          rightSlot={<Target className="h-4 w-4 text-emerald-400" aria-hidden="true" />}
        >
          <div className="space-y-3">
            <button
              type="button"
              onClick={() => void handleRunAccuracyBench()}
              disabled={busy}
              aria-busy={busy}
              className="rounded-lg border border-emerald-500/40 bg-emerald-500/15 px-4 py-2 font-mono text-xs font-semibold text-emerald-200 hover:bg-emerald-500/25"
            >
              RUN GROUND-TRUTH VALIDATION BENCHMARK
            </button>

            {accuracyEval && (
              <div className="space-y-2 text-xs">
                <div className="grid grid-cols-3 gap-2 font-mono">
                  <div className="rounded border border-slate-800 bg-navy-900 p-2">
                    <div className="text-[10px] text-slate-300">MEAN ERROR</div>
                    <div className="text-sm font-bold text-cyan-300">
                      {accuracyEval.mean_error_meters.toFixed(2)} m
                    </div>
                  </div>
                  <div className="rounded border border-slate-800 bg-navy-900 p-2">
                    <div className="text-[10px] text-slate-300">MAX ERROR</div>
                    <div className="text-sm font-bold text-orange-300">
                      {accuracyEval.max_error_meters.toFixed(2)} m
                    </div>
                  </div>
                  <div className="rounded border border-slate-800 bg-navy-900 p-2">
                    <div className="text-[10px] text-slate-300">TARGET (&le; 10m)</div>
                    <div
                      className={`text-sm font-bold ${
                        accuracyEval.target_met ? 'text-emerald-300' : 'text-red-300'
                      }`}
                    >
                      {accuracyEval.target_met ? 'PASS' : 'EXCEEDS'}
                    </div>
                  </div>
                </div>
                <p className="text-slate-300">{accuracyEval.summary}</p>
              </div>
            )}
          </div>
        </Panel>
      </div>

      <Panel
        title="Geospatial Records Registry"
        subtitle={`${records.length} stored geographical records`}
        rightSlot={<MapPin className="h-4 w-4 text-cyan-400" aria-hidden="true" />}
      >
        <div className="max-h-60 overflow-auto rounded-lg border border-slate-800">
          <table aria-label="Geospatial detection records" className="w-full text-left text-xs">
            <thead className="bg-navy-900 font-mono text-[11px] uppercase text-slate-300">
              <tr>
                <th scope="col" className="px-3 py-2">Class / Type</th>
                <th scope="col" className="px-3 py-2">Estimated Coordinates</th>
                <th scope="col" className="px-3 py-2">Status</th>
                <th scope="col" className="px-3 py-2">Uncertainty</th>
                <th scope="col" className="px-3 py-2">Method</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/80">
              {records.map((r) => (
                <tr key={r.id}>
                  <td className="px-3 py-2 font-semibold capitalize text-slate-100">
                    {r.object_class} {r.is_simulated ? '(SIM)' : ''}
                  </td>
                  <td className="px-3 py-2 font-mono text-cyan-300">
                    {r.estimated_lat !== null && r.estimated_lon !== null
                      ? `${r.estimated_lat.toFixed(5)}, ${r.estimated_lon.toFixed(5)}`
                      : 'Unreferenced (missing telemetry)'}
                  </td>
                  <td className="px-3 py-2">
                    <StatusPill status={r.georef_status} />
                  </td>
                  <td className="px-3 py-2 font-mono text-slate-300">
                    {r.uncertainty_meters !== null ? `±${r.uncertainty_meters.toFixed(1)} m` : '—'}
                  </td>
                  <td className="px-3 py-2 text-slate-300">{r.method}</td>
                </tr>
              ))}
              {records.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-3 py-6 text-center text-slate-300">
                    No geospatial records generated yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
}
