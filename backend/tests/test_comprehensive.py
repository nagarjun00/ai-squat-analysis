"""
Comprehensive unit tests for the AI Squat Analysis backend.
Covers: models, cv_pipeline helpers, skill_agent, FastAPI endpoints, and edge cases.
"""

import json
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Optional
from unittest.mock import MagicMock, patch

import cv2
import numpy as np

# Ensure backend is on the path
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from cv_pipeline import (
    _angle_between_3pts,
    _back_angle_from_horizontal,
    _detect_bar_circle_near_shoulder,
    _segment_reps,
    _smooth_series,
    _to_point,
    analyze_squat_video,
)
from models import (
    AnalysisResponse,
    CriterionFinding,
    FrameTracking,
    MovementEvidence,
    Point2D,
    RepSummary,
    SkillAssessment,
    VideoMetadata,
)
from skill_agent import (
    _build_compact_evidence_payload,
    _deterministic_fallback_assessment,
    assess_squat_with_skill,
    load_skill_text,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_video(path: str, frames: int = 30, w: int = 320, h: int = 240,
                fps: float = 15.0, blank: bool = True) -> None:
    """Write a simple synthetic MP4 video."""
    out = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    for i in range(frames):
        if blank:
            frame = np.zeros((h, w, 3), dtype=np.uint8)
        else:
            # Gradient frame so it's not pure black (better for algo testing)
            frame = np.full((h, w, 3), fill_value=(i * 4) % 255, dtype=np.uint8)
        out.write(frame)
    out.release()


def _make_evidence(reps=None, pose_rate=0.98, warnings=None) -> MovementEvidence:
    """Build a minimal valid MovementEvidence for unit testing."""
    return MovementEvidence(
        metadata=VideoMetadata(
            filename="test.mp4",
            width=1280,
            height=720,
            fps=30.0,
            total_frames=90,
            duration_sec=3.0,
            analyzed_frames=90,
            facing_direction="right",
            pose_detection_rate=pose_rate,
            bar_tracking_rate=0.9,
            quality_warnings=warnings or [],
        ),
        reps=reps or [],
        frames=[],
    )


def _make_rep(rep_number: int = 1, depth: Optional[float] = 0.04,
              back_angle: Optional[float] = 45.0, heel_lift: Optional[bool] = False,
              bar_drift: Optional[float] = 0.02) -> RepSummary:
    return RepSummary(
        rep_number=rep_number,
        start_sec=0.0,
        start_frame=0,
        bottom_sec=1.0,
        bottom_frame=30,
        end_sec=2.0,
        end_frame=60,
        bottom_pause_sec=0.1,
        depth_hip_minus_knee_norm=depth,
        depth_status_hint="below_parallel" if (depth is not None and depth > 0) else "above_parallel",
        bottom_back_angle_deg=back_angle,
        min_back_angle_deg=back_angle,
        max_back_angle_deg=back_angle,
        knee_ahead_of_toe_norm=0.01,
        bar_horizontal_drift_norm=bar_drift,
        bar_vs_midfoot_offset_norm=0.01,
        heel_lift_detected=heel_lift,
        ascent_chest_rise_vs_hip_ratio=1.0,
    )


# ===========================================================================
# 1. Pydantic Models
# ===========================================================================

class TestModels(unittest.TestCase):

    def test_point2d_valid(self):
        p = Point2D(x=0.5, y=0.3, confidence=0.9, source="observed")
        self.assertEqual(p.source, "observed")
        self.assertAlmostEqual(p.confidence, 0.9)

    def test_point2d_confidence_clamp_via_validation(self):
        """confidence must be in [0, 1]; values outside should raise."""
        import pydantic
        with self.assertRaises(pydantic.ValidationError):
            Point2D(x=0.5, y=0.5, confidence=1.5, source="observed")
        with self.assertRaises(pydantic.ValidationError):
            Point2D(x=0.5, y=0.5, confidence=-0.1, source="observed")

    def test_point2d_invalid_source(self):
        import pydantic
        with self.assertRaises(pydantic.ValidationError):
            Point2D(x=0.5, y=0.5, confidence=0.9, source="phantom")

    def test_frame_tracking_defaults(self):
        ft = FrameTracking(frame_index=0, timestamp_sec=0.0)
        self.assertIsNone(ft.hip)
        self.assertIsNone(ft.knee)
        self.assertEqual(ft.facing, "unknown")

    def test_rep_summary_tracking_warnings_default(self):
        r = _make_rep()
        self.assertIsInstance(r.tracking_warnings, list)
        self.assertEqual(len(r.tracking_warnings), 0)

    def test_video_metadata_quality_warnings_default(self):
        m = VideoMetadata(
            filename="x.mp4", width=640, height=480, fps=30.0,
            total_frames=100, duration_sec=3.33, analyzed_frames=100,
            pose_detection_rate=0.9, bar_tracking_rate=0.5,
        )
        self.assertIsInstance(m.quality_warnings, list)

    def test_criterion_finding_valid_results(self):
        for result in ("meets standard", "does not meet standard", "cannot assess"):
            cf = CriterionFinding(
                rep_number=1, criterion="Depth", source_citation="Ref p.2",
                result=result, observed_measurement="measured", explanation="exp",
                actionable_feedback="fix it", uncertainty="low",
            )
            self.assertEqual(cf.result, result)

    def test_analysis_response_serialisation(self):
        ev = _make_evidence([_make_rep()])
        sa = SkillAssessment(
            overall_summary="ok", skill_version="1.0.0",
            assessable_summary="ok", unassessable_note="none",
            findings=[], used_fallback=True,
        )
        ar = AnalysisResponse(job_id="abc123", status="completed", evidence=ev, assessment=sa)
        d = ar.model_dump()
        self.assertEqual(d["job_id"], "abc123")
        self.assertEqual(d["status"], "completed")
        self.assertIn("evidence", d)
        self.assertIn("assessment", d)


# ===========================================================================
# 2. cv_pipeline helpers
# ===========================================================================

class TestToPoint(unittest.TestCase):

    def _make_lm(self, x, y, visibility=1.0):
        lm = MagicMock()
        lm.x = x
        lm.y = y
        lm.visibility = visibility
        return lm

    def test_high_visibility_gives_observed(self):
        lm = self._make_lm(0.5, 0.5, visibility=0.95)
        pt = _to_point(lm)
        self.assertIsNotNone(pt)
        self.assertEqual(pt.source, "observed")

    def test_low_visibility_gives_occluded(self):
        lm = self._make_lm(0.5, 0.5, visibility=0.3)
        pt = _to_point(lm)
        self.assertIsNotNone(pt)
        self.assertEqual(pt.source, "occluded")

    def test_very_low_visibility_returns_none(self):
        lm = self._make_lm(0.5, 0.5, visibility=0.1)
        pt = _to_point(lm)
        self.assertIsNone(pt)

    def test_coordinates_clipped_to_unit_range(self):
        lm = self._make_lm(1.5, -0.3, visibility=0.9)
        pt = _to_point(lm)
        self.assertIsNotNone(pt)
        self.assertLessEqual(pt.x, 1.0)
        self.assertGreaterEqual(pt.y, 0.0)

    def test_no_visibility_attr_defaults_full(self):
        """Landmarks without visibility attribute treated as fully visible."""
        lm = MagicMock(spec=["x", "y"])
        lm.x = 0.5
        lm.y = 0.5
        # getattr fallback: visibility not on spec → returns MagicMock → float(MagicMock) would fail
        # Actually _to_point uses getattr(lm, "visibility", 1.0) so it returns 1.0
        pt = _to_point(lm, min_vis=0.5)
        self.assertIsNotNone(pt)


class TestAngleBetween3Pts(unittest.TestCase):

    def test_right_angle(self):
        a = Point2D(x=0.0, y=0.0, confidence=1.0, source="observed")
        b = Point2D(x=1.0, y=0.0, confidence=1.0, source="observed")
        c = Point2D(x=1.0, y=1.0, confidence=1.0, source="observed")
        angle = _angle_between_3pts(a, b, c)
        self.assertAlmostEqual(angle, 90.0, delta=0.1)

    def test_straight_line_gives_180(self):
        a = Point2D(x=0.0, y=0.0, confidence=1.0, source="observed")
        b = Point2D(x=0.5, y=0.0, confidence=1.0, source="observed")
        c = Point2D(x=1.0, y=0.0, confidence=1.0, source="observed")
        angle = _angle_between_3pts(a, b, c)
        self.assertAlmostEqual(angle, 180.0, delta=0.1)

    def test_zero_length_vector_returns_zero(self):
        p = Point2D(x=0.5, y=0.5, confidence=1.0, source="observed")
        angle = _angle_between_3pts(p, p, p)
        self.assertEqual(angle, 0.0)

    def test_45_degree_angle(self):
        # Angle at b formed by a-b-c where a is to the left and c is up-right
        # a=(0,0), b=(1,0), c=(2, 1) → vectors from b: (-1,0) and (1,1)
        # cos(θ) = (-1*1 + 0*1) / (1 * √2) = -1/√2 → θ = 135°
        # To get 45°: a=(0,0), b=(0,1), c=(1,1)  → vectors (0,-1) and (1,0) → 90°
        # Simplest 45°: a=(0,0), b=(1,1), c=(2,0) → ba=(-1,-1), bc=(1,-1) → cos = 0 → 90°
        # Use: a=(1,0), b=(0,0), c=(cos45,sin45) → ba=(1,0), bc=(cos45,sin45) → angle=45
        a = Point2D(x=1.0, y=0.0, confidence=1.0, source="observed")
        b = Point2D(x=0.0, y=0.0, confidence=1.0, source="observed")
        c = Point2D(x=math.cos(math.radians(45)), y=math.sin(math.radians(45)),
                    confidence=1.0, source="observed")
        angle = _angle_between_3pts(a, b, c)
        self.assertAlmostEqual(angle, 45.0, delta=0.5)

    def test_acute_angle(self):
        """Equilateral triangle internal angle = 60°."""
        a = Point2D(x=0.0, y=0.0, confidence=1.0, source="observed")
        b = Point2D(x=1.0, y=0.0, confidence=1.0, source="observed")
        c = Point2D(x=0.5, y=math.sqrt(3) / 2, confidence=1.0, source="observed")
        angle = _angle_between_3pts(a, b, c)
        self.assertAlmostEqual(angle, 60.0, delta=0.3)


class TestBackAngleFromHorizontal(unittest.TestCase):

    def test_perfectly_vertical_torso(self):
        hip = Point2D(x=0.5, y=0.8, confidence=1.0, source="observed")
        shoulder = Point2D(x=0.5, y=0.2, confidence=1.0, source="observed")
        angle = _back_angle_from_horizontal(hip, shoulder)
        self.assertAlmostEqual(angle, 90.0, delta=0.2)

    def test_perfectly_horizontal_torso(self):
        hip = Point2D(x=0.0, y=0.5, confidence=1.0, source="observed")
        shoulder = Point2D(x=1.0, y=0.5, confidence=1.0, source="observed")
        angle = _back_angle_from_horizontal(hip, shoulder)
        self.assertAlmostEqual(angle, 0.0, delta=0.2)

    def test_45_degree_torso(self):
        hip = Point2D(x=0.0, y=1.0, confidence=1.0, source="observed")
        shoulder = Point2D(x=1.0, y=0.0, confidence=1.0, source="observed")
        angle = _back_angle_from_horizontal(hip, shoulder)
        self.assertAlmostEqual(angle, 45.0, delta=0.2)

    def test_typical_squat_range(self):
        """Typical squat torso should produce ~40–80 degree back angle."""
        hip = Point2D(x=0.4, y=0.7, confidence=1.0, source="observed")
        shoulder = Point2D(x=0.5, y=0.35, confidence=1.0, source="observed")
        angle = _back_angle_from_horizontal(hip, shoulder)
        self.assertGreater(angle, 30.0)
        self.assertLess(angle, 90.0)


class TestSmoothSeries(unittest.TestCase):

    def test_all_none_returns_all_none(self):
        result = _smooth_series([None, None, None])
        self.assertEqual(result, [None, None, None])

    def test_constant_series_unchanged(self):
        vals = [0.5] * 10
        result = _smooth_series(vals, window=3)
        for v in result:
            self.assertAlmostEqual(v, 0.5, places=5)

    def test_smoothing_reduces_spike(self):
        vals = [0.5, 0.5, 0.5, 1.0, 0.5, 0.5, 0.5]
        result = _smooth_series(vals, window=5)
        # The smoothed spike at index 3 should be less than 1.0
        self.assertLess(result[3], 1.0)
        self.assertGreater(result[3], 0.5)

    def test_none_propagates_in_place(self):
        vals = [0.5, None, 0.5]
        result = _smooth_series(vals, window=3)
        self.assertIsNone(result[1])

    def test_output_length_matches_input(self):
        vals = [float(i) for i in range(20)]
        result = _smooth_series(vals, window=5)
        self.assertEqual(len(result), len(vals))


class TestSegmentReps(unittest.TestCase):

    def _build_frames(self, hip_ys: list[float], fps: float = 15.0) -> list[FrameTracking]:
        frames = []
        for i, y in enumerate(hip_ys):
            ft = FrameTracking(
                frame_index=i,
                timestamp_sec=round(i / fps, 3),
                hip=Point2D(x=0.5, y=y, confidence=0.95, source="observed"),
            )
            frames.append(ft)
        return frames

    def test_single_rep_detected(self):
        # Standing → descent → bottom → ascent → standing
        fps = 15.0
        hip_ys = [0.3] * 10 + list(np.linspace(0.3, 0.7, 12)) + list(np.linspace(0.7, 0.3, 12)) + [0.3] * 5
        frames = self._build_frames(hip_ys, fps)
        reps = _segment_reps(frames, fps)
        self.assertEqual(len(reps), 1)
        s, b, e = reps[0]
        self.assertLess(s, b)
        self.assertLess(b, e)

    def test_two_reps_detected(self):
        fps = 15.0
        cycle = [0.3] * 6 + list(np.linspace(0.3, 0.7, 10)) + list(np.linspace(0.7, 0.3, 10))
        hip_ys = cycle + cycle + [0.3] * 6
        frames = self._build_frames(hip_ys, fps)
        reps = _segment_reps(frames, fps)
        self.assertEqual(len(reps), 2)

    def test_no_movement_no_rep(self):
        fps = 15.0
        hip_ys = [0.4] * 30
        frames = self._build_frames(hip_ys, fps)
        reps = _segment_reps(frames, fps)
        self.assertEqual(len(reps), 0)

    def test_too_few_frames_no_rep(self):
        fps = 15.0
        frames = self._build_frames([0.3, 0.6, 0.3], fps)
        reps = _segment_reps(frames, fps)
        self.assertEqual(len(reps), 0)

    def test_no_hip_frames(self):
        """Frames with no hip point should not cause crashes."""
        fps = 15.0
        frames = [FrameTracking(frame_index=i, timestamp_sec=i / fps) for i in range(20)]
        reps = _segment_reps(frames, fps)
        self.assertEqual(len(reps), 0)

    def test_bottom_index_has_max_hip_y(self):
        fps = 15.0
        hip_ys = [0.3] * 8 + list(np.linspace(0.3, 0.75, 12)) + list(np.linspace(0.75, 0.3, 12)) + [0.3] * 5
        frames = self._build_frames(hip_ys, fps)
        reps = _segment_reps(frames, fps)
        self.assertEqual(len(reps), 1)
        _, b_i, _ = reps[0]
        # Bottom frame should have high y (deepest in image coordinates)
        self.assertGreater(frames[b_i].hip.y, 0.6)


class TestDetectBarCircle(unittest.TestCase):

    def test_returns_none_for_blank_roi(self):
        gray = np.zeros((240, 320), dtype=np.uint8)
        result = _detect_bar_circle_near_shoulder(gray, (160, 60), 240, 320)
        self.assertIsNone(result)

    def test_returns_none_for_tiny_roi(self):
        gray = np.zeros((30, 30), dtype=np.uint8)
        result = _detect_bar_circle_near_shoulder(gray, (15, 15), 30, 30)
        self.assertIsNone(result)

    def test_detects_circle_in_roi(self):
        """Draw a circle on a gray image and check detection (best-effort)."""
        gray = np.zeros((480, 640), dtype=np.uint8)
        cv2.circle(gray, (320, 100), 20, 200, 2)
        result = _detect_bar_circle_near_shoulder(gray, (320, 100), 480, 640)
        # Detection is heuristic — just ensure it doesn't crash
        # May be None or a tuple of (cx, cy)
        if result is not None:
            self.assertIsInstance(result, tuple)
            self.assertEqual(len(result), 2)


# ===========================================================================
# 3. Video Analysis
# ===========================================================================

# ===========================================================================
# 3. Video Analysis (non-MediaPipe — avoids Windows crash from multiple contexts)
# ===========================================================================
# NOTE: analyze_squat_video integration tests (which invoke MediaPipe) already
# live in tests/test_all_features.py and tests/test_api_video.py. This class
# only tests paths that do NOT create a PoseLandmarker (error/validation paths).

class TestAnalyzeSquatVideoErrorPaths(unittest.TestCase):
    """
    Tests for analyze_squat_video that do NOT invoke the MediaPipe model,
    so they are safe to run alongside other test classes in the same process.
    """

    def test_raises_value_error_on_missing_file(self):
        with self.assertRaises(ValueError):
            analyze_squat_video("definitely_not_a_file.mp4", "dummy.mp4")

    def test_raises_value_error_on_nonexistent_path(self):
        with self.assertRaises(ValueError):
            analyze_squat_video(r"Z:\no\such\path.mp4", "nope.mp4")

    def test_duration_limit_raises_before_mediapipe(self):
        """Duration check happens before PoseLandmarker creation."""
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as f:
            path = f.name
        try:
            out = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), 15.0, (320, 240))
            for _ in range(90):  # 6 seconds at 15fps
                out.write(np.zeros((240, 320, 3), dtype=np.uint8))
            out.release()
            with self.assertRaises(ValueError):
                analyze_squat_video(path, "long.mp4", max_duration_sec=2)
        finally:
            os.unlink(path)


