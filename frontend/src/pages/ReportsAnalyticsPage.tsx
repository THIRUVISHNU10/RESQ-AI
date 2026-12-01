import { useEffect, useState } from 'react';
import { Download, FileSpreadsheet, FileText, Globe } from 'lucide-react';
import {
  DisclaimerBanner,
  PageHeader,
  Panel,
} from '../components/TacticalUI';
import { useMissionStore } from '../hooks/useMissionStore';
import { api, resolveMediaUrl } from '../services/api';
import type { ReportRecord } from '../types';

export function ReportsAnalyticsPage() {
  const { activeMission } = useMissionStore();
  const [reports, setReports] = useState<ReportRecord[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadReports = async () => {
    const list = await api.listReports(activeMission?.id);
    setReports(list);
  };

  useEffect(() => {
    void loadReports();
  }, [activeMission?.id]);

  const handleGenerate = async () => {
    if (!activeMission) return;
    setBusy(true);
    setError(null);
    try {
      await api.generateReport(activeMission.id);
      await loadReports();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Report generation failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Reports & Analytics Export"
        description="Generate complete disaster intelligence reports with embedded annotated visuals, evidence, and explicit limitations."
        actions={
          <button
            type="button"
            disabled={busy || !activeMission}
            aria-busy={busy}
            onClick={() => void handleGenerate()}
            className="inline-flex items-center gap-2 rounded-lg bg-cyan-500 px-4 py-2 font-mono text-xs font-bold uppercase text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
          >
            <FileText className="h-4 w-4" aria-hidden="true" />
            {busy ? 'GENERATING PACKAGE...' : 'GENERATE FULL MISSION REPORT'}
          </button>
        }
      />

      {error && <DisclaimerBanner tone="warning" title="Report Error" text={error} />}

      {reports.length === 0 ? (
        <Panel title="No Generated Reports">
          <p className="text-xs font-mono text-slate-300">
            Select a mission and click GENERATE FULL MISSION REPORT to create PDF, CSV, GeoJSON, and JSON bundles.
          </p>
        </Panel>
      ) : (
        <div className="space-y-4">
          {reports.map((rep) => (
            <Panel
              key={rep.id}
              title={rep.title}
              subtitle={`Generated ${new Date(rep.created_at).toLocaleString()}`}
              rightSlot={
                <div className="flex flex-wrap gap-2">
                  {rep.pdf_url && (
                    <a
                      href={resolveMediaUrl(rep.pdf_url)}
                      download
                      aria-label={`Download PDF report for ${rep.title}`}
                      className="inline-flex items-center gap-1.5 rounded border border-cyan-500/40 bg-cyan-500/15 px-3 py-1.5 font-mono text-xs text-cyan-100 hover:bg-cyan-500/25"
                    >
                      <Download className="h-3.5 w-3.5" aria-hidden="true" /> PDF
                    </a>
                  )}
                  {rep.csv_url && (
                    <a
                      href={resolveMediaUrl(rep.csv_url)}
                      download
                      aria-label={`Download CSV export for ${rep.title}`}
                      className="inline-flex items-center gap-1.5 rounded border border-slate-700 bg-navy-900 px-3 py-1.5 font-mono text-xs text-slate-100 hover:border-cyan-400/50"
                    >
                      <FileSpreadsheet className="h-3.5 w-3.5" aria-hidden="true" /> CSV
                    </a>
                  )}
                  {rep.geojson_url && (
                    <a
                      href={resolveMediaUrl(rep.geojson_url)}
                      download
                      aria-label={`Download GeoJSON export for ${rep.title}`}
                      className="inline-flex items-center gap-1.5 rounded border border-slate-700 bg-navy-900 px-3 py-1.5 font-mono text-xs text-slate-100 hover:border-cyan-400/50"
                    >
                      <Globe className="h-3.5 w-3.5" aria-hidden="true" /> GeoJSON
                    </a>
                  )}
                  {rep.json_url && (
                    <a
                      href={resolveMediaUrl(rep.json_url)}
                      download
                      aria-label={`Download JSON export for ${rep.title}`}
                      className="inline-flex items-center gap-1.5 rounded border border-slate-700 bg-navy-900 px-3 py-1.5 font-mono text-xs text-slate-100 hover:border-cyan-400/50"
                    >
                      <Download className="h-3.5 w-3.5" aria-hidden="true" /> JSON
                    </a>
                  )}
                </div>
              }
            >
              <p className="text-xs text-slate-200">{rep.summary}</p>
              {rep.limitations.length > 0 && (
                <div className="mt-3 rounded-lg border border-slate-800 bg-navy-900/80 p-3 text-xs">
                  <div className="mb-1 font-mono text-[11px] uppercase text-yellow-200">
                    Documented Limitations & Scope
                  </div>
                  <ul className="list-disc space-y-1 pl-4 text-slate-300">
                    {rep.limitations.map((lim, idx) => (
                      <li key={idx}>{lim}</li>
                    ))}
                  </ul>
                </div>
              )}
            </Panel>
          ))}
        </div>
      )}
    </div>
  );
}
