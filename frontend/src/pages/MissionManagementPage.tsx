import React, { useEffect, useState } from 'react';
import {
  CheckSquare,
  Edit3,
  FolderPlus,
  Play,
  Trash2,
  UploadCloud,
} from 'lucide-react';
import {
  DisclaimerBanner,
  PageHeader,
  Panel,
  StatusPill,
} from '../components/TacticalUI';
import { useMissionStore } from '../hooks/useMissionStore';
import { api } from '../services/api';
import type { DisasterType, Mission, UploadedFile } from '../types';

export function MissionManagementPage() {
  const { missions, activeMission, setActiveMissionId, refreshMissions } =
    useMissionStore();

  const [name, setName] = useState('');
  const [disasterType, setDisasterType] = useState<DisasterType>('flood');
  const [locationName, setLocationName] = useState('');
  const [latitude, setLatitude] = useState('');
  const [longitude, setLongitude] = useState('');
  const [validBuildingCount, setValidBuildingCount] = useState('0');
  const [description, setDescription] = useState('');
  const [editingId, setEditingId] = useState<number | null>(null);

  const [files, setFiles] = useState<UploadedFile[]>([]);
  const [uploadRole, setUploadRole] = useState('drone_image');
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [gpsLat, setGpsLat] = useState('');
  const [gpsLon, setGpsLon] = useState('');
  const [gpsAlt, setGpsAlt] = useState('');
  const [busy, setBusy] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadFiles = async (missionId: number) => {
    try {
      const list = await api.listMissionFiles(missionId);
      setFiles(list);
    } catch {
      setFiles([]);
    }
  };

  useEffect(() => {
    if (activeMission) {
      void loadFiles(activeMission.id);
    } else {
      setFiles([]);
    }
  }, [activeMission?.id]);

  const resetForm = () => {
    setEditingId(null);
    setName('');
    setDisasterType('flood');
    setLocationName('');
    setLatitude('');
    setLongitude('');
    setValidBuildingCount('0');
    setDescription('');
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const payload = {
        name,
        disaster_type: disasterType,
        location_name: locationName,
        latitude: latitude ? Number(latitude) : null,
        longitude: longitude ? Number(longitude) : null,
        valid_building_count: Number(validBuildingCount) || 0,
        description,
      };
      let saved: Mission;
      if (editingId) {
        saved = await api.updateMission(editingId, payload);
        setStatusMsg(`Mission ${saved.mission_code} updated.`);
      } else {
        saved = await api.createMission(payload);
        setStatusMsg(`Mission ${saved.mission_code} created in SQLite.`);
      }
      resetForm();
      await refreshMissions();
      setActiveMissionId(saved.id);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Mission save failed');
    } finally {
      setBusy(false);
    }
  };

  const handleEdit = (m: Mission) => {
    setEditingId(m.id);
    setName(m.name);
    setDisasterType(m.disaster_type);
    setLocationName(m.location_name);
    setLatitude(m.latitude !== null ? String(m.latitude) : '');
    setLongitude(m.longitude !== null ? String(m.longitude) : '');
    setValidBuildingCount(String(m.valid_building_count));
    setDescription(m.description);
  };

  const handleDelete = async (id: number) => {
    setBusy(true);
    try {
      await api.deleteMission(id);
      setStatusMsg('Mission removed.');
      await refreshMissions();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Delete failed');
    } finally {
      setBusy(false);
    }
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeMission || selectedFiles.length === 0) return;
    setBusy(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      await api.uploadMissionFiles(activeMission.id, uploadRole, selectedFiles, {
        gps_lat: gpsLat ? Number(gpsLat) : undefined,
        gps_lon: gpsLon ? Number(gpsLon) : undefined,
        gps_alt: gpsAlt ? Number(gpsAlt) : undefined,
      });
      setSelectedFiles([]);
      await loadFiles(activeMission.id);
      await refreshMissions();
      setStatusMsg(`Uploaded ${selectedFiles.length} file(s) to ${activeMission.mission_code}.`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Upload failed');
    } finally {
      setBusy(false);
    }
  };

  const handleStartPipeline = async (missionId: number) => {
    setBusy(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await api.runOrchestration(missionId);
      await refreshMissions();
      await loadFiles(missionId);
      setStatusMsg(
        `Multi-agent pipeline finished (${res.status}). Run ID: ${res.run_id}. View full trace in AI Agent Control Center.`
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Pipeline execution failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Mission Management"
        description="Create, edit, upload multi-modal disaster imagery/videos, and launch end-to-end agent analysis."
      />

      {statusMsg && <DisclaimerBanner tone="info" title="Status" text={statusMsg} />}
      {errorMsg && <DisclaimerBanner tone="warning" title="Error" text={errorMsg} />}

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        {/* Create / Edit Form */}
        <Panel
          title={editingId ? 'Edit Disaster Mission' : 'Create New Mission'}
          subtitle="Persisted in SQLite database"
          rightSlot={<FolderPlus className="h-4 w-4 text-cyan-400" aria-hidden="true" />}
        >
          <form onSubmit={handleSubmit} className="space-y-3 text-sm">
            <div>
              <label htmlFor="mission-name" className="mb-1 block text-xs text-slate-300">
                Mission Name
              </label>
              <input
                id="mission-name"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. Velachery Sector-4 Flood Response"
                className="w-full rounded-lg border border-slate-700 bg-navy-900 px-3 py-2 text-slate-100 focus:border-cyan-400 focus:outline-none"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="mission-disaster-type" className="mb-1 block text-xs text-slate-300">
                  Disaster Type
                </label>
                <select
                  id="mission-disaster-type"
                  value={disasterType}
                  onChange={(e) => setDisasterType(e.target.value as DisasterType)}
                  className="w-full rounded-lg border border-slate-700 bg-navy-900 px-3 py-2 text-slate-100 focus:border-cyan-400 focus:outline-none"
                >
                  <option value="flood">Floods</option>
                  <option value="earthquake">Earthquakes</option>
                  <option value="cyclone">Cyclones</option>
                  <option value="landslide">Landslides</option>
                  <option value="other">Other emergencies</option>
                </select>
              </div>
              <div>
                <label htmlFor="mission-building-count" className="mb-1 block text-xs text-slate-300">
                  Valid Building GIS Count
                </label>
                <input
                  id="mission-building-count"
                  type="number"
                  min={0}
                  value={validBuildingCount}
                  onChange={(e) => setValidBuildingCount(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-navy-900 px-3 py-2 text-slate-100 focus:border-cyan-400 focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label htmlFor="mission-location" className="mb-1 block text-xs text-slate-300">
                Location Name
              </label>
              <input
                id="mission-location"
                required
                value={locationName}
                onChange={(e) => setLocationName(e.target.value)}
                placeholder="e.g. Chennai, Tamil Nadu"
                className="w-full rounded-lg border border-slate-700 bg-navy-900 px-3 py-2 text-slate-100 focus:border-cyan-400 focus:outline-none"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="mission-lat" className="mb-1 block text-xs text-slate-300">
                  Latitude (optional)
                </label>
                <input
                  id="mission-lat"
                  type="number"
                  step="any"
                  value={latitude}
                  onChange={(e) => setLatitude(e.target.value)}
                  placeholder="13.0418"
                  className="w-full rounded-lg border border-slate-700 bg-navy-900 px-3 py-2 font-mono text-xs text-slate-100 focus:border-cyan-400 focus:outline-none"
                />
              </div>
              <div>
                <label htmlFor="mission-lon" className="mb-1 block text-xs text-slate-300">
                  Longitude (optional)
                </label>
                <input
                  id="mission-lon"
                  type="number"
                  step="any"
                  value={longitude}
                  onChange={(e) => setLongitude(e.target.value)}
                  placeholder="80.2341"
                  className="w-full rounded-lg border border-slate-700 bg-navy-900 px-3 py-2 font-mono text-xs text-slate-100 focus:border-cyan-400 focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label htmlFor="mission-description" className="mb-1 block text-xs text-slate-300">
                Operational Description
              </label>
              <textarea
                id="mission-description"
                rows={3}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Situation overview, affected zones, sensor sources..."
                className="w-full rounded-lg border border-slate-700 bg-navy-900 px-3 py-2 text-slate-100 focus:border-cyan-400 focus:outline-none"
              />
            </div>

            <div className="flex gap-2">
              <button
                type="submit"
                disabled={busy}
                aria-busy={busy}
                className="flex-1 rounded-lg bg-cyan-500 px-4 py-2 font-mono text-xs font-bold uppercase tracking-wider text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
              >
                {editingId ? 'Save Changes' : 'Create Mission'}
              </button>
              {editingId && (
                <button
                  type="button"
                  onClick={resetForm}
                  className="rounded-lg border border-slate-700 px-3 py-2 text-xs text-slate-200 hover:bg-slate-800"
                >
                  Cancel
                </button>
              )}
            </div>
          </form>
        </Panel>

        {/* Mission History List */}
        <Panel
          title="Mission Registry & History"
          subtitle={`${missions.length} mission(s) stored`}
          className="lg:col-span-2"
        >
          <div className="space-y-2.5 max-h-[430px] overflow-y-auto pr-1">
            {missions.length === 0 ? (
              <p className="py-12 text-center font-mono text-xs text-slate-300">
                No missions created yet. Create one or click LOAD DEMO MISSION in the top bar.
              </p>
            ) : (
              missions.map((m) => {
                const selected = activeMission?.id === m.id;
                return (
                  <div
                    key={m.id}
                    className={`rounded-xl border p-3.5 transition ${
                      selected
                        ? 'border-cyan-400/50 bg-cyan-500/10'
                        : 'border-slate-800 bg-navy-900/75 hover:border-slate-700'
                    }`}
                  >
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-mono text-xs font-semibold text-cyan-300">
                            {m.mission_code}
                          </span>
                          <span className="text-sm font-bold text-white">{m.name}</span>
                          {m.is_demo && (
                            <span className="rounded bg-yellow-400/20 px-1.5 py-0.5 font-mono text-[10px] text-yellow-200">
                              DEMO
                            </span>
                          )}
                          <StatusPill status={m.status} />
                        </div>
                        <div className="text-xs text-slate-300">
                          <span className="capitalize">{m.disaster_type}</span> • {m.location_name}
                          {m.latitude !== null && m.longitude !== null && (
                            <span className="ml-2 font-mono text-[11px] text-slate-300">
                              ({m.latitude.toFixed(4)}, {m.longitude.toFixed(4)})
                            </span>
                          )}
                        </div>
                        <p className="text-xs text-slate-300">{m.description}</p>
                      </div>

                      <div className="flex flex-wrap items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => setActiveMissionId(m.id)}
                          aria-pressed={selected}
                          className="inline-flex items-center gap-1 rounded border border-slate-700 bg-navy-900 px-2.5 py-1.5 font-mono text-[11px] text-slate-100 hover:border-cyan-400/50"
                        >
                          <CheckSquare className="h-3.5 w-3.5 text-cyan-400" aria-hidden="true" />
                          {selected ? 'Active' : 'Select'}
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleStartPipeline(m.id)}
                          disabled={busy}
                          aria-label={`Run 7-agent workflow for ${m.name}`}
                          className="inline-flex items-center gap-1 rounded border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-1.5 font-mono text-[11px] text-emerald-200 hover:bg-emerald-500/25"
                        >
                          <Play className="h-3.5 w-3.5" aria-hidden="true" /> Run Agents
                        </button>
                        <button
                          type="button"
                          onClick={() => handleEdit(m)}
                          aria-label={`Edit mission ${m.name}`}
                          className="rounded border border-slate-700 p-1.5 text-slate-200 hover:text-cyan-300"
                          title="Edit mission"
                        >
                          <Edit3 className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleDelete(m.id)}
                          aria-label={`Delete mission ${m.name}`}
                          className="rounded border border-slate-700 p-1.5 text-slate-200 hover:text-red-300"
                          title="Delete mission"
                        >
                          <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </Panel>
      </div>

      {/* Multi-file Upload for Active Mission */}
      <Panel
        title={`Mission Media & Telemetry Upload ${activeMission ? `— ${activeMission.mission_code}` : ''}`}
        subtitle="Upload JPG, JPEG, PNG, MP4, AVI with optional manual GPS coordinates"
        rightSlot={<UploadCloud className="h-4 w-4 text-cyan-400" aria-hidden="true" />}
      >
        {!activeMission ? (
          <p className="text-xs font-mono text-slate-300">
            Select or create a mission first to upload media files.
          </p>
        ) : (
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <form onSubmit={handleUpload} className="space-y-3 text-sm">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label htmlFor="upload-asset-role" className="mb-1 block text-xs text-slate-300">
                    Asset Role
                  </label>
                  <select
                    id="upload-asset-role"
                    value={uploadRole}
                    onChange={(e) => setUploadRole(e.target.value)}
                    className="w-full rounded-lg border border-slate-700 bg-navy-900 px-3 py-2 text-slate-100"
                  >
                    <option value="drone_image">Drone Image</option>
                    <option value="drone_video">Drone Video (MP4/AVI)</option>
                    <option value="before">Before-Disaster Image</option>
                    <option value="after">After-Disaster Image</option>
                  </select>
                </div>
                <div>
                  <label htmlFor="upload-files-input" className="mb-1 block text-xs text-slate-300">
                    Select Files (Multi)
                  </label>
                  <input
                    id="upload-files-input"
                    type="file"
                    multiple
                    accept=".jpg,.jpeg,.png,.mp4,.avi"
                    onChange={(e) => setSelectedFiles(Array.from(e.target.files || []))}
                    className="w-full rounded-lg border border-slate-700 bg-navy-900 px-2.5 py-1.5 text-xs text-slate-200"
                  />
                </div>
              </div>

              <div className="grid grid-cols-3 gap-2.5">
                <div>
                  <label htmlFor="upload-gps-lat" className="sr-only">
                    Manual GPS Latitude
                  </label>
                  <input
                    id="upload-gps-lat"
                    type="number"
                    step="any"
                    placeholder="Manual GPS Lat"
                    value={gpsLat}
                    onChange={(e) => setGpsLat(e.target.value)}
                    className="w-full rounded-lg border border-slate-700 bg-navy-900 px-2.5 py-1.5 font-mono text-xs text-slate-100"
                  />
                </div>
                <div>
                  <label htmlFor="upload-gps-lon" className="sr-only">
                    Manual GPS Longitude
                  </label>
                  <input
                    id="upload-gps-lon"
                    type="number"
                    step="any"
                    placeholder="Manual GPS Lon"
                    value={gpsLon}
                    onChange={(e) => setGpsLon(e.target.value)}
                    className="w-full rounded-lg border border-slate-700 bg-navy-900 px-2.5 py-1.5 font-mono text-xs text-slate-100"
                  />
                </div>
                <div>
                  <label htmlFor="upload-gps-alt" className="sr-only">
                    Altitude in meters
                  </label>
                  <input
                    id="upload-gps-alt"
                    type="number"
                    step="any"
                    placeholder="Altitude (m)"
                    value={gpsAlt}
                    onChange={(e) => setGpsAlt(e.target.value)}
                    className="w-full rounded-lg border border-slate-700 bg-navy-900 px-2.5 py-1.5 font-mono text-xs text-slate-100"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={busy || selectedFiles.length === 0}
                aria-busy={busy}
                className="rounded-lg border border-cyan-400/50 bg-cyan-500/20 px-4 py-2 font-mono text-xs font-semibold text-cyan-100 hover:bg-cyan-500/30 disabled:opacity-50"
              >
                UPLOAD {selectedFiles.length > 0 ? `(${selectedFiles.length})` : ''} FILES
              </button>
            </form>

            <div className="space-y-2 max-h-56 overflow-y-auto">
              <div className="font-mono text-[11px] uppercase text-slate-300">
                Stored Assets ({files.length})
              </div>
              {files.length === 0 ? (
                <p className="text-xs text-slate-300">No files uploaded to this mission yet.</p>
              ) : (
                files.map((f) => (
                  <div
                    key={f.id}
                    className="flex items-center justify-between rounded-lg border border-slate-800 bg-navy-900/80 px-3 py-2 text-xs"
                  >
                    <div className="min-w-0">
                      <div className="truncate font-semibold text-slate-100">
                        {f.original_filename}
                      </div>
                      <div className="font-mono text-[10px] text-slate-300">
                        Role: {f.file_role} • {(f.file_size_bytes / 1024).toFixed(1)} KB
                        {f.gps_lat !== null && f.gps_lon !== null
                          ? ` • GPS: ${f.gps_lat.toFixed(4)}, ${f.gps_lon.toFixed(4)}`
                          : ' • No EXIF/Manual GPS'}
                      </div>
                    </div>
                    <StatusPill status={f.processed ? 'completed' : 'pending'} />
                  </div>
                ))
              )}
            </div>
          </div>
        )}
      </Panel>
    </div>
  );
}