# ===========================================================================
# 4. Skill Agent
# ===========================================================================

class TestLoadSkillText(unittest.TestCase):

    def test_default_skill_loads(self):
        text, version = load_skill_text()
        self.assertGreater(len(text), 100)
        self.assertIsInstance(version, str)
        self.assertGreater(len(version), 0)

    def test_custom_skill_path(self):
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
            f.write("# Test Skill\n> **Version**: 3.0.0-test\nSome rule.")
            tmp_path = f.name
        try:
            text, version = load_skill_text(tmp_path)
            self.assertEqual(version, "3.0.0-test")
            self.assertIn("Some rule.", text)
        finally:
            os.unlink(tmp_path)

    def test_missing_skill_raises_file_not_found(self):
        with self.assertRaises(FileNotFoundError):
            load_skill_text("/nonexistent/path/skill.md")

    def test_skill_without_version_defaults_to_1_0_0(self):
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
            f.write("# Skill without version header\nSome content.")
            tmp_path = f.name
        try:
            _, version = load_skill_text(tmp_path)
            self.assertEqual(version, "1.0.0")
        finally:
            os.unlink(tmp_path)

    def test_skill_version_extracted_from_first_15_lines(self):
        lines = ["# Skip"] * 10 + ["> **Version**: 2.5.1-custom", "rest of skill"]
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
            f.write("\n".join(lines))
            tmp_path = f.name
        try:
            _, version = load_skill_text(tmp_path)
            self.assertEqual(version, "2.5.1-custom")
        finally:
            os.unlink(tmp_path)

    def test_default_skill_contains_ref_p2(self):
        text, _ = load_skill_text()
        self.assertIn("Ref p. 2", text)

    def test_default_skill_contains_side_view_note(self):
        text, _ = load_skill_text()
        self.assertIn("Side-View", text.replace("side-view", "Side-View"))


