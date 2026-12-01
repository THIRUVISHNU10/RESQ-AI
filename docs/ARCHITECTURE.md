# RESQ-AI Architecture Specification

**Tagline:** FROM DISASTER DETECTION TO INTELLIGENT RESCUE.

## 1. System Overview

RESQ-AI is an end-to-end disaster intelligence and emergency response platform built for CPU-only execution within a 16 GB RAM envelope. It unifies computer vision (YOLOv8 nano), before/after visual change comparison (OpenCV), pinhole-camera ground georeferencing (`pyproj` + `shapely` + `geopandas`), graph-based emergency routing (Dijkstra/A* over road networks), explainable multi-factor risk scoring, human-in-the-loop resource allocation, and a seven-agent orchestration pipeline.

## 2. Core Principles & Scientific Honesty

1. **Vision Capabilities:** Uses Ultralytics `yolov8n.pt` (COCO classes: `person`, `car`, `truck`, `bus`, `motorcycle`, `bicycle`, `boat`). Does **not** claim COCO YOLO detects collapsed buildings, structural failure, or flood segmentation unless a specialized model is registered in `app/vision/registry.py`.
2. **Damage Assessment:** Uses OpenCV image registration (ORB + homography when keypoint consensus succeeds, resizing fallback otherwise), SSIM + pixel delta + morphological clustering. Outputs *potential visual change* levels (`Low`, `Moderate`, `High`, `Critical concern`) with evidence, explicitly stating pixel changes alone do not confirm structural damage.
3. **Georeferencing:** Extracts EXIF GPS/camera tags and supports manual camera intrinsics/extrinsics (`lat`, `lon`, `alt`, `heading`, `pitch`, `roll`, `focal_length_mm`, `sensor_width_mm`, `K`). Projects pixel centers to ground plane (`z = -alt_agl`) via 3D rotation matrices and `pyproj` local AEQD/WGS84 transforms. Missing parameters mark detections as `unreferenced` or `approximate` with explicit uncertainty rather than fabricating coordinates. Includes a ground-truth positional error evaluator (mean/max error in metres against a 10 m target).
4. **Decision-Support Risk & Provisional Routing:** Risk scores (0–100) are transparent heuristic decision-support indices, not predictive models. Routes are marked `PROVISIONAL` when live verified road-closure feeds are absent.
5. **Human-in-the-Loop Resource Allocation:** Never exceeds available inventory and holds all generated allocation proposals in `pending_approval` until an operator approves or rejects deployment.
6. **Simulation Mode:** The "Chennai Flood Emergency Response" demonstration dataset is explicitly flagged (`is_demo=True`, `SIMULATION`) across database records, maps, API responses, and PDF reports.

## 3. Seven-Agent Pipeline

1. **VisionAgent** (`app/agents/vision_agent.py`): Runs CPU YOLOv8n inference on images and sequential frame-sampled video streams, saves annotated outputs, logs counts/confidences.
2. **DamageAssessmentAgent** (`app/agents/damage_agent.py`): Aligns before/after imagery, builds difference heatmaps and contours, scores visual impact concern.
3. **GeoIntelligenceAgent** (`app/agents/geo_agent.py`): Extracts EXIF metadata, runs camera ray-ground intersection, creates `GeospatialRecords`, exports GeoJSON/CSV.
4. **RiskAnalysisAgent** (`app/agents/risk_agent.py`): Aggregates detections, visual change severity, valid building inputs, road accessibility, hospital/shelter proximity, and inventory into 0–100 risk scores.
5. **RouteIntelligenceAgent** (`app/agents/route_agent.py`): Builds road graph, excludes blocked/flooded edges, runs Dijkstra/A* from rescue stations to priority zones, compares primary vs alternative paths.
6. **ResourceAllocationAgent** (`app/agents/resource_agent.py`): Matches priority locations against live inventory without over-allocation and emits approval-gated deployment recommendations.
7. **MissionCommanderAgent** (`app/agents/commander_agent.py`): Central orchestrator (`app/orchestration/workflow.py`) running independent early stages (Vision, Damage) concurrently where dependencies permit, feeding Geo -> Risk -> Route + Resource -> integrated response strategy, resolving missing data flags, and broadcasting live WebSocket progress updates.

## 4. Database Schema (SQLite + SQLAlchemy)

Tables in `backend/app/database/models.py`:
- `users`
- `missions`
- `uploaded_files`
- `detections`
- `geospatial_records`
- `damage_assessments`
- `risk_assessments`
- `rescue_resources`
- `resource_deployments`
- `agent_executions`
- `reports`

## 5. Development Phases

- Phase 1: Architecture, dark tactical command-center UI, 11-page navigation.
- Phase 2: FastAPI backend, SQLite schema, Mission CRUD, WebSockets.
- Phase 3: Real YOLOv8n CPU object detection + sequential video processing.
- Phase 4: Before/after OpenCV alignment & visual damage assessment.
- Phase 5: EXIF extraction, ray-ground georeferencing, accuracy evaluator, interactive Leaflet map.
- Phase 6: Seven modular AI agents + central orchestrator + live workflow graph.
- Phase 7: Explainable risk prioritization, Dijkstra/A* routing, human-approved resource allocation.
- Phase 8: PDF/CSV/GeoJSON/JSON reporting + Chennai Flood Demo Mode.
- Phase 9: End-to-end automated integration testing + optimization.
- Phase 10: Vercel + Render deployment configs & documentation.
