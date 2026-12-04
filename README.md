# AI Barbell Squat Analysis Application

A consumer-facing biomechanics coaching application that analyzes side-view barbell squat videos, overlays tracked body landmarks and barbell paths on a synchronized video player, and produces structured, citation-grounded repetition feedback using an external, inspectable AI agent skill.

---

## Key Features

- **Inspectable, Document-Derived Agent Skill (`skills/squat_standards.md`)**:
  - Encodes the 35-page barbell squat reference standard (`Document_for_skill.pdf`, Reference pp. 1–35 / combined PDF pp. 4–38) with exact page and figure citations.
  - Dynamically loaded from disk on every request—editing a rule in `skills/squat_standards.md` immediately updates assessments without modifying application code.
  - Explicitly distinguishes **side-view assessable** criteria from **unassessable** criteria (stance width, 30° toe-out, lateral knee tracking, grip symmetry, and breathing).
- **Computer Vision & Biomechanics Pipeline (`backend/cv_pipeline.py`)**:
  - **Pose Tracking**: Local MediaPipe `PoseLandmarker` (`VIDEO` mode) tracking ear, shoulder, hip, knee, ankle, heel, and toe landmarks with per-frame visibility scores.
  - **Barbell Path Tracking**: `cv2.HoughCircles` initialization near the shoulder combined with Lucas-Kanade optical flow (`cv2.calcOpticalFlowPyrLK`) and sanity bounds.
  - **Honest Uncertainty & Provenance**: Explicitly distinguishes `observed`, `estimated` (e.g., midfoot midpoint and proxy markers), and `occluded` points. Low-confidence or unobservable criteria return `cannot assess` rather than inventing precision.
  - **Multi-Repetition Segmentation**: Detects descent, bottom position, turnaround/pause duration, back angle, depth relative to the knee landmark, and bar drift across multiple reps.
- **Flexible AI Assessment Engine (`backend/skill_agent.py`)**:
  - **Free Local LLM**: Built-in support for **Ollama** (`llama3.1:8b`, `$0`, no API key required).
  - **Free Cloud Tier**: Supports **Google Gemini** (`gemini-3.1-flash-lite` via Google AI Studio free tier).
  - **Deterministic Fallback**: Automatically falls back to a rule-grounded assessment if no LLM provider is configured, disclosing fallback status in the UI.
- **Interactive Consumer Web UI (`frontend/`)**:
  - Video upload with format/size/duration guardrails, real-time upload progress, and clear error states.
  - Synchronized HTML5 `<video>` + `<canvas>` overlay with layer toggles (`Skeleton & Landmarks`, `Barbell Path`, `Midfoot Plumb Line`) and solid vs. dashed visual distinction for `observed` vs. `estimated`/`occluded` markers.
  - Rep-by-rep structured findings with clickable timestamps that jump directly to the supporting frame, source page citations, actionable coaching cues, and uncertainty disclosures.
  - **Inspect Agent Skill** modal to view the live skill rules directly from the browser.

---

## Repository Structure

```text
ai-squat-analysis/
├── README.md
├── .gitignore
├── skills/
│   └── squat_standards.md                     # Standalone, inspectable agent skill (Ref pp. 1–35)
├── backend/
│   ├── main.py                                # FastAPI server (/health, /skill, /analyze)
│   ├── cv_pipeline.py                         # MediaPipe Pose + OpenCV barbell tracker + rep segmentation
│   ├── skill_agent.py                         # Dynamic skill loader + Ollama / Gemini / fallback agent
│   ├── models.py                              # Pydantic schemas for movement evidence & findings
│   ├── requirements.txt                       # Python dependencies
│   ├── .env.example                           # Environment variable template (no secrets)
│   └── tests/
│       └── test_all_features.py               # 7-feature unit test suite
├── frontend/
│   ├── package.json
│   └── src/
│       ├── app/page.tsx                       # Consumer upload, progress, findings & skill modal UI
│       ├── components/AnnotatedVideoPlayer.tsx# Synchronized video + interactive canvas overlay
│       └── types/analysis.ts                  # TypeScript API contracts
├── docs/
│   ├── 01-assignment-requirements.md          # Extracted assignment spec & evaluation rubric
│   ├── 02-reference-skill-extraction.md       # Reference standard extraction & assessability matrix
│   ├── 03-step-by-step-build-plan.md          # High/low-level architecture & risk checklist
│   ├── 04-build-note-and-setup.md             # Setup, cost/latency trade-offs & known limitations
│   └── 05-antigravity-prompts-and-improvements.md # Free LLM guide, IDE prompts & roadmap
└── test-results/
    ├── unit-test-report.md                    # Summary of verified unit tests & frontend build
    └── raw-unittest-output.txt                # Raw unittest execution log
```