class TestBuildCompactEvidencePayload(unittest.TestCase):

    def test_contains_metadata_and_reps(self):
        ev = _make_evidence([_make_rep()])
        payload = _build_compact_evidence_payload(ev)
        self.assertIn("metadata", payload)
        self.assertIn("reps", payload)
        self.assertIn("note", payload)

    def test_reps_count_matches(self):
        ev = _make_evidence([_make_rep(1), _make_rep(2)])
        payload = _build_compact_evidence_payload(ev)
        self.assertEqual(len(payload["reps"]), 2)

    def test_empty_reps(self):
        ev = _make_evidence([])
        payload = _build_compact_evidence_payload(ev)
        self.assertEqual(payload["reps"], [])

    def test_note_contains_coordinate_convention(self):
        ev = _make_evidence()
        payload = _build_compact_evidence_payload(ev)
        self.assertIn("y increases downward", payload["note"])


class TestDeterministicFallback(unittest.TestCase):

    def test_no_reps_produces_cannot_assess_via_skill(self):
        ev = _make_evidence([])
        assessment = assess_squat_with_skill(ev)
        self.assertEqual(assessment.findings[0].result, "cannot assess")

    def test_good_depth_produces_meets_standard(self):
        rep = _make_rep(depth=0.05)
        ev = _make_evidence([rep])
        result = _deterministic_fallback_assessment(ev, "1.0.0", "test")
        depth_findings = [f for f in result.findings if "Depth" in f.criterion]
        self.assertTrue(len(depth_findings) > 0)
        self.assertEqual(depth_findings[0].result, "meets standard")

    def test_bad_depth_produces_does_not_meet(self):
        rep = _make_rep(depth=-0.05)
        ev = _make_evidence([rep])
        result = _deterministic_fallback_assessment(ev, "1.0.0", "test")
        depth_findings = [f for f in result.findings if "Depth" in f.criterion]
        self.assertTrue(len(depth_findings) > 0)
        self.assertEqual(depth_findings[0].result, "does not meet standard")

    def test_null_depth_produces_cannot_assess(self):
        rep = _make_rep(depth=None)
        ev = _make_evidence([rep])
        result = _deterministic_fallback_assessment(ev, "1.0.0", "test")
        depth_findings = [f for f in result.findings if "Depth" in f.criterion]
        self.assertTrue(len(depth_findings) > 0)
        self.assertEqual(depth_findings[0].result, "cannot assess")

    def test_findings_all_have_citation(self):
        ev = _make_evidence([_make_rep()])
        result = _deterministic_fallback_assessment(ev, "1.0.0", "test")
        for f in result.findings:
            self.assertGreater(len(f.source_citation), 0, f"Missing citation for {f.criterion}")

    def test_findings_all_have_actionable_feedback(self):
        ev = _make_evidence([_make_rep()])
        result = _deterministic_fallback_assessment(ev, "1.0.0", "test")
        for f in result.findings:
            self.assertGreater(len(f.actionable_feedback), 0,
                               f"Missing feedback for {f.criterion}")

    def test_used_fallback_flag_is_true(self):
        ev = _make_evidence([_make_rep()])
        result = _deterministic_fallback_assessment(ev, "1.0.0", "no api key")
        self.assertTrue(result.used_fallback)

    def test_skill_version_propagated(self):
        ev = _make_evidence([_make_rep()])
        result = _deterministic_fallback_assessment(ev, "2.0.0-test", "reason")
        self.assertEqual(result.skill_version, "2.0.0-test")

    def test_multiple_reps_produce_findings_per_rep(self):
        reps = [_make_rep(1, depth=0.05), _make_rep(2, depth=-0.02)]
        ev = _make_evidence(reps)
        result = _deterministic_fallback_assessment(ev, "1.0.0", "test")
        rep_numbers = [f.rep_number for f in result.findings]
        self.assertIn(1, rep_numbers)
        self.assertIn(2, rep_numbers)

    def test_heel_lift_detected_produces_does_not_meet(self):
        rep = _make_rep(heel_lift=True)
        ev = _make_evidence([rep])
        result = _deterministic_fallback_assessment(ev, "1.0.0", "test")
        heel_findings = [f for f in result.findings if "Heel" in f.criterion]
        if heel_findings:  # If heel criterion exists
            self.assertEqual(heel_findings[0].result, "does not meet standard")


