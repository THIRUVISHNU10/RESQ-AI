import { useEffect, useState } from 'react';
import { AlertTriangle, RefreshCw } from 'lucide-react';
import {
  DisclaimerBanner,
  PageHeader,
  Panel,
  RiskBadge,
} from '../components/TacticalUI';
import { useMissionStore } from '../hooks/useMissionStore';
import { api } from '../services/api';
import type { RiskAssessment } from '../types';

export function RiskAnalysisPage() {
  const { activeMission } = useMissionStore();
  const [risks, setRisks] = useState<RiskAssessment[]>([]);
  const [busy, setBusy] = useState(false);

  const loadRisks = async (missionId: number) => {
    const list = await api.getMissionRisks(missionId);
    setRisks(list);
  };

  useEffect(() => {
    if (activeMission) void loadRisks(activeMission.id);
  }, [activeMission?.id]);

  const handleRecalculate = async () => {
    if (!activeMission) return;
    setBusy(true);
    try {
      const updated = await api.recalculateMissionRisk(activeMission.id);
      setRisks(updated);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Risk Analysis & Prioritization Engine"
        description="Transparent 0–100 decision-support scoring across detected population, valid building inputs, road accessibility, and facility proximity."
        actions={
          <button
            type="button"
            disabled={busy || !activeMission}
            aria-busy={busy}
            onClick={() => void handleRecalculate()}
            className="inline-flex items-center gap-2 rounded-lg border border-cyan-500/40 bg-cyan-500/15 px-3.5 py-2 font-mono text-xs font-semibold text-cyan-100 hover:bg-cyan-500/25 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${busy ? 'animate-spin' : ''}`} aria-hidden="true" />
            RECALCULATE RISK SCORES
          </button>
        }
      />

      <DisclaimerBanner
        tone="warning"
        title="Decision-Support Score"
        text="Risk scores (0–25 LOW, 26–50 MODERATE, 51–75 HIGH, 76–100 CRITICAL) are transparent prioritization heuristics based on stored inputs, not validated disaster-prediction models."
      />

      {risks.length === 0 ? (
        <Panel title="No Risk Assessments">
          <p className="text-xs font-mono text-slate-300">
            Run the Risk Analysis Agent or click RECALCULATE RISK SCORES to rank zones.
          </p>
        </Panel>
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {risks.map((r, idx) => (
            <Panel
              key={r.id}
              title={`#${idx + 1} Priority — ${r.zone_name}`}
              subtitle={
                r.latitude && r.longitude
                  ? `Coords: ${r.latitude.toFixed(4)}, ${r.longitude.toFixed(4)}`
                  : 'Sector level estimate'
              }
              rightSlot={
                <div className="flex items-center gap-2">
                  <span className="font-mono text-lg font-bold text-white">
                    {r.risk_score.toFixed(1)}
                    <span className="text-xs text-slate-300">/100</span>
                  </span>
                  <RiskBadge level={r.risk_level} />
                </div>
              }
            >
              <div className="space-y-3 text-xs">
                <div className="grid grid-cols-3 gap-2 font-mono">
                  <div className="rounded border border-slate-800 bg-navy-900/80 p-2">
                    <div className="text-[10px] text-slate-300">PEOPLE</div>
                    <div className="text-sm font-bold text-cyan-300">{r.detected_people}</div>
                  </div>
                  <div className="rounded border border-slate-800 bg-navy-900/80 p-2">
                    <div className="text-[10px] text-slate-300">VALID BLDGS</div>
                    <div className="text-sm font-bold text-orange-300">
                      {r.damaged_buildings_input}
                    </div>
                  </div>
                  <div className="rounded border border-slate-800 bg-navy-900/80 p-2">
                    <div className="text-[10px] text-slate-300">FLOOD / IMPACT</div>
                    <div className="text-sm font-bold text-yellow-200">
                      {r.flood_extent_pct.toFixed(1)}%
                    </div>
                  </div>
                </div>

                <div className="space-y-1.5">
                  <div className="font-mono text-[11px] uppercase text-slate-300">
                    Contributing Factors
                  </div>
                  {r.factors.map((f, i) => (
                    <div
                      key={i}
                      className="flex items-center justify-between rounded border border-slate-800/80 bg-navy-900/50 px-2.5 py-1.5"
                    >
                      <span className="text-slate-200">
                        <strong className="text-slate-100">{f.factor}:</strong> {f.detail}
                      </span>
                      <span className="font-mono text-cyan-300">+{f.contribution.toFixed(1)}</span>
                    </div>
                  ))}
                </div>

                <div className="rounded-lg border border-cyan-500/25 bg-cyan-500/10 p-2.5 text-cyan-100">
                  <div className="flex items-center gap-1.5 font-mono text-[11px] uppercase text-cyan-200">
                    <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" /> Recommended Response
                  </div>
                  <p className="mt-1">{r.recommended_response}</p>
                </div>
              </div>
            </Panel>
          ))}
        </div>
      )}
    </div>
  );
}
