import { useEffect, useState } from 'react';
import {
  Activity,
  AlertOctagon,
  Building2,
  Camera,
  Car,
  CheckCircle2,
  Cpu,
  Download,
  FileWarning,
  Shield,
  Truck,
  Users,
  Video,
} from 'lucide-react';
import {
  DetectionStatsChart,
  MissionTimelineChart,
  RiskDistributionChart,
} from '../charts/DashboardCharts';
import {
  DisclaimerBanner,
  MetricTile,
  PageHeader,
  Panel,
  RiskBadge,
  StatusPill,
} from '../components/TacticalUI';
import { useMissionStore } from '../hooks/useMissionStore';
import { DisasterMap } from '../maps/DisasterMap';
import { api, resolveMediaUrl } from '../services/api';
import type { DashboardSummary } from '../types';

export function OverviewDashboardPage() {
  const { activeMission, loadDemoMission, demoLoading } = useMissionStore();
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    setLoading(true);
    api
      .getDashboard(activeMission?.id)
      .then((data) => {
        if (mounted) {
          setSummary(data);
          setError(null);
        }
      })
      .catch((err) => {
        if (mounted) setError(err instanceof Error ? err.message : 'Failed to load dashboard');
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, [activeMission?.id]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Disaster Command Dashboard"
        description="Real-time operational telemetry derived strictly from stored mission records."
        actions={
          !summary || summary.total_missions === 0 ? (
            <button
              type="button"
              onClick={() => void loadDemoMission()}
              disabled={demoLoading}
              aria-busy={demoLoading}
              className="rounded-lg border border-cyan-400/50 bg-cyan-500/20 px-4 py-2 font-mono text-xs font-semibold text-cyan-100 hover:bg-cyan-500/30"
            >
              {demoLoading ? 'INITIALIZING CHENNAI DEMO...' : 'LOAD CHENNAI DEMO MISSION'}
            </button>
          ) : null
        }
      />

      {activeMission?.is_demo && (
        <DisclaimerBanner
          tone="simulation"
          title="Simulation Mode Active"
          text="The active mission (Chennai Flood Emergency Response) uses simulated demonstration data and sample imagery. Do not treat demonstration telemetry as live disaster data."
        />
      )}

      {error && <DisclaimerBanner tone="warning" title="API Notice" text={error} />}

      {/* 10 Primary KPI Metrics */}
      <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-3 lg:grid-cols-5">
        <MetricTile
          label="Disaster Missions"
          value={loading ? '—' : summary?.total_missions ?? 0}
          sublabel={
            summary?.demo_missions_count
              ? `${summary.demo_missions_count} demo mission`
              : 'SQLite backed'
          }
          icon={<Shield className="h-4 w-4" />}
          accent="cyan"
        />
        <MetricTile
          label="Images Analyzed"
          value={loading ? '—' : summary?.images_analyzed ?? 0}
          icon={<Camera className="h-4 w-4" />}
          accent="blue"
        />
        <MetricTile
          label="Videos Analyzed"
          value={loading ? '—' : summary?.videos_analyzed ?? 0}
          icon={<Video className="h-4 w-4" />}
          accent="blue"
        />
        <MetricTile
          label="People Detected"
          value={loading ? '—' : summary?.people_detected ?? 0}
          sublabel="YOLOv8n COCO"
          icon={<Users className="h-4 w-4" />}
          accent="cyan"
        />
        <MetricTile
          label="Vehicles Detected"
          value={loading ? '—' : summary?.vehicles_detected ?? 0}
          sublabel="Car / Truck / Bus"
          icon={<Car className="h-4 w-4" />}
          accent="cyan"
        />
        <MetricTile
          label="Valid Buildings Input"
          value={loading ? '—' : summary?.valid_buildings_count ?? 0}
          sublabel="From mission GIS input"
          icon={<Building2 className="h-4 w-4" />}
          accent="amber"
        />
        <MetricTile
          label="Damaged Areas (Est.)"
          value={loading ? '—' : summary?.potentially_damaged_areas ?? 0}
          sublabel="Visual change zones"
          icon={<FileWarning className="h-4 w-4" />}
          accent="orange"
        />
        <MetricTile
          label="High-Priority Zones"
          value={loading ? '—' : summary?.high_priority_locations ?? 0}
          sublabel="HIGH + CRITICAL"
          icon={<AlertOctagon className="h-4 w-4" />}
          accent="red"
        />
        <MetricTile
          label="Active Rescue Teams"
          value={loading ? '—' : summary?.active_rescue_teams ?? 0}
          sublabel="Approved deployments"
          icon={<CheckCircle2 className="h-4 w-4" />}
          accent="emerald"
        />
        <MetricTile
          label="Available Resources"
          value={loading ? '—' : summary?.available_resources ?? 0}
          sublabel="Units across inventory"
          icon={<Truck className="h-4 w-4" />}
          accent="emerald"
        />
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Panel title="Object Detection Statistics" subtitle="Stored AI vision counts across COCO classes">
          <DetectionStatsChart data={summary?.detection_stats || []} />
        </Panel>

        <Panel title="Risk Distribution & Severity" subtitle="Decision-support risk breakdown">
          <RiskDistributionChart data={summary?.risk_distribution || []} />
          <div className="mt-2 grid grid-cols-4 gap-2 text-center font-mono text-[11px]">
            {(summary?.severity_overview || []).map((s) => (
              <div key={s.level} className="rounded border border-slate-800 bg-navy-900/70 py-1.5">
                <div className="text-slate-300">{s.level}</div>
                <div className="text-sm font-bold text-slate-100">{s.count}</div>
              </div>
            ))}
          </div>
        </Panel>

        <Panel title="Mission Activity Timeline" subtitle="Missions and detections over time">
          <MissionTimelineChart data={summary?.mission_timeline || []} />
        </Panel>
      </div>

      {/* Map Preview + Agent Execution Status */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <Panel
          title="Geo-Intelligence Map Preview"
          subtitle="Georeferenced detections, risk zones, hospitals & rescue stations"
          className="xl:col-span-2"
        >
          <DisasterMap
            center={
              activeMission?.latitude && activeMission?.longitude
                ? [activeMission.latitude, activeMission.longitude]
                : [13.0418, 80.2341]
            }
            zoom={12}
            heightClass="h-[340px]"
            markers={summary?.map_preview_points || []}
          />
        </Panel>

        <Panel
          title="7-Agent Execution Status"
          subtitle="Latest recorded pipeline states"
          rightSlot={<Cpu className="h-4 w-4 text-cyan-400" aria-hidden="true" />}
        >
          <div className="space-y-2.5">
            {(summary?.agent_statuses || []).length === 0 ? (
              <p className="py-12 text-center font-mono text-xs text-slate-300">
                No agent pipeline runs recorded yet.
              </p>
            ) : (
              summary?.agent_statuses.map((ag) => (
                <div
                  key={ag.agent_name}
                  className="flex items-center justify-between rounded-lg border border-slate-800 bg-navy-900/75 px-3 py-2"
                >
                  <div>
                    <div className="text-xs font-semibold text-slate-100">{ag.agent_name}</div>
                    <div className="font-mono text-[10px] text-slate-300">
                      {ag.last_duration_ms !== null ? `${ag.last_duration_ms} ms` : 'Awaiting run'}
                    </div>
                  </div>
                  <StatusPill status={ag.status} />
                </div>
              ))
            )}
          </div>
        </Panel>
      </div>

      {/* Alerts & Reports */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Panel
          title="Recent Emergency Alerts"
          subtitle="Derived from high & critical priority assessments"
          rightSlot={<Activity className="h-4 w-4 text-orange-400" aria-hidden="true" />}
        >
          <div className="space-y-2.5">
            {(summary?.recent_alerts || []).length === 0 ? (
              <p className="py-8 text-center font-mono text-xs text-slate-300">
                No alerts recorded for stored missions.
              </p>
            ) : (
              summary?.recent_alerts.map((alert) => (
                <div
                  key={alert.id}
                  className="flex items-start justify-between gap-3 rounded-lg border border-slate-800 bg-navy-900/70 p-3"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <RiskBadge level={alert.severity} />
                      <span className="text-xs font-semibold text-slate-100">
                        {alert.mission_name}
                      </span>
                      {alert.is_demo && (
                        <span className="font-mono text-[10px] text-yellow-200">[DEMO]</span>
                      )}
                    </div>
                    <p className="text-xs text-slate-300">{alert.message}</p>
                  </div>
                  <span className="shrink-0 font-mono text-[10px] text-slate-300">
                    {new Date(alert.timestamp).toLocaleTimeString()}
                  </span>
                </div>
              ))
            )}
          </div>
        </Panel>

        <Panel title="Latest Mission Reports" subtitle="Exportable situational intelligence packages">
          <div className="space-y-2.5">
            {(summary?.latest_reports || []).length === 0 ? (
              <p className="py-8 text-center font-mono text-xs text-slate-300">
                No reports generated yet. Generate one from Reports & Analytics.
              </p>
            ) : (
              summary?.latest_reports.map((rep) => (
                <div
                  key={rep.id}
                  className="flex items-center justify-between gap-3 rounded-lg border border-slate-800 bg-navy-900/70 p-3"
                >
                  <div className="min-w-0">
                    <div className="truncate text-xs font-semibold text-slate-100">{rep.title}</div>
                    <p className="mt-0.5 truncate text-xs text-slate-300">{rep.summary}</p>
                  </div>
                  {rep.pdf_url && (
                    <a
                      href={resolveMediaUrl(rep.pdf_url)}
                      target="_blank"
                      rel="noreferrer"
                      aria-label={`Download PDF report for ${rep.title}`}
                      className="inline-flex shrink-0 items-center gap-1 rounded border border-cyan-500/40 bg-cyan-500/15 px-2.5 py-1.5 font-mono text-[11px] text-cyan-100 hover:bg-cyan-500/25"
                    >
                      <Download className="h-3.5 w-3.5" aria-hidden="true" /> PDF
                    </a>
                  )}
                </div>
              ))
            )}
          </div>
        </Panel>
      </div>
    </div>
  );
}
