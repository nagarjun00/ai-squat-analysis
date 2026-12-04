import os
import sys
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from cv_pipeline import (
    _angle_between_3pts,
    _back_angle_from_horizontal,
    _segment_reps,
    analyze_squat_video,
)
from models import FrameTracking, MovementEvidence, Point2D, RepSummary, VideoMetadata
from skill_agent import (
    _deterministic_fallback_assessment,
    assess_squat_with_skill,
    load_skill_text,
)


class TestAllSquatFeatures(unittest.TestCase):
    def test_01_skill_loader_and_live_reload(self):
        """Feature 1: External skill loads with citations and updates dynamically on edit."""
        text, version = load_skill_text()
        self.assertIn("Ref p. 2", text)
        self.assertIn("NOT Assessable from a Pure Side-View Video", text)
        self.assertTrue(len(version) > 0)

        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as tmp:
            tmp.write("# Custom Skill\n> **Version**: 2.0.0-live-edit\nRule updated.")
            tmp_path = tmp.name
        try:
            mod_text, mod_ver = load_skill_text(tmp_path)
            self.assertEqual(mod_ver, "2.0.0-live-edit")
            self.assertIn("Rule updated.", mod_text)
        finally:
            os.unlink(tmp_path)

    def test_02_biomechanics_angles(self):
        """Feature 2: Knee/hip/back angle geometry matches anatomical expectations."""
        a = Point2D(x=0.5, y=0.2, confidence=0.95, source="observed")
        b = Point2D(x=0.5, y=0.5, confidence=0.95, source="observed")
        c = Point2D(x=0.8, y=0.5, confidence=0.95, source="observed")
        self.assertAlmostEqual(_angle_between_3pts(a, b, c), 90.0, delta=0.2)

        # 45-degree torso inclination
        hip = Point2D(x=0.4, y=0.6, confidence=0.9, source="observed")
        shoulder = Point2D(x=0.6, y=0.4, confidence=0.9, source="observed")
        self.assertAlmostEqual(_back_angle_from_horizontal(hip, shoulder), 45.0, delta=0.2)

    def test_03_rep_segmentation_multi_rep(self):
        """Feature 3: Multi-rep segmentation detects descent, bottom, and ascent."""
        fps = 15.0
        frames: list[FrameTracking] = []
        # 2 reps: standing (0.35) -> bottom (0.65) -> standing (0.35)
        cycle = [0.35] * 8 + list(np.linspace(0.35, 0.65, 10)) + list(np.linspace(0.65, 0.35, 10))
        ys = cycle + cycle + [0.35] * 6
        for i, y in enumerate(ys):
            frames.append(
                FrameTracking(
                    frame_index=i,
                    timestamp_sec=round(i / fps, 3),
                    hip=Point2D(x=0.5, y=float(y), confidence=0.95, source="observed"),
                )
            )
        reps = _segment_reps(frames, fps)
        self.assertEqual(len(reps), 2)
        for s_i, b_i, e_i in reps:
            self.assertTrue(s_i < b_i < e_i)
            self.assertGreater(frames[b_i].hip.y, 0.58)

    def test_04_unsuitable_video_honest_uncertainty(self):
        """Feature 4: Unsuitable/blank video triggers quality warnings and 'cannot assess'."""
        tmp = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
        tmp_path = tmp.name
        tmp.close()
        try:
            out = cv2.VideoWriter(tmp_path, cv2.VideoWriter_fourcc(*"mp4v"), 15.0, (320, 240))
            for _ in range(20):
                out.write(np.zeros((240, 320, 3), dtype=np.uint8))
            out.release()

            evidence = analyze_squat_video(tmp_path, "unsuitable_blank.mp4")
            self.assertEqual(evidence.metadata.pose_detection_rate, 0.0)
            self.assertGreater(len(evidence.metadata.quality_warnings), 0)
            self.assertEqual(len(evidence.reps), 0)

            assessment = assess_squat_with_skill(evidence)
            self.assertEqual(assessment.findings[0].result, "cannot assess")
        finally:
            os.unlink(tmp_path)

    def test_05_invalid_video_rejected(self):
        """Feature 5: Invalid or unreadable video raises ValueError cleanly."""
        with self.assertRaises(ValueError):
            analyze_squat_video("nonexistent_video_file.mp4", "nonexistent_video_file.mp4")

    def test_06_assessment_grounding_and_unassessable_side_view(self):
        """Feature 6: Structured findings include citations, measurements, feedback, and side-view limits."""
        evidence = MovementEvidence(
            metadata=VideoMetadata(
                filename="synthetic_good_squat.mp4",
                width=1280,
                height=720,
                fps=30.0,
                total_frames=90,
                duration_sec=3.0,
                analyzed_frames=90,
                facing_direction="right",
                pose_detection_rate=0.98,
                bar_tracking_rate=0.95,
                quality_warnings=[],
            ),
            reps=[
                RepSummary(
                    rep_number=1,
                    start_sec=0.4,
                    start_frame=12,
                    bottom_sec=1.5,
                    bottom_frame=45,
                    end_sec=2.6,
                    end_frame=78,
                    bottom_pause_sec=0.1,
                    depth_hip_minus_knee_norm=0.035,
                    depth_status_hint="below_parallel",
                    bottom_back_angle_deg=44.5,
                    min_back_angle_deg=43.0,
                    max_back_angle_deg=85.0,
                    knee_ahead_of_toe_norm=0.02,
                    bar_horizontal_drift_norm=0.025,
                    bar_vs_midfoot_offset_norm=0.01,
                    heel_lift_detected=False,
                    ascent_chest_rise_vs_hip_ratio=1.0,
                )
            ],
            frames=[],
        )

        assessment = _deterministic_fallback_assessment(
            evidence, "1.0.0", "test fallback"
        )
        self.assertGreaterEqual(len(assessment.findings), 15)
        for f in assessment.findings:
            self.assertTrue(len(f.source_citation) > 0)
            self.assertTrue(len(f.observed_measurement) > 0)
            self.assertTrue(len(f.actionable_feedback) > 0)
            self.assertTrue(len(f.uncertainty) > 0)

        results_by_crit = {f.criterion: f.result for f in assessment.findings}
        self.assertEqual(results_by_crit["Squat Depth (Below Parallel)"], "meets standard")
        self.assertEqual(
            results_by_crit["Barbell Path Verticality & Balance Over Midfoot"],
            "cannot assess",
        )
        self.assertEqual(results_by_crit["Back Angle (Torso Inclination)"], "cannot assess")
        self.assertEqual(results_by_crit["Hip Drive & Ascent Mechanics"], "cannot assess")
        self.assertEqual(results_by_crit["Feet Flat on Floor (Heels Down)"], "cannot assess")
        self.assertEqual(
            results_by_crit["Stance Width (Heels Shoulder-Width Apart)"],
            "cannot assess",
        )

    def test_07_observed_vs_estimated_provenance(self):
        """Feature 7: Point2D explicitly distinguishes observed, estimated, and occluded."""
        obs = Point2D(x=0.5, y=0.5, confidence=0.95, source="observed")
        est = Point2D(x=0.5, y=0.9, confidence=0.75, source="estimated")
        occ = Point2D(x=0.5, y=0.4, confidence=0.35, source="occluded")
        self.assertEqual(obs.source, "observed")
        self.assertEqual(est.source, "estimated")
        self.assertEqual(occ.source, "occluded")


if __name__ == "__main__":
    unittest.main(verbosity=2)
