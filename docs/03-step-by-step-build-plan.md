# 03 — Step-by-Step Build Plan, Architecture & Risk Guide

This document outlines the **Detailed Approach Format**, **High-Level Plan**, **Low-Level Plan**, and **Things to Worry About** for building the AI Squat Analysis Application within the **4–6 hour time box**.

---

## Part 1: Detailed Approach Format (4–6 Hour Execution Roadmap)

Follow this strict phased approach so you always have a working end-to-end slice before adding polish:

| Phase | Time Budget | Goal | Concrete Output |
|-------|-------------|------|-----------------|
| **Phase 0: Setup & Decisions** | 20 min | Lock stack, acquire common sample video + 1 difficult video, scaffold repo | Project initialized, sample videos downloaded locally |
| **Phase 1: Document-Derived Skill** | 35 min | Create the standalone, inspectable agent skill file with exact page citations & side-view matrix | `skills/squat_standards.md` (or `.yaml`) |
| **Phase 2: Video Ingestion & Pose/Bar Tracking** | 90 min | Extract frames, run pose estimation + barbell tracking, compute angles/paths + confidence scores, render annotated video/overlay | Working backend pipeline returning `analysis_trace.json` + annotated MP4/overlay data |
| **Phase 3: Skill-Driven AI Assessment Agent** | 60 min | Feed `analysis_trace.json` + `squat_standards.md` to an LLM agent to produce structured per-rep findings with citations & uncertainty | Structured JSON findings matching all 4 required fields per finding |
| **Phase 4: Consumer Web UI** | 75 min | Upload flow (formats/limits/progress), synchronized video player + overlay/annotated playback, rep-by-rep findings & summary | Coherent end-to-end web app running on newly uploaded video |
| **Phase 5: Verification, Edge Cases & Docs** | 40 min | Test on common sample + difficult video, verify landmark/bar accuracy, test a live skill edit, write build note & AI usage log | Verified evidence, `BUILD_NOTE.md`, `README.md` |
| **Total** | **~5h 20m** | Fits comfortably inside the 4–6h window with buffer | Complete, defensible submission |

---

## Part 2: High-Level Plan (System Architecture)

### Recommended Stack (Fastest Reliable Path in 4–6 Hours)
- **Frontend**: **Next.js (React + TypeScript)** or **React (Vite) + Tailwind CSS**
  - Clean upload dropzone with explicit recording guidelines, format/duration limits, and progress/status states.
  - HTML5 `<video>` player with either server-rendered annotated MP4 **or** synchronized `<canvas>` overlay (canvas overlay allows toggling observed vs. estimated points, bar path trail, and clicking a finding timestamp to jump straight to that frame!).
- **Backend / Analysis Worker**: **Python (FastAPI)**
  - Best-in-class computer vision ecosystem for the 4–6 hour time box.
  - **Pose Estimation**: **MediaPipe Pose Landmarker** (tracks hip, knee, ankle, shoulder, ear/nose for head tilt, heel/foot index for midfoot estimation) — fast, local, zero per-frame API cost, gives per-landmark `visibility` / `presence` confidence scores!
  - **Barbell Tracking**: OpenCV / optical flow / plate-circle detection (HoughCircles or color/template tracking initialized on frame 1 or lightweight YOLO/barbell-end detector) + confidence/occlusion flags. *(Critical: see "Things to Worry About" below on barbell tracking!)*
  - **Video Annotation**: OpenCV (`cv2`) to draw skeleton, observed vs. estimated markers, bar path polyline, and rep/bottom indicators, OR export frame-by-frame JSON for synchronized `<canvas>` overlay (or both).
- **Embedded Skill Agent**: **LLM API (e.g., Gemini / OpenAI / Anthropic)** reading the external `squat_standards.md` skill file at runtime.
  - Because the skill file is loaded dynamically from disk at request time, **editing a rule in `squat_standards.md` immediately changes the next analysis without rewriting or restarting application logic** (directly satisfies the 15-minute live review test!).

