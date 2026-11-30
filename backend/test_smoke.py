import os
import tempfile
import cv2
import numpy as np

print("1. Importing pipeline and skill agent...", flush=True)
from cv_pipeline import analyze_squat_video
from skill_agent import assess_squat_with_skill, load_skill_text

print("2. Loading skill...", flush=True)
text, version = load_skill_text()
print(f"   Skill v{version} loaded ({len(text)} chars)", flush=True)

print("3. Creating synthetic blank/unsuitable video...", flush=True)
tmp = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
tmp_path = tmp.name
tmp.close()

out = cv2.VideoWriter(tmp_path, cv2.VideoWriter_fourcc(*"mp4v"), 15.0, (320, 240))
for _ in range(20):
    out.write(np.zeros((240, 320, 3), dtype=np.uint8))
out.release()

print("4. Running CV pipeline on unsuitable video...", flush=True)
evidence = analyze_squat_video(tmp_path, original_filename="blank_unsuitable.mp4")
os.unlink(tmp_path)
print(f"   Analyzed {evidence.metadata.analyzed_frames} frames, reps={len(evidence.reps)}", flush=True)
print(f"   Quality warnings: {evidence.metadata.quality_warnings}", flush=True)

print("5. Running Skill Assessment...", flush=True)
assessment = assess_squat_with_skill(evidence)
print(f"   Summary: {assessment.overall_summary}", flush=True)
print(f"   First finding result: {assessment.findings[0].result}", flush=True)

assert len(evidence.reps) == 0
assert assessment.findings[0].result == "cannot assess"
print("SMOKE TEST PASSED!", flush=True)
