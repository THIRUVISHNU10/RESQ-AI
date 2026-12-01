import { useEffect, useState } from 'react';
import { GitCompare, Layers, Upload } from 'lucide-react';
import {
  ConcernBadge,
  DisclaimerBanner,
  PageHeader,
  Panel,
} from '../components/TacticalUI';
import { useMissionStore } from '../hooks/useMissionStore';
import { api, resolveMediaUrl } from '../services/api';
import type { DamageAssessment, UploadedFile } from '../types';

export function DamageAssessmentPage() {
  const { activeMission } = useMissionStore();
  const [images, setImages] = useState<UploadedFile[]>([]);
  const [beforeId, setBeforeId] = useState<number | null>(null);
  const [afterId, setAfterId] = useState<number | null>(null);
  const [assessments, setAssessments] = useState<DamageAssessment[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = async (missionId: number) => {
    const [files, list] = await Promise.all([
      api.listMissionFiles(missionId),
      api.listDamageAssessments(missionId),
    ]);
    const imgs = files.filter((f) => f.media_type === 'image');
    setImages(imgs);
    setAssessments(list);
    const bef = imgs.find((f) => f.file_role === 'before') || imgs[0] || null;
    const aft = imgs.find((f) => f.file_role === 'after') || imgs[1] || imgs[0] || null;
    setBeforeId((prev) => (prev && imgs.some((i) => i.id === prev) ? prev : bef?.id ?? null));
    setAfterId((prev) => (prev && imgs.some((i) => i.id === prev) ? prev : aft?.id ?? null));
  };

  useEffect(() => {
    if (activeMission) void loadData(activeMission.id);
  }, [activeMission?.id]);

  const handleUploadRole = async (role: 'before' | 'after', fileList: FileList | null) => {
    if (!activeMission || !fileList?.length) return;
    setBusy(true);
    setError(null);
    try {
      const uploaded = await api.uploadMissionFiles(activeMission.id, role, Array.from(fileList));
      await loadData(activeMission.id);
      if (uploaded[0]) {
        if (role === 'before') setBeforeId(uploaded[0].id);
        else setAfterId(uploaded[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed');
    } finally {
      setBusy(false);
    }
  };

  const handleCompare = async () => {
    if (!activeMission || !beforeId || !afterId) return;
    setBusy(true);
    setError(null);
    try {
      await api.compareBeforeAfter({
        mission_id: activeMission.id,
        before_file_id: beforeId,
        after_file_id: afterId,
      });
      await loadData(activeMission.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Image comparison failed');
    } finally {
      setBusy(false);
    }
  };

  const latest = assessments[0] || null;

  return (
    <div className="space-y-5">
      <PageHeader
        title="Damage Assessment Agent"
        description="OpenCV before/after registration, visual change detection, difference heatmaps, and evidence-based concern scoring."
      />

      <DisclaimerBanner
        tone="warning"
        title="Assessment Limitation"
        text="Visual pixel and structural-similarity differences highlight potential surface or inundation changes. Image differences alone do not confirm structural engineering failure."
      />

      {error && <DisclaimerBanner tone="warning" title="Error" text={error} />}

      {!activeMission ? (
        <Panel title="No Active Mission">
          <p className="text-xs font-mono text-slate-300">Select or load a mission first.</p>
        </Panel>
      ) : (
        <>
          <Panel
            title="Before & After Comparison Setup"
            subtitle="Upload or select baseline and post-event imagery"
            rightSlot={<Layers className="h-4 w-4 text-cyan-400" aria-hidden="true" />}
          >
            <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
              <div className="space-y-2">
                <label htmlFor="damage-before-select" className="block text-xs text-slate-300">
                  Before-Disaster Image
                </label>
                <select
                  id="damage-before-select"
                  value={beforeId ?? ''}
                  onChange={(e) => setBeforeId(Number(e.target.value))}
                  className="w-full rounded-lg border border-slate-700 bg-navy-900 px-3 py-2 text-xs text-slate-100"
                >
                  {images.map((img) => (
                    <option key={img.id} value={img.id}>
                      #{img.id} {img.original_filename} ({img.file_role})
                    </option>
                  ))}
                </select>
                <label
                  htmlFor="damage-before-upload"
                  className="inline-flex cursor-pointer items-center gap-1.5 rounded border border-slate-700 bg-navy-900 px-3 py-1.5 text-xs text-cyan-200 hover:border-cyan-400/50"
                >
                  <Upload className="h-3.5 w-3.5" aria-hidden="true" /> Upload Before Image
                  <input
                    id="damage-before-upload"
                    type="file"
                    accept=".jpg,.jpeg,.png"
                    className="sr-only"
                    onChange={(e) => void handleUploadRole('before', e.target.files)}
                  />
                </label>
              </div>

              <div className="space-y-2">
                <label htmlFor="damage-after-select" className="block text-xs text-slate-300">
                  After-Disaster Image
                </label>
                <select
                  id="damage-after-select"
                  value={afterId ?? ''}
                  onChange={(e) => setAfterId(Number(e.target.value))}
                  className="w-full rounded-lg border border-slate-700 bg-navy-900 px-3 py-2 text-xs text-slate-100"
                >
                  {images.map((img) => (
                    <option key={img.id} value={img.id}>
                      #{img.id} {img.original_filename} ({img.file_role})
                    </option>
                  ))}
                </select>
                <label
                  htmlFor="damage-after-upload"
                  className="inline-flex cursor-pointer items-center gap-1.5 rounded border border-slate-700 bg-navy-900 px-3 py-1.5 text-xs text-cyan-200 hover:border-cyan-400/50"
                >
                  <Upload className="h-3.5 w-3.5" aria-hidden="true" /> Upload After Image
                  <input
                    id="damage-after-upload"
                    type="file"
                    accept=".jpg,.jpeg,.png"
                    className="sr-only"
                    onChange={(e) => void handleUploadRole('after', e.target.files)}
                  />
                </label>
              </div>

              <div className="flex items-end">
                <button
                  type="button"
                  disabled={busy || !beforeId || !afterId}
                  aria-busy={busy}
                  onClick={() => void handleCompare()}
                  className="flex w-full items-center justify-center gap-2 rounded-lg bg-cyan-500 px-4 py-2.5 font-mono text-xs font-bold uppercase tracking-wider text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
                >
                  <GitCompare className="h-4 w-4" aria-hidden="true" />
                  {busy ? 'ANALYZING DIFFERENCES...' : 'RUN CHANGE COMPARISON'}
                </button>
              </div>
            </div>
          </Panel>

          {latest && (
            <Panel
              title="Latest Damage Assessment Visual Evidence"
              subtitle={`Alignment: ${latest.alignment_method} • Change: ${latest.change_percentage.toFixed(2)}% • SSIM: ${latest.ssim_score.toFixed(3)}`}
              rightSlot={<ConcernBadge level={latest.concern_level} />}
            >
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
                <div>
                  <div className="mb-1 font-mono text-[11px] text-slate-300">BEFORE BASELINE</div>
                  {latest.before_image_url && (
                    <img
                      src={resolveMediaUrl(latest.before_image_url)}
                      alt="Before-disaster baseline aerial image"
                      className="h-52 w-full rounded-lg border border-slate-800 object-cover"
                    />
                  )}
                </div>
                <div>
                  <div className="mb-1 font-mono text-[11px] text-slate-300">AFTER EVENT</div>
                  {latest.after_image_url && (
                    <img
                      src={resolveMediaUrl(latest.after_image_url)}
                      alt="After-disaster aerial image"
                      className="h-52 w-full rounded-lg border border-slate-800 object-cover"
                    />
                  )}
                </div>
                <div>
                  <div className="mb-1 font-mono text-[11px] text-orange-300">DIFFERENCE HEATMAP</div>
                  {latest.diff_image_url && (
                    <img
                      src={resolveMediaUrl(latest.diff_image_url)}
                      alt="OpenCV visual change heatmap"
                      className="h-52 w-full rounded-lg border border-orange-500/40 object-cover"
                    />
                  )}
                </div>
                <div>
                  <div className="mb-1 font-mono text-[11px] text-red-300">HIGHLIGHTED REGIONS</div>
                  {latest.overlay_image_url && (
                    <img
                      src={resolveMediaUrl(latest.overlay_image_url)}
                      alt="Highlighted visual anomaly regions overlay"
                      className="h-52 w-full rounded-lg border border-red-500/40 object-cover"
                    />
                  )}
                </div>
              </div>

              <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
                <div className="rounded-lg border border-slate-800 bg-navy-900/75 p-3.5 text-xs">
                  <div className="mb-2 font-mono uppercase text-cyan-300">
                    Supporting Evidence ({latest.affected_regions.length} regions)
                  </div>
                  <ul className="list-disc space-y-1 pl-4 text-slate-200">
                    {latest.evidence.map((ev, idx) => (
                      <li key={idx}>{ev}</li>
                    ))}
                  </ul>
                </div>
                <div className="rounded-lg border border-slate-800 bg-navy-900/75 p-3.5 text-xs space-y-2">
                  <div className="font-mono uppercase text-yellow-200">Methodology & Disclaimer</div>
                  <p className="text-slate-200">{latest.methodology_note}</p>
                  <p className="text-orange-200">{latest.disclaimer}</p>
                </div>
              </div>
            </Panel>
          )}
        </>
      )}
    </div>
  );
}
