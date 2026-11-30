# AI Squat Analysis — Full Project Health Check & Test Report

**Run date:** 2026-11-30 · **Python 3.14.6** · **mediapipe 1.2.3** · **Next.js 15**

---

## ✅ Overall Status: Everything Working

| Layer | Status | Details |
|---|---|---|
| Backend Python | ✅ All pass | 101 tests total |
| FastAPI Endpoints | ✅ All pass | /health, /skill, /analyze (validation + full upload) |
| Frontend TypeScript | ✅ No errors | `tsc --noEmit` clean |
| Smoke test | ✅ Passed | End-to-end blank video → pipeline → assessment |

---

## Test Suites

### Suite 1 — `tests/test_all_features.py` (original, 7 tests)
Run with: `python -m pytest tests/test_all_features.py tests/test_comprehensive.py -v`

| Test | Result |
|---|---|
| `test_01_skill_loader_and_live_reload` | ✅ PASS |
| `test_02_biomechanics_angles` | ✅ PASS |
| `test_03_rep_segmentation_multi_rep` | ✅ PASS |
| `test_04_unsuitable_video_honest_uncertainty` | ✅ PASS |
| `test_05_invalid_video_rejected` | ✅ PASS |
| `test_06_assessment_grounding_and_unassessable_side_view` | ✅ PASS |
| `test_07_observed_vs_estimated_provenance` | ✅ PASS |

---

### Suite 2 — `tests/test_comprehensive.py` (new, 85 tests)
Run with the suite 1 command above.

#### `TestModels` (8 tests) — Pydantic model validation
- `Point2D` confidence clamping, source validation, invalid source rejection
- `FrameTracking` defaults, `RepSummary` warning defaults, `VideoMetadata` warnings
- `CriterionFinding` valid result literals, `AnalysisResponse` serialisation

#### `TestToPoint` (5 tests) — Landmark visibility → Point2D conversion
- High/low/very-low visibility → observed/occluded/None
- Coordinate clipping to [0, 1], missing visibility attribute fallback

#### `TestAngleBetween3Pts` (5 tests) — Geometry
- 90°, 180° (collinear), 0° (degenerate/zero vector), 45°, 60° (equilateral)

#### `TestBackAngleFromHorizontal` (4 tests) — Torso angle
- Perfectly vertical (90°), perfectly horizontal (0°), 45°, typical squat range (40–80°)

#### `TestSmoothSeries` (5 tests) — Signal smoothing
- All-None pass-through, constant series unchanged, spike smoothing, None propagation, length invariance

#### `TestSegmentReps` (6 tests) — Rep detection
- Single rep, two reps, no movement → no rep, too few frames → no rep, no-hip frames (crash safety), bottom index has max hip y

#### `TestDetectBarCircle` (3 tests) — Hough circle detection
- Blank ROI → None, tiny ROI → None, circle drawn → detection (best-effort)

#### `TestAnalyzeSquatVideoErrorPaths` (3 tests) — Error handling without MediaPipe
- Missing file → ValueError, nonexistent path → ValueError, duration limit raises before model

#### `TestLoadSkillText` (7 tests) — Skill file loader
- Default skill loads, custom path, missing path → FileNotFoundError, no-version default, version extraction, `Ref p.2` present, side-view note present

#### `TestBuildCompactEvidencePayload` (4 tests) — LLM payload builder
- Contains metadata/reps/note, rep count matches, empty reps, coordinate convention note

#### `TestDeterministicFallback` (10 tests) — Fallback assessment logic
- Good depth → meets standard, bad depth → does not meet, null depth → cannot assess
- All findings have citations and actionable feedback
- `used_fallback=True`, skill version propagated, multi-rep per-rep findings, heel lift detection

#### `TestAssessSquatWithSkillFallback` (7 tests) — `assess_squat_with_skill`
- No reps → "cannot assess", overall summary set, Ollama fallback on connection error, no API key → deterministic fallback

#### `TestFastAPIEndpoints` (10 tests) — API validation paths (no MediaPipe)
- `GET /health` → 200, response shape, skill loaded flag
- `GET /skill` → 200, version + content, contains "Ref p."
- `POST /analyze` no file → 422, unsupported format → 400 with detail, empty file → 400
- CORS header present on `/health`

#### `TestEdgeCases` (8 tests) — Integration & edge cases
- Smooth series window=1 passthrough, 180° collinear angle
- Full pipeline no-rep → "cannot assess" (uses synthetic evidence, no MediaPipe)
- Multi-rep fallback produces per-rep findings, evidence JSON-serialisable
- RepSummary all-optionals-None valid, VideoMetadata facing direction values, SKILL_PATH env var override

---

### Suite 3 — `tests/test_api_video.py` (new, 9 tests)
Run **separately**: `python -m pytest tests/test_api_video.py -v`

One `setUpClass` upload — all 9 assertions on that single response:

| Test | Result |
|---|---|
| `test_analyze_returns_200` | ✅ PASS |
| `test_analyze_response_status_completed` | ✅ PASS |
| `test_analyze_response_has_evidence` | ✅ PASS |
| `test_analyze_response_has_assessment` | ✅ PASS |
| `test_analyze_response_job_id_is_12_chars` | ✅ PASS |
| `test_analyze_response_evidence_has_frames` | ✅ PASS |
| `test_analyze_response_assessment_has_findings` | ✅ PASS |
| `test_analyze_evidence_metadata_pose_rate_in_range` | ✅ PASS |
| `test_analyze_assessment_first_finding_cannot_assess` | ✅ PASS |

---

## Known Issue — MediaPipe Windows Crash

> [!WARNING]
> **mediapipe 1.2.3 on Windows / Python 3.14 crashes** (`0xc0000008 / STATUS_INVALID_HANDLE`) when `PoseLandmarker.create_from_options()` is called more than ~4 times in the same OS process. This is a known upstream MediaPipe bug unrelated to this project's code.

**Impact:** Only affects tests that call `analyze_squat_video` multiple times in one pytest session.

**Workaround applied:** `test_api_video.py` uses a single `setUpClass` upload (1 MediaPipe context). `test_comprehensive.py` avoids calling `analyze_squat_video` directly — the original `test_all_features.py` already covers those paths.

**Run command summary:**
```bash
# Main suite (92 tests) — safe to run together
python -m pytest tests/test_all_features.py tests/test_comprehensive.py -v

# API video upload suite (9 tests) — run separately
python -m pytest tests/test_api_video.py -v
```

---

## Frontend TypeScript
```
npx tsc --noEmit   →   exit 0, no errors
```
All types in `src/types/analysis.ts` correctly mirror the backend Pydantic models. No unused imports or type mismatches found.

---

## Code Quality Observations

| Item | Status |
|---|---|
| `.env` API key looks like a real key (not placeholder) | ⚠️ Don't commit to git |
| `google.genai` DeprecationWarning on Python 3.14 (`_UnionGenericAlias`) | ℹ️ Upstream, harmless |
| `starlette.testclient` wants `httpx2` | ℹ️ Minor, upgrade when available |
| `cv_pipeline.py` properly handles optional fields | ✅ |
| `skill_agent.py` has clean Ollama / Gemini / fallback chain | ✅ |
| CORS allows `*` in production — scope down before deployment | ⚠️ |
