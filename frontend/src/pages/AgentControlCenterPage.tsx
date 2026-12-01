import React, { useEffect, useState } from 'react';
import { ArrowRight, CheckCircle2, Cpu, Play, Terminal } from 'lucide-react';
import {
  DisclaimerBanner,
  PageHeader,
  Panel,
  StatusPill,
} from '../components/TacticalUI';
import { useMissionStore } from '../hooks/useMissionStore';
import { api } from '../services/api';
import type { AgentExecution } from '../types';

const WORKFLOW_STAGES = [
  'DataValidation',
  'VisionAgent',
  'DamageAssessmentAgent',
  'GeoIntelligenceAgent',
  'RiskAnalysisAgent',
  'RouteIntelligenceAgent',
  'ResourceAllocationAgent',
  'MissionCommanderAgent',
];

export function AgentControlCenterPage() {
  const { activeMission, wsEvents, clearWsEvents } = useMissionStore();
  const [executions, setExecutions] = useState<AgentExecution[]>([]);
  const [selectedAgent, setSelectedAgent] = useState<AgentExecution | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadExecutions = async (missionId: number) => {
    const list = await api.getMissionAgentExecutions(missionId);
    setExecutions(list);
    if (list.length > 0 && !selectedAgent) {
      setSelectedAgent(list[list.length - 1]);
    }
  };

  useEffect(() => {
    if (activeMission) void loadExecutions(activeMission.id);
  }, [activeMission?.id]);

  useEffect(() => {
    if (activeMission && wsEvents.length > 0) {
      void loadExecutions(activeMission.id);
    }
  }, [wsEvents.length]);

  const handleRunOrchestrator = async () => {
    if (!activeMission) return;
    setRunning(true);
    setError(null);
    clearWsEvents();
    try {
      const res = await api.runOrchestration(activeMission.id);
      setExecutions(res.agent_executions);
      if (res.agent_executions.length > 0) {
        setSelectedAgent(res.agent_executions[res.agent_executions.length - 1]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Agent orchestration failed');
    } finally {
      setRunning(false);
    }
  };

  const latestByAgent = new Map<string, AgentExecution>();
  executions.forEach((ex) => latestByAgent.set(ex.agent_name, ex));

  return (
    <div className="space-y-5">
      <PageHeader
        title="AI Agent Control Center"
        description="Seven specialized Python agents orchestrated by the Mission Commander without external LLM dependencies."
        actions={
          <button
            type="button"
            disabled={running || !activeMission}
            aria-busy={running}
            onClick={() => void handleRunOrchestrator()}
            className="inline-flex items-center gap-2 rounded-lg bg-cyan-500 px-4 py-2 font-mono text-xs font-bold uppercase tracking-wider text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
          >
            <Play className="h-4 w-4" aria-hidden="true" />
            {running ? 'ORCHESTRATING AGENTS...' : 'EXECUTE 7-AGENT WORKFLOW'}
          </button>
        }
      />

      {error && <DisclaimerBanner tone="warning" title="Pipeline Error" text={error} />}

      <Panel
        title="Agentic Execution Pipeline"
        subtitle="Click any agent node to inspect structured inputs, outputs, evidence, and recommendations"
        rightSlot={<Cpu className="h-4 w-4 text-cyan-400" aria-hidden="true" />}
      >
        <div role="list" aria-label="Agent pipeline stages" className="flex flex-wrap items-center gap-2">
          {WORKFLOW_STAGES.map((stage, idx) => {
            const ex = latestByAgent.get(stage);
            const active = selectedAgent?.agent_name === stage;
            return (
              <React.Fragment key={stage}>
                <button
                  type="button"
                  onClick={() => ex && setSelectedAgent(ex)}
                  aria-pressed={active}
                  aria-label={`Inspect ${stage} execution (${ex?.status || 'pending'})`}
                  className={`flex flex-col items-start rounded-xl border px-3.5 py-2.5 text-left transition ${
                    active
                      ? 'border-cyan-400 bg-cyan-500/15 shadow-glowCyan'
                      : 'border-slate-700/80 bg-navy-900/80 hover:border-cyan-500/40'
                  }`}
                >
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[10px] text-slate-300">0{idx + 1}</span>
                    <span className="text-xs font-semibold text-white">{stage}</span>
                  </div>
                  <div className="mt-1.5 flex items-center gap-2">
                    <StatusPill status={ex?.status || 'pending'} />
                    {ex?.duration_ms !== null && ex?.duration_ms !== undefined && (
                      <span className="font-mono text-[10px] text-slate-300">
                        {ex.duration_ms}ms
                      </span>
                    )}
                  </div>
                </button>
                {idx < WORKFLOW_STAGES.length - 1 && (
                  <ArrowRight className="h-4 w-4 shrink-0 text-cyan-400/70" aria-hidden="true" />
                )}
              </React.Fragment>
            );
          })}
        </div>
      </Panel>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <Panel
          title={selectedAgent ? selectedAgent.agent_name : 'Agent Execution Inspector'}
          subtitle={
            selectedAgent
              ? `Run ${selectedAgent.run_id} • Duration: ${selectedAgent.duration_ms ?? 0} ms`
              : 'Run workflow or click a stage above'
          }
          className="lg:col-span-2"
        >
          {!selectedAgent ? (
            <p className="py-12 text-center font-mono text-xs text-slate-300">
              No execution selected. Click EXECUTE 7-AGENT WORKFLOW to run the Mission Commander.
            </p>
          ) : (
            <div className="space-y-4 text-xs">
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                <div className="rounded-lg border border-slate-800 bg-navy-900/80 p-3">
                  <div className="mb-1.5 font-mono text-[11px] uppercase text-cyan-300">
                    Structured Input
                  </div>
                  <pre className="max-h-40 overflow-auto font-mono text-[11px] text-slate-200">
                    {JSON.stringify(selectedAgent.input_summary, null, 2)}
                  </pre>
                </div>
                <div className="rounded-lg border border-slate-800 bg-navy-900/80 p-3">
                  <div className="mb-1.5 font-mono text-[11px] uppercase text-emerald-300">
                    Structured Output
                  </div>
                  <pre className="max-h-40 overflow-auto font-mono text-[11px] text-slate-200">
                    {JSON.stringify(selectedAgent.output_summary, null, 2)}
                  </pre>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                <div className="rounded-lg border border-slate-800 bg-navy-900/80 p-3">
                  <div className="mb-1.5 font-mono text-[11px] uppercase text-slate-200">
                    Findings
                  </div>
                  <ul className="list-disc space-y-1 pl-4 text-slate-200">
                    {selectedAgent.findings.map((f, i) => (
                      <li key={i}>{f}</li>
                    ))}
                  </ul>
                </div>
                <div className="rounded-lg border border-slate-800 bg-navy-900/80 p-3">
                  <div className="mb-1.5 font-mono text-[11px] uppercase text-slate-200">
                    Evidence
                  </div>
                  <ul className="list-disc space-y-1 pl-4 text-slate-200">
                    {selectedAgent.evidence.map((ev, i) => (
                      <li key={i}>{ev}</li>
                    ))}
                  </ul>
                </div>
                <div className="rounded-lg border border-slate-800 bg-navy-900/80 p-3">
                  <div className="mb-1.5 font-mono text-[11px] uppercase text-cyan-300">
                    Recommendations
                  </div>
                  <ul className="space-y-1 text-cyan-100">
                    {selectedAgent.recommendations.map((rec, i) => (
                      <li key={i} className="flex items-start gap-1.5">
                        <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-cyan-400" aria-hidden="true" />
                        <span>{rec}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>

              {selectedAgent.errors.length > 0 && (
                <div
                  role="alert"
                  className="rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-red-200"
                >
                  <div className="font-mono uppercase text-[11px]">Errors / Warnings</div>
                  <ul className="list-disc pl-4 mt-1">
                    {selectedAgent.errors.map((err, i) => (
                      <li key={i}>{err}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
        </Panel>

        <Panel
          title="Live Agent Event Stream"
          subtitle="WebSocket real-time orchestration logs"
          rightSlot={<Terminal className="h-4 w-4 text-emerald-400" aria-hidden="true" />}
        >
          <div
            role="log"
            aria-live="polite"
            aria-label="Live agent execution telemetry log"
            className="max-h-[420px] space-y-2 overflow-y-auto font-mono text-[11px]"
          >
            {wsEvents.length === 0 ? (
              <p className="py-12 text-center text-slate-300">
                WebSocket stream ready. Run the agent workflow to observe real-time stage updates.
              </p>
            ) : (
              wsEvents.map((ev, idx) => (
                <div
                  key={idx}
                  className="rounded border border-slate-800 bg-navy-900/90 p-2.5"
                >
                  <div className="flex items-center justify-between text-cyan-300">
                    <span>{ev.agent_name || ev.type}</span>
                    <span className="text-[10px] text-slate-300">
                      {new Date(ev.timestamp).toLocaleTimeString()}
                    </span>
                  </div>
                  <div className="mt-0.5 text-slate-200">{ev.message}</div>
                </div>
              ))
            )}
          </div>
        </Panel>
      </div>
    </div>
  );
}
