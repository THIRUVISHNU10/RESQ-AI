# RESQ-AI — Agentic AI-Powered Disaster Intelligence & Emergency Response System

**Tagline:** *FROM DISASTER DETECTION TO INTELLIGENT RESCUE.*

Developed for the **PromptWars × TechSpark** hackathon. Built for **CPU-only inference within 16 GB RAM** on Windows 10/11 and cloud free-tier environments (Vercel + Render) with zero mandatory paid APIs.

---

## Key Capabilities

- **Dark Tactical Command Center UI:** 11 functional operational modules built with React, TypeScript, Tailwind CSS, Framer Motion, Recharts, and React-Leaflet.
- **Real Computer Vision (CPU):** Ultralytics YOLOv8 nano (`yolov8n.pt`) for image (`JPG`/`JPEG`/`PNG`) and sequential frame-sampled video (`MP4`/`AVI`) detection with bounding boxes, confidence percentages, annotated media downloads, and an extensible detector registry.
- **Before-and-After Damage Assessment:** OpenCV alignment (ORB + RANSAC Homography with spatial resize fallback), Gaussian SSIM + perceptual RGB change heatmaps, clustered region highlights, evidence lists, and concern classification (`Low`, `Moderate`, `High`, `Critical concern`).
- **Geospatial & Camera Projection Pipeline:** EXIF GPS parsing (`Pillow` + `piexif`), manual camera calibration, 3D pinhole ray-ground intersection (`pyproj` AEQD -> WGS84), explicit `unreferenced`/`approximate` tagging when metadata is missing, ground-truth positional error evaluation (`<= 10 m` target benchmark), GeoJSON & CSV export.
- **Seven Specialized Python AI Agents + Mission Commander:**
  1. `VisionAgent`
  2. `DamageAssessmentAgent`
  3. `GeoIntelligenceAgent`
  4. `RiskAnalysisAgent` (explainable 0–100 decision-support score)
  5. `RouteIntelligenceAgent` (Dijkstra/A* over OSM-derived road graphs with blocked/flooded exclusions & `PROVISIONAL` flagging)
  6. `ResourceAllocationAgent` (inventory-constrained optimization requiring human approval before dispatch)
  7. `MissionCommanderAgent` (orchestrates concurrent stages, surfaces missing data gaps, synthesizes final response plan, streams live WebSocket updates)
- **Chennai Flood Emergency Response Demo Mode:** One-click `LOAD DEMO MISSION` populating clearly marked simulated datasets (`is_demo=True`, `SIMULATION`) for end-to-end demonstrations without physical drone hardware.
- **Exportable Intelligence:** Downloadable PDF reports (`reportlab`) with embedded visuals, CSV, GeoJSON, and JSON bundles.

---

## Running Locally

### 1. Start the FastAPI Backend (`http://127.0.0.1:8000`)
```powershell
cd RESQ-AI\backend
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

### 2. Start the React + Vite Frontend (`http://127.0.0.1:5173`)
```powershell
cd RESQ-AI\frontend
npm.cmd run dev -- --host 127.0.0.1 --port 5173
```

### 3. Run Automated End-to-End Tests
```powershell
cd RESQ-AI\backend
.\.venv\Scripts\python.exe -m pytest -v tests/test_end_to_end.py
```

---

## Documentation & Checkpoints

- Architecture Specification: `docs/ARCHITECTURE.md`
- Deployment Guide (Vercel + Render): `docs/DEPLOYMENT.md`
- Road Topology Dataset: `datasets/chennai_road_network.json`

## Development Phase Checkpoints

- [x] **Phase 1:** Project architecture, folder structure, dark command center UI & 11-page navigation.
- [x] **Phase 2:** FastAPI backend, SQLite 11-table schema, Mission Management APIs & WebSockets.
- [x] **Phase 3:** YOLOv8n CPU object detection & sequential video processing.
- [x] **Phase 4:** Before-and-after OpenCV image comparison & visual damage assessment.
- [x] **Phase 5:** EXIF GPS extraction, ray-ground georeferencing, accuracy evaluator, interactive Leaflet map.
- [x] **Phase 6:** Seven specialized AI agents + Mission Commander orchestrator.
- [x] **Phase 7:** Risk prioritization, Dijkstra/A* routing, human-approved resource allocation.
- [x] **Phase 8:** PDF/CSV/GeoJSON/JSON reporting & Chennai Flood Demo Mode.
- [x] **Phase 9:** Full end-to-end `pytest` integration suite & optimization.
- [x] **Phase 10:** Vercel & Render deployment configs and documentation.
