import React, { useEffect, useState } from 'react';
import { Save, Settings as SettingsIcon } from 'lucide-react';
import {
  DisclaimerBanner,
  PageHeader,
  Panel,
  StatusPill,
} from '../components/TacticalUI';
import { useMissionStore } from '../hooks/useMissionStore';
import { api } from '../services/api';

export function SettingsPage() {
  const { backendOnline, yoloAvailable, wsConnected } = useMissionStore();
  const [confThreshold, setConfThreshold] = useState('0.25');
  const [frameStride, setFrameStride] = useState('5');
  const [maxUploadMb, setMaxUploadMb] = useState('50');
  const [geoTargetM, setGeoTargetM] = useState('10');
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  useEffect(() => {
    api
      .getSettings()
      .then((s) => {
        if (s.default_conf_threshold !== undefined)
          setConfThreshold(String(s.default_conf_threshold));
        if (s.default_frame_stride !== undefined)
          setFrameStride(String(s.default_frame_stride));
        if (s.max_upload_mb !== undefined) setMaxUploadMb(String(s.max_upload_mb));
        if (s.geo_target_error_m !== undefined)
          setGeoTargetM(String(s.geo_target_error_m));
      })
      .catch(() => {});
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.updateSettings({
      default_conf_threshold: Number(confThreshold),
      default_frame_stride: Number(frameStride),
      max_upload_mb: Number(maxUploadMb),
      geo_target_error_m: Number(geoTargetM),
    });
    setSavedMsg('System inference & telemetry settings saved.');
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="System Settings & CPU Runtime Diagnostics"
        description="Configure CPU-only inference defaults, video sampling budget, and geospatial error thresholds."
      />

      {savedMsg && <DisclaimerBanner tone="info" title="Configuration" text={savedMsg} />}

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Panel
          title="Runtime & Inference Configuration"
          subtitle="Optimized for 16 GB RAM CPU execution"
          rightSlot={<SettingsIcon className="h-4 w-4 text-cyan-400" aria-hidden="true" />}
        >
          <form onSubmit={handleSave} className="space-y-3 text-xs">
            <div>
              <label htmlFor="settings-conf" className="mb-1 block text-slate-300">
                Default YOLO Confidence Threshold (0.10 – 0.90)
              </label>
              <input
                id="settings-conf"
                type="number"
                step="0.05"
                min={0.1}
                max={0.9}
                value={confThreshold}
                onChange={(e) => setConfThreshold(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-navy-900 px-3 py-2 font-mono text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="settings-stride" className="mb-1 block text-slate-300">
                Default Video Frame Sampling Stride
              </label>
              <input
                id="settings-stride"
                type="number"
                min={1}
                max={30}
                value={frameStride}
                onChange={(e) => setFrameStride(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-navy-900 px-3 py-2 font-mono text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="settings-max-upload" className="mb-1 block text-slate-300">
                Max Upload Size (MB)
              </label>
              <input
                id="settings-max-upload"
                type="number"
                min={5}
                max={100}
                value={maxUploadMb}
                onChange={(e) => setMaxUploadMb(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-navy-900 px-3 py-2 font-mono text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="settings-geo-target" className="mb-1 block text-slate-300">
                Georeferencing Target Error (metres)
              </label>
              <input
                id="settings-geo-target"
                type="number"
                min={1}
                max={50}
                value={geoTargetM}
                onChange={(e) => setGeoTargetM(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-navy-900 px-3 py-2 font-mono text-slate-100"
              />
            </div>
            <button
              type="submit"
              className="inline-flex items-center gap-2 rounded-lg bg-cyan-500 px-4 py-2 font-mono font-bold uppercase text-slate-950 hover:bg-cyan-400"
            >
              <Save className="h-3.5 w-3.5" aria-hidden="true" /> SAVE CONFIGURATION
            </button>
          </form>
        </Panel>

        <Panel title="Diagnostics & Architecture Guarantees">
          <div className="space-y-3 text-xs">
            <div className="flex items-center justify-between rounded-lg border border-slate-800 bg-navy-900/80 p-3">
              <span className="text-slate-200">FastAPI + SQLite Engine</span>
              <StatusPill status={backendOnline ? 'online' : 'failed'} />
            </div>
            <div className="flex items-center justify-between rounded-lg border border-slate-800 bg-navy-900/80 p-3">
              <span className="text-slate-200">PyTorch CPU + YOLOv8n</span>
              <StatusPill
                status={yoloAvailable ? 'completed' : 'pending'}
                label={yoloAvailable ? 'LOADED' : 'ON-DEMAND'}
              />
            </div>
            <div className="flex items-center justify-between rounded-lg border border-slate-800 bg-navy-900/80 p-3">
              <span className="text-slate-200">WebSocket Telemetry Link</span>
              <StatusPill status={wsConnected ? 'online' : 'pending'} />
            </div>
            <div className="rounded-lg border border-slate-800 bg-navy-900/60 p-3 text-slate-300 space-y-1">
              <div className="font-mono uppercase text-cyan-300">Honesty & Safety Guardrails</div>
              <p>• Operates locally without mandatory paid LLM or GPU APIs.</p>
              <p>• Never fabricates GPS coordinates when telemetry is missing.</p>
              <p>• Resource deployments remain gated on human operator approval.</p>
            </div>
          </div>
        </Panel>
      </div>
    </div>
  );
}