### High-Level Data Flow
```text
[User Uploads Side-View Video]
        │
        ▼
[1. Validation & Upload Status] (format, duration, resolution check)
        │
        ▼
[2. CV & Biomechanics Pipeline (Python)]
   ├─ Frame extraction & FPS normalization
   ├─ Pose Landmarker (hips, knees, ankles, torso, head, feet) + visibility scores
   ├─ Barbell Tracker (bar end/plate center) + tracking confidence / occlusion flags
   ├─ Rep Segmentation (descent -> bottom position -> ascent)
   └─ Measurements (hip-vs-patella depth delta, back angle, bar-over-midfoot offset, horizontal bar drift)
        │
        ▼
[3. Movement Evidence Payload (JSON)] + [Annotated Video / Overlay Track]
        │
        ▼
[4. Skill-Grounded Assessment Agent] ◄── Loads external `squat_standards.md`
   └─ Evaluates each rep against assessable criteria + marks unassessable/occluded criteria
        │
        ▼
[5. Consumer UI]
   ├─ Overall Summary + Recording/Tracking Quality Banner
   ├─ Playable Annotated Video / Synced Canvas (click finding -> seek to timestamp)
   └─ Rep-by-Rep Structured Findings (Criterion + Source Page + Result + Measurement + Feedback + Uncertainty)
```

---

## Part 3: Low-Level Plan (Modules & Contracts)

### Module 1: `skills/squat_standards.md` (The Agent Skill)
- Plain-text Markdown + structured rule blocks.
- Contains:
  - Role & strict grounding instructions ("Never invent numeric thresholds not in the document; use `cannot assess` when occluded or outside side-view visibility").
  - All criteria mapped from `02-reference-skill-extraction.md` with `[Ref p. X / PDF p. Y]`.
  - Side-view assessability rules.
  - Required output schema.

### Module 2: `backend/cv_pipeline.py` (Movement Extraction)
- **Input**: Video file path (`.mp4`, `.mov`, `.webm`).
- **Step 2.1 — Metadata & Guardrails**: Check duration (e.g., max 60s), FPS, resolution, and whether a person is consistently detected.
- **Step 2.2 — Landmark Extraction**:
  - Extract side-facing landmarks (auto-detect whether lifter faces left or right based on shoulder/hip/foot orientation).
  - Track: `shoulder`, `hip` (greater trochanter / shorts crease proxy — **label as estimated hip joint**, not exact shorts-crease!), `knee` (patella proxy), `ankle`, `heel`, `foot_index` (toe), `ear`/`nose` (for head/gaze tilt).
  - Compute `midfoot_x = (heel_x + foot_index_x) / 2`.
  - Record `visibility` score per landmark per frame. If `visibility < 0.5`, mark landmark as `occluded` / `low_confidence`.
- **Step 2.3 — Barbell Tracking**:
  - Track the barbell sleeve/plate center in 2D `(x, y)` per frame.
  - Smooth minor jitter (e.g., Savitzky-Golay or moving average), but **preserve raw vs. smoothed/estimated** distinction.
  - If barbell is lost (e.g., behind rack upright or out of frame), flag `bar_tracking_status: "occluded" | "lost"`.
- **Step 2.4 — Rep Detection & Bottom Position**:
  - Use smoothed `hip_y` (and `bar_y`) to detect descent, local minimum (bottom position = max `y` in image coordinates), and ascent back to standing.
  - Record `start_ts`, `bottom_ts`, `end_ts` for each rep.
- **Step 2.5 — Biomechanical Measurements per Rep**:
  - Depth: `hip_y - knee_y` at bottom (normalized by femur length or pixel ratio, clearly labeled as `observed_landmark_delta` with camera-angle caveat).
  - Back angle: angle of `(hip -> shoulder)` vector relative to horizontal floor at bottom and during ascent.
  - Bar path: total horizontal drift (`max(bar_x) - min(bar_x)` relative to bar diameter/torso scale) and offset from `midfoot_x`.
  - Hip drive check: compare rate of `hip_y` rise vs `shoulder_y` rise in first 30% of ascent (detects chest-first rise or hips shooting up without bar).

### Module 3: `backend/skill_agent.py` (Assessment Engine)
- Reads `skills/squat_standards.md` dynamically on each run.
- Sends the compact `movement_evidence.json` (summary stats + key-frame measurements + confidence/occlusion flags, NOT raw 1,800-frame dumps) to the LLM with structured JSON output (`response_format`).
- Enforces schema per finding:
  ```json
  {
    "rep_number": 1,
    "criterion": "Squat Depth (Below Parallel)",
    "source_citation": "Ref p. 2 (Figure 2-1), Ref p. 15",
    "result": "meets standard | does not meet standard | cannot assess",
    "timestamp_sec": 4.2,
    "frame_index": 126,
    "observed_measurement": "Hip landmark 18px above knee landmark (estimated hip crease above patella)",
    "explanation": "...",
    "actionable_feedback": "...",
    "uncertainty": "Side-view pose hip landmark estimates greater trochanter rather than exact shorts crease; dark shorts reduce contrast."
  }
  ```

