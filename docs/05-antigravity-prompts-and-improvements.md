# 05 — Free LLM Alternatives, Antigravity IDE Prompts & Suggested Improvements

---

## 1. Free Alternatives to a Paid LLM API

You do **not** need a paid API key to run the embedded AI skill agent:

1. **Option A: Ollama (100% Free, 100% Local, No API Key Needed — Already Wired!)**
   - Install Ollama from [ollama.com](https://ollama.com) and pull a lightweight model:
     ```powershell
     ollama pull llama3.1:8b
     ```
   - In `backend/.env`, set:
     ```env
     LLM_PROVIDER=ollama
     OLLAMA_BASE_URL=http://localhost:11434
     OLLAMA_MODEL=llama3.1:8b
     ```
   - `backend/skill_agent.py` automatically calls `http://localhost:11434/api/chat` with the full `skills/squat_standards.md` and `SkillAssessment` JSON schema!

2. **Option B: Google AI Studio Free Tier (No Credit Card Required)**
   - Visit [aistudio.google.com](https://aistudio.google.com) -> **Get API Key** -> create a free key for `gemini-2.5-flash`.
   - Set `GEMINI_API_KEY=...` in `backend/.env`.

3. **Option C: Built-in Deterministic Rule-Grounded Fallback (Zero Setup)**
   - If neither `GEMINI_API_KEY` nor Ollama is running, `skill_agent.py` automatically runs `_deterministic_fallback_assessment()` grounded in `skills/squat_standards.md` and transparently discloses `used_fallback: true` in the UI.

---

## 2. Antigravity IDE Prompts to Run & Test Each Feature

Paste any of these prompts directly into Antigravity IDE:

### Prompt 1 — Run the Full App Locally (Backend + Frontend)
> Start the FastAPI backend in `backend/` using `.venv\Scripts\uvicorn.exe main:app --reload --port 8000` and start the Next.js frontend in `frontend/` using `npm run dev`. Verify `/health` returns `skill_loaded: true` and tell me the local URL to open.

### Prompt 2 — Run All Unit Tests & Update Results
> Run `backend\.venv\Scripts\python.exe -m unittest backend\tests\test_all_features.py -v` and `npm --prefix frontend run build`, then update `test-results/unit-test-report.md` with the pass/fail status of every feature.

### Prompt 3 — Test a Real Squat Video + Difficult Video (Evidence Gathering)
> Run `backend/cv_pipeline.py` and `backend/skill_agent.py` on my sample squat video at `<PATH_TO_VIDEO.mp4>` and on a difficult/occluded video at `<PATH_TO_BAD_VIDEO.mp4>`. Save the JSON outputs and summarize what landmarks, bar path drift, depth, and uncertainty warnings were produced.

### Prompt 4 — Test Live Skill Modification (15-Minute Review Simulation)
> Edit one rule in `skills/squat_standards.md` (for example, add a note under Rule 1 or bump the skill version), re-run the analysis on the same video without changing any Python or TypeScript code, and show how the output changes.

---

## 3. Suggested Improvements (Ranked by Impact)

1. **Click-to-Seed Barbell Location in UI (High Impact, ~20 min)**
   - *Why*: In dark gyms or behind rack uprights, `cv2.HoughCircles` can occasionally miss the plate center. Allowing the user to optionally click the barbell end on frame 0 (`bar_seed_x`, `bar_seed_y` is already supported by `POST /analyze`!) guarantees a 100% locked bar path on tricky videos.
2. **Downloadable Annotated MP4 Export (Medium Impact, ~30 min)**
   - *Why*: You already have the interactive `<canvas>` overlay in the browser. Adding an optional "Export Annotated MP4" button using OpenCV + `ffmpeg -vcodec libx264` makes sharing evidence in your submission even easier.
3. **Interactive Depth & Bar-Path Mini-Charts (Medium Impact, ~25 min)**
   - *Why*: Plotting a small SVG/chart of **Hip Y vs. Knee Y** (showing the parallel crossing) and **Bar X vs. Midfoot X** over time lets non-technical users immediately see *why* a rep passed or failed.
4. **Add Real Video Integration Tests (High Impact for Submission, ~15 min)**
   - *Why*: Once you download the common sample video and 1 difficult/unsuitable recording, save their verified outputs in `test-results/` so you have concrete evidence ready for the submission checklist.
