# 04 — Setup Instructions & Build Note

## 1. Local Setup Instructions

### Prerequisites
- Python 3.11+ (tested on Python 3.14.6)
- Node.js 20+ (tested on Node v24.18.0)
- A Google Gemini API key (`GEMINI_API_KEY`) for LLM-driven skill reasoning (optional: if omitted, the backend transparently runs a deterministic rule-grounded fallback and discloses it in the UI).

### Backend (FastAPI + MediaPipe + OpenCV)
```powershell
cd c:\Github-Projects\ai-squat-analysis\backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# Edit .env and set GEMINI_API_KEY=...
uvicorn main:app --reload --port 8000
```

### Frontend (Next.js)
```powershell
cd c:\Github-Projects\ai-squat-analysis\frontend
npm install
npm run dev
```
Open `http://localhost:3000` in your browser.

### Environment Variables (`backend/.env`)
- `GEMINI_API_KEY`: Google Gemini API key (never commit real values)
- `GEMINI_MODEL`: Defaults to `gemini-3.1-flash-lite`
- `SKILL_PATH`: Path to the external skill file (defaults to `../skills/squat_standards.md`)
- `MAX_VIDEO_SECONDS`: Max video duration in seconds (default `60`)
- `MAX_UPLOAD_MB`: Max upload size in MB (default `50`)

---

## 2. Architecture & Trade-Offs

- **External Inspectable Skill (`skills/squat_standards.md`)**: Loaded from disk on every `/analyze` and `/skill` request. Updating a rule in `squat_standards.md` immediately changes the assessment without restarting or rewriting Python/TS code.
- **CV Pipeline (`backend/cv_pipeline.py`)**:
  - Uses MediaPipe `PoseLandmarker` (`pose_landmarker_full.task`) in `VIDEO` mode for local, zero-API-cost pose tracking with per-landmark visibility scores.
  - Uses `cv2.HoughCircles` near the shoulder + `cv2.calcOpticalFlowPyrLK` for barbell sleeve/plate tracking, with sanity bounds and explicit `observed` vs. `estimated` vs. `occluded` provenance.
- **Synchronized `<video>` + `<canvas>` Overlay (`AnnotatedVideoPlayer.tsx`)**:
  - Avoids browser MP4 codec incompatibilities (`mp4v` vs `libx264`) and lets users toggle skeleton/bar-path/midfoot layers and click any finding timestamp to jump to that frame.
- **Approximate Per-Video Cost**:
  - Pose & barbell CV runs 100% locally (`$0.00`).
  - `gemini-2.5-flash` receives only the compact `MovementEvidence` summary (metadata + rep metrics) + `squat_standards.md` (~3K input tokens + ~1K output tokens), costing **< $0.001 per video**.

---

## 3. Known Limitations
1. **2D Side-View Scope**: Stance width, 30° toe-out angle, knees-out tracking, grip width/symmetry, and Valsalva breathing cannot be observed from a single side-view camera and are explicitly marked `cannot assess`.
2. **Hip Crease Proxy**: Pose models estimate the hip joint center (greater trochanter) rather than the exact "apex in the crease of the shorts" (Ref p. 2, Figure 2-1); baggy shorts or oblique camera angles introduce uncertainty.
3. **Barbell Occlusion**: Dark plates against dark backgrounds or rack uprights can cause optical flow to lose lock, falling back to an explicitly labeled `estimated` shoulder-region proxy.
4. **Common Sample URL**: The hiring assignment PDF contains a `"View squat video on YouTube"` hyperlink whose URL was not exposed in inline PDF text; test with your local/downloaded common sample video and at least one difficult/unsuitable recording.
