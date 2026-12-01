# RESQ-AI Deployment & Operations Guide

## 1. Local Execution (Windows 10/11, 16 GB RAM, CPU-Only)

### Backend (FastAPI + SQLite + CPU YOLOv8n)
```powershell
cd RESQ-AI\backend
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```
- API Docs (Swagger UI): `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/health`

### Frontend (React + Vite + Tailwind + Leaflet)
```powershell
cd RESQ-AI\frontend
npm.cmd run dev -- --host 127.0.0.1 --port 5173
```
- Command Center UI: `http://127.0.0.1:5173`

### Automated Test Suite
```powershell
cd RESQ-AI\backend
.\.venv\Scripts\python.exe -m pytest -v tests/test_end_to_end.py
```

---

## 2. Cloud Deployment (Vercel + Render Free-Tier Architecture)

### Frontend on Vercel
1. Connect Git repository and set Root Directory to `frontend`.
2. Build Command: `npm run build`
3. Output Directory: `dist`
4. Environment Variables:
   - `VITE_API_BASE_URL=https://your-resq-backend.onrender.com`
   - `VITE_WS_BASE_URL=wss://your-resq-backend.onrender.com`
5. `frontend/vercel.json` handles SPA client-side routing rewrites cleanly.

### Backend on Render
1. Use `backend/render.yaml` or create a Python Web Service with Root Directory `backend`.
2. Build Command: `pip install -r requirements.txt`
3. Start Command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
4. Environment Variables:
   - `PYTHON_VERSION=3.12.7`
   - `CORS_ORIGINS=https://your-frontend.vercel.app`
   - `DATABASE_URL` — On ephemeral free plans without a persistent disk, local SQLite & local uploads reset on container restart. Attach a Render Persistent Disk mounted at `/var/data` (or configure an external PostgreSQL database + object storage) for production persistence.
5. **Model Loading Strategy:** `YOLONanoDetector` uses lazy thread-safe loading on first inference (`device="cpu"`) so `/api/health` responds quickly within Render's startup window and stays under RAM limits.