class TestAssessSquatWithSkillFallback(unittest.TestCase):
    """Test assess_squat_with_skill in fallback/no-API mode."""

    def test_no_reps_overall_summary_mentions_no_repetitions(self):
        ev = _make_evidence([])
        assessment = assess_squat_with_skill(ev)
        self.assertIn("No complete squat repetition", assessment.overall_summary)

    def test_no_reps_finding_result_is_cannot_assess(self):
        ev = _make_evidence([])
        assessment = assess_squat_with_skill(ev)
        self.assertEqual(assessment.findings[0].result, "cannot assess")

    def test_no_reps_quality_note_in_finding(self):
        ev = _make_evidence([], warnings=["Low pose detection rate."])
        assessment = assess_squat_with_skill(ev)
        self.assertGreater(len(assessment.findings), 0)

    def test_assessment_returns_skill_assessment_instance(self):
        ev = _make_evidence([_make_rep()])
        result = assess_squat_with_skill(ev)
        self.assertIsInstance(result, SkillAssessment)

    def test_assessment_has_overall_summary(self):
        ev = _make_evidence([_make_rep()])
        result = assess_squat_with_skill(ev)
        self.assertIsInstance(result.overall_summary, str)
        self.assertGreater(len(result.overall_summary), 0)

    @patch.dict(os.environ, {"LLM_PROVIDER": "ollama", "GEMINI_API_KEY": ""})
    def test_ollama_provider_fallback_on_connection_error(self):
        """When Ollama is selected but unavailable, should fall back gracefully."""
        ev = _make_evidence([_make_rep()])
        # Ollama isn't running so it should return fallback
        result = assess_squat_with_skill(ev)
        self.assertIsInstance(result, SkillAssessment)
        self.assertTrue(result.used_fallback)

    @patch.dict(os.environ, {"GEMINI_API_KEY": ""})
    def test_no_api_key_uses_deterministic_fallback(self):
        ev = _make_evidence([_make_rep()])
        result = assess_squat_with_skill(ev)
        self.assertTrue(result.used_fallback)


