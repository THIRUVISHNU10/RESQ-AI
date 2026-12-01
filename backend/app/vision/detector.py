import threading
from abc import ABC, abstractmethod
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import cv2
import numpy as np
import torch
from ultralytics import YOLO

from app.config import settings

SUPPORTED_DISASTER_COCO_CLASSES = [
    "person",
    "car",
    "truck",
    "bus",
    "motorcycle",
    "bicycle",
    "boat",
]


@dataclass
class DetectedObject:
    class_name: str
    confidence: float
    bbox: List[float]
    frame_index: int = 0


class BaseVisionDetector(ABC):
    """Extensible detector interface allowing future disaster-specific models."""

    model_name: str = "base"
    supported_classes: List[str] = []

    @abstractmethod
    def detect_image(
        self, image_path: Path, output_path: Path, conf_threshold: float = 0.25
    ) -> Dict[str, Any]:
        pass

    @abstractmethod
    def detect_video(
        self,
        video_path: Path,
        output_path: Path,
        conf_threshold: float = 0.25,
        frame_stride: int = 5,
        progress_cb: Optional[Callable[[int, int], None]] = None,
    ) -> Dict[str, Any]:
        pass


class YOLONanoDetector(BaseVisionDetector):
    """CPU-optimized Ultralytics YOLOv8 nano detector."""

    model_name = "yolov8n.pt"
    supported_classes = SUPPORTED_DISASTER_COCO_CLASSES

    def __init__(self, weights_path: Optional[Path] = None):
        self._weights_path = weights_path or (settings.MODEL_DIR / "yolov8n.pt")
        self._model: Optional[YOLO] = None
        self._lock = threading.Lock()

    def is_loaded(self) -> bool:
        return self._model is not None or self._weights_path.exists()

    def _get_model(self) -> YOLO:
        if self._model is None:
            with self._lock:
                if self._model is None:
                    # Loads local weights or downloads yolov8n.pt once into backend/models
                    target = str(self._weights_path) if self._weights_path.exists() else "yolov8n.pt"
                    self._model = YOLO(target)
                    # Save cached copy under models/ if Ultralytics fetched it
                    if not self._weights_path.exists():
                        local_dl = Path("yolov8n.pt")
                        if local_dl.exists():
                            self._weights_path.parent.mkdir(parents=True, exist_ok=True)
                            local_dl.replace(self._weights_path)
        return self._model

    def _draw_boxes(self, frame: np.ndarray, detections: List[DetectedObject]) -> np.ndarray:
        canvas = frame.copy()
        for det in detections:
            x1, y1, x2, y2 = [int(round(v)) for v in det.bbox]
            if det.class_name == "person":
                color = (0, 216, 255)  # Cyan
            elif det.class_name in {"car", "truck", "bus", "motorcycle"}:
                color = (255, 140, 40)  # Electric blue / orange accent
            elif det.class_name == "boat":
                color = (16, 185, 129)  # Emerald
            else:
                color = (250, 204, 21)  # Amber

            cv2.rectangle(canvas, (x1, y1), (x2, y2), color, 2)
            label = f"{det.class_name} {det.confidence * 100:.0f}%"
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.52, 1)
            top_y = max(y1 - th - 8, 0)
            cv2.rectangle(canvas, (x1, top_y), (x1 + tw + 8, top_y + th + 6), color, -1)
            cv2.putText(
                canvas,
                label,
                (x1 + 4, top_y + th + 2),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.52,
                (10, 15, 25),
                1,
                cv2.LINE_AA,
            )
        return canvas

    def _run_frame(self, frame: np.ndarray, conf_threshold: float, frame_index: int) -> List[DetectedObject]:
        model = self._get_model()
        with torch.inference_mode():
            results = model.predict(
                source=frame,
                conf=conf_threshold,
                device="cpu",
                imgsz=640,
                verbose=False,
            )
        detections: List[DetectedObject] = []
        if not results:
            return detections
        res = results[0]
        names = res.names or {}
        if res.boxes is not None:
            for box in res.boxes:
                cls_id = int(box.cls[0].item())
                cls_name = str(names.get(cls_id, cls_id))
                conf = float(box.conf[0].item())
                xyxy = [float(v) for v in box.xyxy[0].tolist()]
                detections.append(
                    DetectedObject(
                        class_name=cls_name,
                        confidence=round(conf, 4),
                        bbox=[round(v, 2) for v in xyxy],
                        frame_index=frame_index,
                    )
                )
        return detections

    def detect_image(
        self, image_path: Path, output_path: Path, conf_threshold: float = 0.25
    ) -> Dict[str, Any]:
        img = cv2.imread(str(image_path))
        if img is None:
            raise ValueError(f"Unable to read image: {image_path}")

        detections = self._run_frame(img, conf_threshold, frame_index=0)
        annotated = self._draw_boxes(img, detections)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(output_path), annotated)

        counts = dict(Counter(d.class_name for d in detections))
        avg_conf = (
            round(sum(d.confidence for d in detections) / len(detections), 4)
            if detections
            else 0.0
        )

        return {
            "media_type": "image",
            "model_name": self.model_name,
            "supported_classes": self.supported_classes,
            "detections": detections,
            "class_counts": counts,
            "total_detections": len(detections),
            "average_confidence": avg_conf,
            "frames_processed": 1,
            "total_frames": 1,
            "annotated_path": str(output_path),
            "limitation_note": (
                "Standard YOLOv8n COCO weights detect supported object classes (people, vehicles, boats). "
                "It does not detect buildings, floodwater masks, or structural damage."
            ),
        }

    def detect_video(
        self,
        video_path: Path,
        output_path: Path,
        conf_threshold: float = 0.25,
        frame_stride: int = 5,
        progress_cb: Optional[Callable[[int, int], None]] = None,
    ) -> Dict[str, Any]:
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            raise ValueError(f"Unable to open video: {video_path}")

        fps = cap.get(cv2.CAP_PROP_FPS) or 15.0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or 640
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or 480
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0

        output_path.parent.mkdir(parents=True, exist_ok=True)
        # Prefer mp4v; fallback to MJPG avi if needed
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(output_path), fourcc, float(fps), (width, height))
        if not writer.isOpened():
            output_path = output_path.with_suffix(".avi")
            fourcc = cv2.VideoWriter_fourcc(*"MJPG")
            writer = cv2.VideoWriter(str(output_path), fourcc, float(fps), (width, height))

        all_detections: List[DetectedObject] = []
        last_detections: List[DetectedObject] = []
        frame_idx = 0
        sampled_frames = 0

        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                if frame_idx % max(1, frame_stride) == 0:
                    last_detections = self._run_frame(frame, conf_threshold, frame_index=frame_idx)
                    all_detections.extend(last_detections)
                    sampled_frames += 1
                    if progress_cb:
                        progress_cb(frame_idx + 1, max(total_frames, frame_idx + 1))

                annotated_frame = self._draw_boxes(frame, last_detections)
                writer.write(annotated_frame)
                frame_idx += 1
        finally:
            cap.release()
            writer.release()

        counts = dict(Counter(d.class_name for d in all_detections))
        avg_conf = (
            round(sum(d.confidence for d in all_detections) / len(all_detections), 4)
            if all_detections
            else 0.0
        )

        return {
            "media_type": "video",
            "model_name": self.model_name,
            "supported_classes": self.supported_classes,
            "detections": all_detections,
            "class_counts": counts,
            "total_detections": len(all_detections),
            "average_confidence": avg_conf,
            "frames_processed": sampled_frames,
            "total_frames": frame_idx,
            "annotated_path": str(output_path),
            "limitation_note": (
                "Video processed sequentially frame-by-frame to conserve RAM. Standard YOLOv8n COCO "
                "does not detect buildings, floodwater, or structural collapse."
            ),
        }


class DetectorRegistry:
    """Allows registering specialized disaster models without rewriting vision pipelines."""

    def __init__(self):
        self._detectors: Dict[str, BaseVisionDetector] = {
            "yolov8n": YOLONanoDetector(),
        }

    def get(self, key: str = "yolov8n") -> BaseVisionDetector:
        if key not in self._detectors:
            raise KeyError(f"Detector '{key}' not registered")
        return self._detectors[key]

    def register(self, key: str, detector: BaseVisionDetector) -> None:
        self._detectors[key] = detector


detector_registry = DetectorRegistry()
