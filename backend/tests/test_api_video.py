"""
FastAPI /analyze video-upload endpoint tests.

These are intentionally in a SEPARATE file and should be run in their own
pytest invocation:

    python -m pytest tests/test_api_video.py -v

Reason: MediaPipe's C++ thread pool cannot safely be created more than once per
OS process on Windows (Python 3.14 + mediapipe 1.2.3). Each call to
analyze_squat_video() creates a new PoseLandmarker context manager, and after
~4-5 creations in the same process Python crashes with 0xc0000008.

This file keeps only a SINGLE video upload test (which exercises the whole
pipeline) so the crash does not occur.
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))


def _make_blank_mp4(frames: int = 20, w: int = 320, h: int = 240,
                    fps: float = 15.0) -> bytes:
    """Return bytes of a blank synthetic MP4 video."""
    f = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
    path = f.name
    f.close()
    out = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    for _ in range(frames):
        out.write(np.zeros((h, w, 3), dtype=np.uint8))
    out.release()
    with open(path, "rb") as fh:
        data = fh.read()
    os.unlink(path)
    return data


class TestFastAPIVideoUpload(unittest.TestCase):
    """
    Single comprehensive video upload test that exercises the full /analyze pipeline.
    One MediaPipe context is created and destroyed; more would crash the process.

    Run in isolation: python -m pytest tests/test_api_video.py -v
    """

    _video_bytes: bytes = b""
    _response_body: dict = {}

    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        import main as main_mod
        cls.client = TestClient(main_mod.app)
        cls._video_bytes = _make_blank_mp4(frames=20)
        # Execute a SINGLE upload and cache the response for all assertions
        resp = cls.client.post(
            "/analyze",
            files={"file": ("blank.mp4", cls._video_bytes, "video/mp4")},
        )
        cls._status_code = resp.status_code
        if resp.status_code == 200:
            cls._response_body = resp.json()
        else:
            cls._response_body = {}

    def test_analyze_returns_200(self):
        self.assertEqual(self._status_code, 200)

    def test_analyze_response_status_completed(self):
        self.assertEqual(self._response_body.get("status"), "completed")

    def test_analyze_response_has_evidence(self):
        self.assertIn("evidence", self._response_body)

    def test_analyze_response_has_assessment(self):
        self.assertIn("assessment", self._response_body)

    def test_analyze_response_job_id_is_12_chars(self):
        job_id = self._response_body.get("job_id", "")
        self.assertEqual(len(job_id), 12)

    def test_analyze_response_evidence_has_frames(self):
        self.assertIn("frames", self._response_body.get("evidence", {}))

    def test_analyze_response_assessment_has_findings(self):
        assessment = self._response_body.get("assessment", {})
        findings = assessment.get("findings", [])
        self.assertGreater(len(findings), 0)

    def test_analyze_evidence_metadata_pose_rate_in_range(self):
        meta = self._response_body.get("evidence", {}).get("metadata", {})
        rate = meta.get("pose_detection_rate", -1)
        self.assertGreaterEqual(rate, 0.0)
        self.assertLessEqual(rate, 1.0)

    def test_analyze_assessment_first_finding_cannot_assess(self):
        """Blank video → no reps → first finding is 'cannot assess'."""
        assessment = self._response_body.get("assessment", {})
        findings = assessment.get("findings", [])
        if findings:
            self.assertEqual(findings[0].get("result"), "cannot assess")


if __name__ == "__main__":
    unittest.main(verbosity=2)