### Module 4: `frontend/` (Consumer Experience)
- **Upload View**: Drag-and-drop video, supported formats (`.mp4`, `.mov`, `.webm`), max size/duration (e.g., 50 MB / 60s), recording checklist ("Side-view, full body + feet visible, 1–5 reps, good lighting").
- **Processing View**: Step-by-step progress (`Uploading -> Extracting Landmarks & Bar Path -> Identifying Reps -> Assessing Against Standards -> Ready`), plus clear error messages if invalid/corrupted/no lifter detected.
- **Results View**:
  - Top **Overall Summary** + **Tracking Quality / Limitations** card.
  - **Interactive Video Player** with synchronized overlays (toggleable: Skeleton, Bar Path, Midfoot Plumb Line, Observed vs. Estimated legend).
  - **Rep Tabs** (`Rep 1`, `Rep 2`, ...) showing structured findings with color-coded badges (`Meets Standard`, `Does Not Meet Standard`, `Cannot Assess`), clickable timestamps that seek the video, source page citations, and actionable cues.

---

## Part 4: Things to Worry About (Critical Risks & Pitfalls)

1. **Barbell Tracking Failure (Biggest CV Risk!)**
   - *Problem*: Weight plates are often black on a dark gym background, or pass behind a black power-rack upright, causing naive trackers to jump to a plate on the rack or lose the bar.
   - *Mitigation*: Track the **barbell end/sleeve** (often metallic/bright circle inside the plate) or use a hybrid approach (e.g., user-optional click-to-seed bar center on frame 1 as fallback, or circular plate/sleeve detector constrained near the shoulder/upper-back region) AND **explicitly mark occluded frames as uncertain/estimated** rather than drawing a fake straight line.
2. **Observed Points vs. Estimates (Explicit Requirement!)**
   - *Problem*: MediaPipe's `hip` landmark is a skeletal estimate—it is NOT the exact "apex in the crease of the shorts" from Figure 2-1, and `midfoot` is estimated from ankle/heel/toe.
   - *Mitigation*: Visually distinguish them in the overlay (e.g., solid circles for observed/high-confidence landmarks, dashed/hollow markers for estimated points like midfoot or interpolated bar positions) and state this in the uncertainty field.
3. **Inventing Rules Not in the PDF (Instant Evaluation Penalty)**
   - *Problem*: LLMs love to give generic squat advice ("brace your core with a belt", "keep knees behind toes", "back angle must be 45° ± 5°").
   - *Mitigation*: Explicitly forbid generic advice in `squat_standards.md` and verify every single finding in your test runs against the exact page citations. Note: The document actually says knees *are* *"just a little forward of the toes"* (Ref p. 22), NOT "never pass toes"!
4. **Live Review Rule-Change Test**
   - *Problem*: During the 15-minute demo, the reviewer may say "Change a rule in the skill and re-run." If your rules are hardcoded in Python `if/else` statements, you will fail this test.
   - *Mitigation*: Keep threshold-free qualitative/biomechanical measurements in Python, and let the external `squat_standards.md` skill file drive the interpretation and pass/fail criteria at runtime.
5. **Browser Video Codec Compatibility**
   - *Problem*: OpenCV's `cv2.VideoWriter` with `mp4v` often produces MP4s that Chrome/Safari won't play inline!
   - *Mitigation*: Either re-encode with `ffmpeg -vcodec libx264 -pix_fmt yuv420p` OR (even better) render the original uploaded video in HTML5 `<video>` and draw synchronized annotations on a transparent `<canvas>` overlaid on top using `requestAnimationFrame`! Canvas overlay also lets users toggle layers and never breaks video playback.
6. **Common Sample Video Access**
   - *Problem*: The PDF has a hyperlink `"View squat video on YouTube"` on page 1, which may require downloading via `yt-dlp` or checking the raw PDF annotation link.
   - *Mitigation*: Extract the exact URL from the PDF (or check if accessible). If blocked/unavailable, document it clearly and use a verified side-view barbell squat substitute as instructed on page 3.
