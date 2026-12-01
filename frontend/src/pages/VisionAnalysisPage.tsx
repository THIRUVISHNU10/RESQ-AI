import React, { useEffect, useState } from 'react';
import { Download, Eye, Play, Upload } from 'lucide-react';
import {
  DisclaimerBanner,
  PageHeader,
  Panel,
  StatusPill,
} from '../components/TacticalUI';
import { useMissionStore } from '../hooks/useMissionStore';
import { api, resolveMediaUrl } from '../services/api';
import type { Detection, UploadedFile, VisionProcessResult } from '../types';

export function VisionAnalysisPage() {
  const { activeMission } = useMissionStore();
  const [files, setFiles] = useState<UploadedFile[]>([]);
  const [detections, setDetections] = useState<Detection[]>([]);
  const [selectedFileId, setSelectedFileId] = useState<number | null>(null);
  const [confThreshold, setConfThreshold] = useState(0.25);
  const [frameStride, setFrameStride] = useState(5);
  const [result, setResult] = useState<VisionProcessResult | null>(null);
  const [processing, setProcessing] = useState(false);
  const [progressNote, setProgressNote] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadMissionVision = async (missionId: number) => {
    const [fList, dList] = await Promise.all([
      api.listMissionFiles(missionId),
      api.listMissionDetections(missionId),
    ]);
    const media = fList.filter((f) => f.media_type === 'image' || f.media_type === 'video');
    setFiles(media);
    setDetections(dList);
    if (media.length > 0 && !media.some((m) => m.id === selectedFileId)) {
      setSelectedFileId(media[0].id);
    }
  };

  useEffect(() => {
    if (activeMission) {
      void loadMissionVision(activeMission.id);
    }
  }, [activeMission?.id]);

  const handleQuickUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!activeMission || !e.target.files?.length) return;
    const uploadedList = Array.from(e.target.files);
    const first = uploadedList[0];
    const isVideo = /\.(mp4|avi)$/i.test(first.name);
    setProcessing(true);
    setError(null);
    try {
      const created = await api.uploadMissionFiles(
        activeMission.id,
        isVideo ? 'drone_video' : 'drone_image',
        uploadedList
      );
      await loadMissionVision(activeMission.id);
      if (created[0]) setSelectedFileId(created[0].id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed');
    } finally {
      setProcessing(false);
    }
  };

  const handleDetect = async () => {
    if (!selectedFileId || !activeMission) return;
    setProcessing(true);
    setError(null);
    setProgressNote('Running CPU YOLOv8 nano inference...');
    try {
      const res = await api.runVisionDetection(selectedFileId, confThreshold, frameStride);
      setResult(res);
      await loadMissionVision(activeMission.id);
      setProgressNote(
        `Processed ${res.frames_processed} frame(s); detected ${res.total_detections} supported object(s).`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Detection failed');
      setProgressNote(null);
    } finally {
      setProcessing(false);
    }
  };

  const selectedFile = files.find((f) => f.id === selectedFileId) || null;
  const annotatedUrl = result?.annotated_url || selectedFile?.annotated_url || null;

  return (
    <div className="space-y-5">
      <PageHeader
        title="AI Vision Agent — Object Detection"
        description="CPU-optimized Ultralytics YOLOv8 nano inference for images (JPG/PNG) and sequential video streams (MP4/AVI)."
      />

      <DisclaimerBanner
        tone="info"
        title="Model Capability Scope"
        text="Standard YOLOv8n COCO pretrained weights detect supported classes (person, car, truck, bus, motorcycle, bicycle, boat). It does NOT claim to detect buildings, floodwater masks, or structural failure unless a specialized model is registered."
      />

      {error && <DisclaimerBanner tone="warning" title="Vision Error" text={error} />}
      {progressNote && <DisclaimerBanner tone="info" title="Inference Status" text={progressNote} />}

      {!activeMission ? (
        <Panel title="No Active Mission">
          <p className="text-xs font-mono text-slate-300">
            Create or load a mission from Mission Management or click LOAD DEMO MISSION.
          </p>
        </Panel>
      ) : (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
          {/* Controls */}
          <Panel
            title="Inference Controls"
            subtitle="Configure CPU inference thresholds"
            rightSlot={<Eye className="h-4 w-4 text-cyan-400" aria-hidden="true" />}
          >
            <div className="space-y-4 text-sm">
              <div>
                <label
                  htmlFor="vision-quick-upload"
                  className="mb-1 block text-xs text-slate-300"
                >
                  Quick Upload (JPG, JPEG, PNG, MP4, AVI)
                </label>
                <label
                  htmlFor="vision-quick-upload"
                  className="flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed border-cyan-500/40 bg-navy-900/70 px-3 py-3 text-xs text-cyan-100 hover:bg-cyan-500/10"
                >
                  <Upload className="h-4 w-4" aria-hidden="true" />
                  <span>Select Image or Video</span>
                  <input
                    id="vision-quick-upload"
                    type="file"
                    accept=".jpg,.jpeg,.png,.mp4,.avi"
                    onChange={handleQuickUpload}
                    className="sr-only"
                  />
                </label>
              </div>

              <div>
                <label htmlFor="vision-media-select" className="mb-1 block text-xs text-slate-300">
                  Select Mission Media
                </label>
                <select
                  id="vision-media-select"
                  value={selectedFileId ?? ''}
                  onChange={(e) => setSelectedFileId(e.target.value ? Number(e.target.value) : null)}
                  className="w-full rounded-lg border border-slate-700 bg-navy-900 px-3 py-2 text-xs text-slate-100"
                >
                  {files.length === 0 && <option value="">No media uploaded</option>}
                  {files.map((f) => (
                    <option key={f.id} value={f.id}>
                      #{f.id} — {f.original_filename} ({f.file_role})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <div className="mb-1 flex justify-between text-xs">
                  <label htmlFor="vision-conf-slider" className="text-slate-300">
                    Confidence Threshold
                  </label>
                  <span className="font-mono text-cyan-300">{Math.round(confThreshold * 100)}%</span>
                </div>
                <input
                  id="vision-conf-slider"
                  type="range"
                  min={0.1}
                  max={0.85}
                  step={0.05}
                  value={confThreshold}
                  onChange={(e) => setConfThreshold(Number(e.target.value))}
                  className="w-full accent-cyan-400"
                />
              </div>

              <div>
                <div className="mb-1 flex justify-between text-xs">
                  <label htmlFor="vision-stride-slider" className="text-slate-300">
                    Video Frame Sampling Stride
                  </label>
                  <span className="font-mono text-cyan-300">Every {frameStride} frame(s)</span>
                </div>
                <input
                  id="vision-stride-slider"
                  type="range"
                  min={1}
                  max={15}
                  step={1}
                  value={frameStride}
                  onChange={(e) => setFrameStride(Number(e.target.value))}
                  className="w-full accent-cyan-400"
                />
              </div>

              <button
                type="button"
                onClick={() => void handleDetect()}
                disabled={processing || !selectedFileId}
                aria-busy={processing}
                className="flex w-full items-center justify-center gap-2 rounded-lg bg-cyan-500 px-4 py-2.5 font-mono text-xs font-bold uppercase tracking-wider text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
              >
                <Play className="h-4 w-4" aria-hidden="true" />
                {processing ? 'PROCESSING ON CPU...' : 'RUN AI OBJECT DETECTION'}
              </button>

              {result && (
                <div className="space-y-1.5 rounded-lg border border-slate-800 bg-navy-900/90 p-3 text-xs">
                  <div className="font-mono text-[11px] uppercase text-cyan-300">
                    Class Counts ({result.model_name})
                  </div>
                  {Object.keys(result.class_counts).length === 0 ? (
                    <div className="text-slate-300">No objects above threshold.</div>
                  ) : (
                    Object.entries(result.class_counts).map(([cls, cnt]) => (
                      <div key={cls} className="flex justify-between font-mono">
                        <span className="capitalize text-slate-200">{cls}</span>
                        <span className="font-bold text-cyan-300">{cnt}</span>
                      </div>
                    ))
                  )}
                </div>
              )}
            </div>
          </Panel>

          {/* Media Viewer */}
          <Panel
            title="Source & Annotated Output"
            subtitle={selectedFile ? selectedFile.original_filename : 'Select media'}
            className="lg:col-span-2"
            rightSlot={
              annotatedUrl && (
                <a
                  href={resolveMediaUrl(annotatedUrl)}
                  download
                  className="inline-flex items-center gap-1.5 rounded border border-cyan-500/40 bg-cyan-500/15 px-3 py-1 font-mono text-xs text-cyan-100 hover:bg-cyan-500/25"
                >
                  <Download className="h-3.5 w-3.5" aria-hidden="true" /> Download Annotated
                </a>
              )
            }
          >
            {!selectedFile ? (
              <div className="flex h-72 items-center justify-center text-xs font-mono text-slate-300">
                Upload or select an image/video to inspect detections.
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div>
                  <div className="mb-1.5 font-mono text-[11px] uppercase text-slate-300">
                    Original Input ({selectedFile.media_type})
                  </div>
                  {selectedFile.media_type === 'video' ? (
                    <video
                      controls
                      aria-label={`Original drone video ${selectedFile.original_filename}`}
                      src={resolveMediaUrl(selectedFile.media_url)}
                      className="max-h-72 w-full rounded-lg border border-slate-800 bg-black"
                    />
                  ) : (
                    <img
                      src={resolveMediaUrl(selectedFile.media_url)}
                      alt={`Original disaster media ${selectedFile.original_filename}`}
                      className="max-h-72 w-full rounded-lg border border-slate-800 object-contain bg-black/50"
                    />
                  )}
                </div>

                <div>
                  <div className="mb-1.5 font-mono text-[11px] uppercase text-cyan-300">
                    YOLOv8n Annotated Output
                  </div>
                  {annotatedUrl ? (
                    selectedFile.media_type === 'video' ? (
                      <video
                        controls
                        aria-label={`YOLO annotated video output for ${selectedFile.original_filename}`}
                        src={resolveMediaUrl(annotatedUrl)}
                        className="max-h-72 w-full rounded-lg border border-cyan-500/40 bg-black"
                      />
                    ) : (
                      <img
                        src={resolveMediaUrl(annotatedUrl)}
                        alt={`YOLO annotated bounding-box output for ${selectedFile.original_filename}`}
                        className="max-h-72 w-full rounded-lg border border-cyan-500/40 object-contain bg-black/50"
                      />
                    )
                  ) : (
                    <div className="flex h-64 items-center justify-center rounded-lg border border-dashed border-slate-700 text-xs font-mono text-slate-300">
                      Click RUN AI OBJECT DETECTION to generate annotated output.
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* Detection Table */}
            <div className="mt-5">
              <div className="mb-2 font-mono text-xs uppercase text-slate-300">
                Saved Detection Records ({detections.length})
              </div>
              <div className="max-h-56 overflow-auto rounded-lg border border-slate-800">
                <table aria-label="Detected objects table" className="w-full text-left text-xs">
                  <thead className="bg-navy-900 font-mono text-[11px] uppercase text-slate-300">
                    <tr>
                      <th scope="col" className="px-3 py-2">Class</th>
                      <th scope="col" className="px-3 py-2">Confidence</th>
                      <th scope="col" className="px-3 py-2">Frame</th>
                      <th scope="col" className="px-3 py-2">BBox [x1, y1, x2, y2]</th>
                      <th scope="col" className="px-3 py-2">Model</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/80">
                    {detections.slice(0, 80).map((d) => (
                      <tr key={d.id} className="hover:bg-slate-800/30">
                        <td className="px-3 py-1.5 font-semibold capitalize text-cyan-200">
                          {d.class_name}
                        </td>
                        <td className="px-3 py-1.5 font-mono">
                          {(d.confidence * 100).toFixed(1)}%
                        </td>
                        <td className="px-3 py-1.5 font-mono text-slate-300">{d.frame_index}</td>
                        <td className="px-3 py-1.5 font-mono text-slate-300">
                          [{d.bbox.map((v) => Math.round(v)).join(', ')}]
                        </td>
                        <td className="px-3 py-1.5">
                          <StatusPill status="completed" label={d.model_name} />
                        </td>
                      </tr>
                    ))}
                    {detections.length === 0 && (
                      <tr>
                        <td colSpan={5} className="px-3 py-6 text-center text-slate-300">
                          No detection records saved for this mission yet.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </Panel>
        </div>
      )}
    </div>
  );
}
