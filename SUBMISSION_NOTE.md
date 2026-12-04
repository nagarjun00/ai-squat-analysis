# AI Barbell Squat Analysis - Submission Note

## What it delivers

This consumer-facing prototype accepts a side-view barbell squat video, tracks pose landmarks and the barbell path, segments repetitions and bottom positions, and returns evidence-linked feedback grounded in the standalone `skills/squat_standards.md` skill.

The product path is: upload -> video suitability checks -> landmark and bar tracking -> synchronized overlay -> citation-grounded feedback.

## Architecture and trade-offs

- **Frontend:** Next.js with a synchronized HTML5 video and canvas overlay.
- **Backend:** FastAPI, OpenCV and MediaPipe Pose Landmarker.
- **Skill:** `skills/squat_standards.md` is loaded on every analysis request; changing it does not require application-code changes.
- **Reasoning providers:** Gemini API or local Ollama can be switched in the UI for new analyses. If a provider fails or returns incomplete findings, a conservative deterministic fallback reports evidence without inventing document thresholds.
- **Cost:** local CV is $0 per video. Gemini cost depends on the configured model and usage; Ollama runs locally.

## Verification evidence

| Video | Purpose | Verified result |
| --- | --- | --- |
| `samples/barbell_squat_demo.mp4` | Clear side-view sample | 100% pose and direct bar tracking; one detected repetition. |
| `samples/squat_sample_2.mp4` | Multi-rep sample | 100% pose and direct bar tracking; two detected repetitions. |
| Blank/unsuitable test video | Honest uncertainty | No pose/repetition is reported as `cannot assess`, not fabricated feedback. |

The source and measured outcomes are recorded in `test-results/sample-video-results.md` and automated tests.

## Known limitations

- A single 2D side view cannot assess stance width, toe-out/knees-out tracking, grip symmetry, or breathing/bracing.
- Hip, midfoot and some bar landmarks are model-based proxies; the UI labels estimated and occluded points.
- Bar tracking can be unreliable with dark plates, poor contrast or rack occlusion.
- Human visual review remains appropriate for qualitative criteria where the source document provides no numeric tolerance.

## AI usage and verification

AI assistance was used to accelerate implementation and documentation. The critical pipeline, source-grounded skill and outputs were inspected and tested. A meaningful issue caught and corrected was that the original deterministic fallback used undocumented numeric pass/fail bands for bar drift and torso angle, and covered only a subset of criteria. It now reports all criteria and avoids unsupported verdicts.

## Candidate completion items

- **Actual time spent:** replace this line with your own truthful total before submission.
- **Assignment common-sample link:** add the exact original YouTube URL and its results if it becomes available; otherwise state the documented substitute used above.
- **Hosting/access:** add the final live URL, or state that the reproducible local setup in `README.md` is the delivery method.