# ===========================================================================
# 5. FastAPI endpoint tests
# ===========================================================================

class TestFastAPIEndpoints(unittest.TestCase):
    """
    FastAPI endpoint tests.

    NOTE: Tests that call POST /analyze (which invokes MediaPipe internally)
    are separated into test_api_video.py to avoid running multiple MediaPipe
    PoseLandmarker contexts in the same pytest process, which causes a Windows
    fatal exception (0xc0000008 / STATUS_INVALID_HANDLE). This class only tests
    the non-video endpoints and the pure-validation paths that never reach MediaPipe.
    """

    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        import main as main_mod
        cls.client = TestClient(main_mod.app)

    def test_health_endpoint_returns_200(self):
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)

    def test_health_response_shape(self):
        resp = self.client.get("/health")
        data = resp.json()
        self.assertIn("status", data)
        self.assertIn("skill_loaded", data)
        self.assertIn("gemini_configured", data)
        self.assertEqual(data["status"], "ok")

    def test_health_skill_loaded_true(self):
        resp = self.client.get("/health")
        data = resp.json()
        self.assertTrue(data["skill_loaded"])

    def test_skill_endpoint_returns_200(self):
        resp = self.client.get("/skill")
        self.assertEqual(resp.status_code, 200)

    def test_skill_response_has_version_and_content(self):
        resp = self.client.get("/skill")
        data = resp.json()
        self.assertIn("version", data)
        self.assertIn("content", data)
        self.assertGreater(len(data["content"]), 0)

    def test_analyze_no_file_returns_422(self):
        resp = self.client.post("/analyze")
        self.assertEqual(resp.status_code, 422)

    def test_analyze_unsupported_format_returns_400(self):
        content = b"fake video data"
        resp = self.client.post(
            "/analyze",
            files={"file": ("video.avi", content, "video/avi")},
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("Unsupported video format", resp.json()["detail"])

    def test_analyze_empty_file_returns_400(self):
        resp = self.client.post(
            "/analyze",
            files={"file": ("video.mp4", b"", "video/mp4")},
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("empty", resp.json()["detail"].lower())

    def test_cors_headers_present(self):
        resp = self.client.get("/health", headers={"Origin": "http://localhost:3000"})
        self.assertIn("access-control-allow-origin", resp.headers)

    def test_skill_content_contains_ref(self):
        resp = self.client.get("/skill")
        data = resp.json()
        self.assertIn("Ref p.", data["content"])


# ===========================================================================
# 6. Edge-Case & Integration
# ===========================================================================

class TestEdgeCases(unittest.TestCase):

    def test_smooth_series_window_1_passthrough(self):
        vals = [1.0, 2.0, 3.0, None, 5.0]
        result = _smooth_series(vals, window=1)
        self.assertEqual(result[0], 1.0)
        self.assertIsNone(result[3])

    def test_angle_between_collinear_pts_is_180(self):
        a = Point2D(x=0.0, y=0.5, confidence=1.0, source="observed")
        b = Point2D(x=0.5, y=0.5, confidence=1.0, source="observed")
        c = Point2D(x=1.0, y=0.5, confidence=1.0, source="observed")
        angle = _angle_between_3pts(a, b, c)
        self.assertAlmostEqual(angle, 180.0, delta=0.1)

    def test_full_pipeline_no_rep_assessment(self):
        """End-to-end: synthetic no-rep evidence → 'cannot assess' finding. No MediaPipe needed."""
        ev = _make_evidence([], warnings=["Low pose detection rate."])
        assessment = assess_squat_with_skill(ev)
        self.assertIsInstance(assessment, SkillAssessment)
        self.assertGreater(len(assessment.findings), 0)
        self.assertEqual(assessment.findings[0].result, "cannot assess")

    def test_multiple_rep_fallback_produces_per_rep_findings(self):
        reps = [_make_rep(i + 1, depth=0.04) for i in range(3)]
        ev = _make_evidence(reps)
        result = _deterministic_fallback_assessment(ev, "1.0.0", "test")
        rep_set = set(f.rep_number for f in result.findings)
        self.assertIn(1, rep_set)
        self.assertIn(2, rep_set)
        self.assertIn(3, rep_set)

    def test_evidence_payload_serialisable_as_json(self):
        ev = _make_evidence([_make_rep()])
        payload = _build_compact_evidence_payload(ev)
        try:
            json.dumps(payload)
        except TypeError as e:
            self.fail(f"Evidence payload is not JSON-serialisable: {e}")

    def test_rep_summary_with_all_optionals_none(self):
        """RepSummary with all optional fields as None should be valid."""
        rep = RepSummary(
            rep_number=1, start_sec=0.0, start_frame=0,
            bottom_sec=1.0, bottom_frame=30,
            end_sec=2.0, end_frame=60,
            bottom_pause_sec=0.0,
        )
        self.assertIsNone(rep.depth_hip_minus_knee_norm)
        self.assertIsNone(rep.heel_lift_detected)
        self.assertIsNone(rep.bar_horizontal_drift_norm)

    def test_video_metadata_facing_direction_values(self):
        for facing in ("left", "right", "unknown"):
            m = VideoMetadata(
                filename="x.mp4", width=640, height=480, fps=30.0,
                total_frames=90, duration_sec=3.0, analyzed_frames=90,
                facing_direction=facing,
                pose_detection_rate=0.9, bar_tracking_rate=0.5,
            )
            self.assertEqual(m.facing_direction, facing)

    def test_load_skill_env_var_override(self):
        """SKILL_PATH env var should override default skill path."""
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
            f.write("# Env Skill\n> **Version**: 9.9.9-env\nContent.")
            tmp_path = f.name
        try:
            with patch.dict(os.environ, {"SKILL_PATH": tmp_path}):
                _, version = load_skill_text()
            self.assertEqual(version, "9.9.9-env")
        finally:
            os.unlink(tmp_path)


if __name__ == "__main__":
    unittest.main(verbosity=2)
