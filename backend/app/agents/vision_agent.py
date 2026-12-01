from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

from app.agents.base import AgentOutput, BaseAgent
from app.config import settings
from app.database.models import Detection, UploadedFile
from app.database.session import SessionLocal
from app.vision.detector import detector_registry


class VisionAgent(BaseAgent):
    agent_name = "VisionAgent"
    stage_order = 1

    def _run(self, payload: Dict[str, Any], logs: List[str]) -> AgentOutput:
        mission_id = int(payload["mission_id"])
        conf_threshold = float(payload.get("conf_threshold", settings.DEFAULT_CONF_THRESHOLD))
        frame_stride = int(payload.get("frame_stride", settings.DEFAULT_FRAME_STRIDE))

        db = SessionLocal()
        try:
            files = (
                db.query(UploadedFile)
                .filter(
                    UploadedFile.mission_id == mission_id,
                    UploadedFile.media_type.in_(["image", "video"]),
                )
                .all()
            )
            # Prioritize drone imagery/videos and after-disaster imagery for object detection
            target_files = [
                f for f in files if f.file_role in {"drone_image", "drone_video", "after"}
            ] or files

            if not target_files:
                return AgentOutput(
                    agent_name=self.agent_name,
                    stage_order=self.stage_order,
                    status="skipped",
                    input_summary={"mission_id": mission_id, "media_files": 0},
                    output_summary={"total_detections": 0},
                    findings=["No image or video files available for vision inference."],
                    evidence=["Uploaded media count for mission = 0."],
                    recommendations=["Upload drone JPG/PNG imagery or MP4/AVI video to run YOLOv8n detection."],
                    logs=logs + ["Skipped: no uploaded media files."],
                )

            detector = detector_registry.get("yolov8n")
            total_counts: Counter = Counter()
            processed_ids: List[int] = []
            errors: List[str] = []
            confidences: List[float] = []

            for f in target_files:
                src = Path(f.file_path)
                if not src.exists():
                    errors.append(f"Missing media file on disk: {f.original_filename}")
                    continue
                logs.append(f"Running {detector.model_name} (CPU) on {f.original_filename} ({f.media_type}).")

                # Clear prior detections for this file to keep re-runs idempotent
                db.query(Detection).filter(Detection.file_id == f.id).delete()

                out_dir = settings.OUTPUT_DIR / f"mission_{mission_id}" / "vision"
                if f.media_type == "video":
                    out_path = out_dir / f"annotated_{Path(f.stored_filename).stem}.mp4"
                    res = detector.detect_video(
                        src, out_path, conf_threshold=conf_threshold, frame_stride=frame_stride
                    )
                    f.frame_count = res["frames_processed"]
                else:
                    out_path = out_dir / f"annotated_{Path(f.stored_filename).stem}.jpg"
                    res = detector.detect_image(src, out_path, conf_threshold=conf_threshold)
                    f.frame_count = 1

                f.annotated_path = res["annotated_path"]
                f.processed = True

                for det in res["detections"]:
                    db.add(
                        Detection(
                            mission_id=mission_id,
                            file_id=f.id,
                            class_name=det.class_name,
                            confidence=det.confidence,
                            bbox_x1=det.bbox[0],
                            bbox_y1=det.bbox[1],
                            bbox_x2=det.bbox[2],
                            bbox_y2=det.bbox[3],
                            frame_index=det.frame_index,
                            model_name=detector.model_name,
                        )
                    )
                    total_counts[det.class_name] += 1
                    confidences.append(det.confidence)
                processed_ids.append(f.id)

            db.commit()

            people_count = total_counts.get("person", 0)
            vehicle_count = sum(
                total_counts.get(k, 0) for k in ("car", "truck", "bus", "motorcycle")
            )
            boat_count = total_counts.get("boat", 0)
            avg_conf = round(sum(confidences) / len(confidences), 3) if confidences else 0.0

            findings = [
                f"Analyzed {len(processed_ids)} media asset(s) using CPU {detector.model_name}.",
                f"Detected {people_count} person(s), {vehicle_count} vehicle(s), {boat_count} boat(s) across {sum(total_counts.values())} total bounding boxes.",
            ]
            evidence = [
                f"Class distribution: {dict(total_counts) if total_counts else 'None above threshold'}.",
                f"Mean detection confidence: {avg_conf * 100:.1f}% at threshold {conf_threshold:.2f}.",
                "Scope note: standard COCO YOLOv8n does not detect collapsed buildings or floodwater masks.",
            ]
            recs = []
            if people_count > 0:
                recs.append(f"Forward {people_count} person detection(s) to GeoIntelligenceAgent and RiskAnalysisAgent.")
            else:
                recs.append("No people detected above confidence threshold; verify imagery coverage or lower threshold.")

            return AgentOutput(
                agent_name=self.agent_name,
                stage_order=self.stage_order,
                status="completed",
                input_summary={
                    "mission_id": mission_id,
                    "files_count": len(target_files),
                    "conf_threshold": conf_threshold,
                    "frame_stride": frame_stride,
                },
                output_summary={
                    "processed_file_ids": processed_ids,
                    "class_counts": dict(total_counts),
                    "total_detections": sum(total_counts.values()),
                    "average_confidence": avg_conf,
                },
                findings=findings,
                evidence=evidence,
                errors=errors,
                recommendations=recs,
                logs=logs,
            )
        finally:
            db.close()