---

## Quick Start (Local Setup)

### Prerequisites
- **Python 3.11+** (verified on Python 3.14.6)
- **Node.js 20+** (verified on Node v24.18.0)
- **LLM Option** (choose one):
  - **Ollama (Free, Local, No Key)**: Install [Ollama](https://ollama.com) and run `ollama pull llama3.1:8b`
  - **Google Gemini (Free Tier Key)**: Get a key from [Google AI Studio](https://aistudio.google.com)
  - **No Setup**: Runs with the built-in deterministic rule-grounded fallback (disclosed in UI)

### 1. Start the Backend (FastAPI)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# Optional: edit .env to set GEMINI_API_KEY or LLM_PROVIDER=ollama
uvicorn main:app --reload --port 8000
```
Verify the backend is running at `http://localhost:8000/health`.

### 2. Start the Frontend (Next.js)
In a second terminal:
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:3000` in your browser.

---

## Environment Variables (`backend/.env`)

| Variable | Description | Default |
|----------|-------------|---------|
| `LLM_PROVIDER` | `auto`, `ollama`, or `gemini` | `auto` |
| `GEMINI_API_KEY` | Google AI Studio API key (optional) | — |
| `GEMINI_MODEL` | Gemini model ID | `gemini-3.1-flash-lite` |
| `OLLAMA_BASE_URL` | Local Ollama server URL | `http://localhost:11434` |
| `OLLAMA_MODEL` | Local Ollama model name | `llama3.1:8b` |
| `OLLAMA_TIMEOUT_SEC` | Maximum local-model response time before safe fallback | `20` |
| `SKILL_PATH` | Path to external skill Markdown file | `../skills/squat_standards.md` |
| `MAX_VIDEO_SECONDS` | Maximum accepted video duration | `60` |
| `MAX_UPLOAD_MB` | Maximum upload file size (MB) | `50` |

---

## Verification & Tests

For the interview-facing architecture, verification evidence, known limitations, and
candidate-supplied submission fields, see [SUBMISSION_NOTE.md](SUBMISSION_NOTE.md).

Run the backend unit test suite:
```powershell
backend\.venv\Scripts\python.exe -m unittest backend\tests\test_all_features.py -v
```

Build the frontend for production:
```powershell
npm --prefix frontend run build
```

Latest verified results (7/7 unit tests passing, 0 frontend build errors) are recorded in [test-results/unit-test-report.md](test-results/unit-test-report.md).

---

## Known Limitations

- **2D Side-View Scope**: Criteria requiring front/rear views or non-visual observation (stance width, 30° toe-out, lateral knee tracking, grip width/symmetry, and Valsalva breathing) are explicitly marked `cannot assess`.
- **Anatomical Landmarks**: Pose estimation approximates the hip joint center rather than the exact shorts-crease landmark (`Ref p. 2, Figure 2-1`); baggy clothing or oblique angles add uncertainty.
- **Barbell Occlusion**: Dark plates against dark backgrounds or rack uprights can interrupt optical flow tracking; affected frames fall back to an explicitly labeled `estimated` shoulder-region proxy.
