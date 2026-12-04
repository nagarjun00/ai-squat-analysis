import math
from pathlib import Path
from typing import Literal, Optional

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision

from models import (
    FrameTracking,
    MovementEvidence,
    Point2D,
    RepSummary,
    VideoMetadata,
)

MODEL_PATH = Path(__file__).resolve().parent / "models" / "pose_landmarker_full.task"

# MediaPipe 33-landmark indices
LEFT_IDX = {
    "ear": 7,
    "shoulder": 11,
    "hip": 23,
    "knee": 25,
    "ankle": 27,
    "heel": 29,
    "toe": 31,
}
RIGHT_IDX = {
    "ear": 8,
    "shoulder": 12,
    "hip": 24,
    "knee": 26,
    "ankle": 28,
    "heel": 30,
    "toe": 32,
}


def _to_point(lm, min_vis: float = 0.50) -> Optional[Point2D]:
    vis = float(getattr(lm, "visibility", 1.0) or 0.0)
    if vis < 0.25:
        return None
    source: Literal["observed", "estimated", "occluded"] = (
        "observed" if vis >= min_vis else "occluded"
    )
    return Point2D(
        x=float(np.clip(lm.x, 0.0, 1.0)),
        y=float(np.clip(lm.y, 0.0, 1.0)),
        confidence=round(float(np.clip(vis, 0.0, 1.0)), 3),
        source=source,
    )


def _angle_between_3pts(a: Point2D, b: Point2D, c: Point2D) -> float:
    """Angle at vertex b (in degrees, 0..180)."""
    v1 = np.array([a.x - b.x, a.y - b.y], dtype=float)
    v2 = np.array([c.x - b.x, c.y - b.y], dtype=float)
    n1, n2 = np.linalg.norm(v1), np.linalg.norm(v2)
    if n1 < 1e-6 or n2 < 1e-6:
        return 0.0
    cos_a = float(np.clip(np.dot(v1, v2) / (n1 * n2), -1.0, 1.0))
    return round(math.degrees(math.acos(cos_a)), 1)


def _back_angle_from_horizontal(hip: Point2D, shoulder: Point2D) -> float:
    """Torso inclination angle relative to horizontal floor (0=horizontal, 90=vertical)."""
    dx = abs(shoulder.x - hip.x)
    dy = abs(hip.y - shoulder.y)  # image y increases downward
    return round(math.degrees(math.atan2(dy, dx)), 1)


def _detect_bar_circle_near_shoulder(
    gray: np.ndarray, shoulder_px: tuple[float, float], h: int, w: int
) -> Optional[tuple[float, float]]:
    """Try to locate a barbell sleeve/plate center near the shoulder region."""
    sx, sy = int(shoulder_px[0]), int(shoulder_px[1])
    radius_roi = int(max(40, min(h, w) * 0.16))
    x0 = max(0, sx - radius_roi)
    y0 = max(0, sy - radius_roi)
    x1 = min(w, sx + radius_roi)
    y1 = min(h, sy + radius_roi)
    roi = gray[y0:y1, x0:x1]
    if roi.size == 0 or roi.shape[0] < 20 or roi.shape[1] < 20:
        return None

    blurred = cv2.GaussianBlur(roi, (7, 7), 1.5)
    min_r = max(6, int(min(h, w) * 0.012))
    max_r = max(min_r + 10, int(min(h, w) * 0.12))
    circles = cv2.HoughCircles(
        blurred,
        cv2.HOUGH_GRADIENT,
        dp=1.2,
        minDist=max(15, min_r * 2),
        param1=80,
        param2=28,
        minRadius=min_r,
        maxRadius=max_r,
    )
    if circles is None:
        return None

    # Pick circle closest to shoulder
    best_pt = None
    best_dist = float("inf")
    for c in circles[0]:
        cx, cy = x0 + float(c[0]), y0 + float(c[1])
        dist = math.hypot(cx - shoulder_px[0], cy - shoulder_px[1])
        if dist < best_dist:
            best_dist = dist
            best_pt = (cx, cy)
    return best_pt


def _smooth_series(values: list[Optional[float]], window: int = 5) -> list[Optional[float]]:
    out: list[Optional[float]] = []
    half = window // 2
    n = len(values)
    for i in range(n):
        if values[i] is None:
            out.append(None)
            continue
        vals = [
            values[j]
            for j in range(max(0, i - half), min(n, i + half + 1))
            if values[j] is not None
        ]
        out.append(float(np.mean(vals)) if vals else None)
    return out


def _segment_reps(
    frames: list[FrameTracking], fps: float
) -> list[tuple[int, int, int]]:
    """Return list of (start_idx, bottom_idx, end_idx) for detected squat reps."""
    hip_ys = [f.hip.y if f.hip and f.hip.source != "occluded" else None for f in frames]
    smoothed = _smooth_series(hip_ys, window=max(3, int(round(fps * 0.15)) | 1))

    valid_ys = [y for y in smoothed if y is not None]
    if len(valid_ys) < 10:
        return []

    standing_y = float(np.percentile(valid_ys, 12))
    max_y = float(np.percentile(valid_ys, 95))
    rom = max_y - standing_y
    if rom < 0.08:  # Less than 8% of frame height vertical travel -> no squat rep
        return []

    enter_thresh = standing_y + rom * 0.25
    exit_thresh = standing_y + rom * 0.20

    reps: list[tuple[int, int, int]] = []
    in_rep = False
    rep_start = 0

    for i, y in enumerate(smoothed):
        if y is None:
            continue
        if not in_rep and y > enter_thresh:
            in_rep = True
            # Walk back slightly to find start of descent
            rep_start = i
            for b in range(i, max(0, i - int(fps * 1.5)), -1):
                if smoothed[b] is not None and smoothed[b] <= standing_y + rom * 0.08:
                    rep_start = b
                    break
        elif in_rep and y < exit_thresh:
            # Completed rep
            seg = [
                (idx, smoothed[idx])
                for idx in range(rep_start, i + 1)
                if smoothed[idx] is not None
            ]
            if seg and (i - rep_start) >= max(5, int(fps * 0.6)):
                bottom_idx = max(seg, key=lambda p: p[1])[0]
                if (smoothed[bottom_idx] - standing_y) >= 0.08:
                    reps.append((rep_start, bottom_idx, i))
            in_rep = False

    return reps


def analyze_squat_video(
    video_path: str,
    original_filename: str,
    max_duration_sec: int = 60,
    bar_seed: Optional[tuple[float, float]] = None,
) -> MovementEvidence:
    if not MODEL_PATH.exists():
        raise RuntimeError(f"MediaPipe pose model missing at {MODEL_PATH}")

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError("Unable to open uploaded video file.")

    fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
    if fps <= 1.0 or fps > 240.0:
        fps = 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

    if width == 0 or height == 0:
        cap.release()
        raise ValueError("Uploaded video has invalid dimensions (0x0).")

    duration_sec = total_frames / fps if total_frames > 0 else 0.0
    if duration_sec > max_duration_sec:
        cap.release()
        raise ValueError(
            f"Video duration ({duration_sec:.1f}s) exceeds the {max_duration_sec}s limit."
        )

    # Downsample very high-FPS videos to ~30 fps for fast analysis while keeping exact timestamps
    step = max(1, int(round(fps / 30.0)))
    effective_fps = fps / step

    base_options = mp_python.BaseOptions(model_asset_path=str(MODEL_PATH))
    options = mp_vision.PoseLandmarkerOptions(
        base_options=base_options,
        running_mode=mp_vision.RunningMode.VIDEO,
        num_poses=1,
        min_pose_detection_confidence=0.45,
        min_pose_presence_confidence=0.45,
        min_tracking_confidence=0.45,
    )

    frames_out: list[FrameTracking] = []
    prev_gray: Optional[np.ndarray] = None
    bar_pt_px: Optional[np.ndarray] = None
    bar_track_source: Literal["observed", "estimated", "occluded"] = "occluded"
    bar_observed_frames = 0
    pose_detected_frames = 0
    locked_side: Optional[Literal["left", "right"]] = None

    if bar_seed is not None:
        bar_pt_px = np.array(
            [[[bar_seed[0] * width, bar_seed[1] * height]]], dtype=np.float32
        )
        bar_track_source = "observed"

    with mp_vision.PoseLandmarker.create_from_options(options) as landmarker:
        raw_idx = 0
        while True:
            ret, frame_bgr = cap.read()
            if not ret:
                break
            if raw_idx % step != 0:
                raw_idx += 1
                continue

            ts_sec = raw_idx / fps
            ts_ms = int(round(ts_sec * 1000))
            gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
            rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
            mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

            result = landmarker.detect_for_video(mp_img, ts_ms)

            ft = FrameTracking(
                frame_index=len(frames_out),
                timestamp_sec=round(ts_sec, 3),
            )

            if result.pose_landmarks:
                lms = result.pose_landmarks[0]
                pose_detected_frames += 1

                if locked_side is None:
                    l_vis = float(
                        np.mean([lms[i].visibility for i in (11, 23, 25, 27)])
                    )
                    r_vis = float(
                        np.mean([lms[i].visibility for i in (12, 24, 26, 28)])
                    )
                    locked_side = "left" if l_vis >= r_vis else "right"

                idx_map = LEFT_IDX if locked_side == "left" else RIGHT_IDX
                ft.ear = _to_point(lms[idx_map["ear"]])
                ft.shoulder = _to_point(lms[idx_map["shoulder"]])
                ft.hip = _to_point(lms[idx_map["hip"]])
                ft.knee = _to_point(lms[idx_map["knee"]])
                ft.ankle = _to_point(lms[idx_map["ankle"]])
                ft.heel = _to_point(lms[idx_map["heel"]])
                ft.toe = _to_point(lms[idx_map["toe"]])

                if ft.heel and ft.toe:
                    ft.facing = "right" if ft.toe.x >= ft.heel.x else "left"
                    ft.midfoot = Point2D(
                        x=round((ft.heel.x + ft.toe.x) / 2.0, 4),
                        y=round((ft.heel.y + ft.toe.y) / 2.0, 4),
                        confidence=round(min(ft.heel.confidence, ft.toe.confidence) * 0.9, 3),
                        source="estimated",
                    )

                if ft.hip and ft.shoulder:
                    ft.back_angle_deg = _back_angle_from_horizontal(ft.hip, ft.shoulder)
                if ft.hip and ft.knee and ft.ankle:
                    ft.knee_angle_deg = _angle_between_3pts(ft.hip, ft.knee, ft.ankle)
                if ft.shoulder and ft.hip and ft.knee:
                    ft.hip_angle_deg = _angle_between_3pts(ft.shoulder, ft.hip, ft.knee)

            # Barbell tracking (Optical Flow + HoughCircle anchor near shoulder)
            if ft.shoulder is not None:
                sx_px = ft.shoulder.x * width
                sy_px = ft.shoulder.y * height

                if bar_pt_px is not None and prev_gray is not None:
                    next_pts, status, _ = cv2.calcOpticalFlowPyrLK(
                        prev_gray,
                        gray,
                        bar_pt_px,
                        None,
                        winSize=(25, 25),
                        maxLevel=3,
                    )
                    if status is not None and int(status[0][0]) == 1:
                        nx, ny = float(next_pts[0][0][0]), float(next_pts[0][0][1])
                        # Sanity check: bar shouldn't teleport far from shoulder
                        if math.hypot(nx - sx_px, ny - sy_px) < height * 0.25:
                            bar_pt_px = next_pts
                        else:
                            bar_pt_px = None
                    else:
                        bar_pt_px = None

                if bar_pt_px is None:
                    detected = _detect_bar_circle_near_shoulder(
                        gray, (sx_px, sy_px), height, width
                    )
                    if detected is not None:
                        bar_pt_px = np.array(
                            [[[detected[0], detected[1]]]], dtype=np.float32
                        )
                        bar_track_source = "observed"

                if bar_pt_px is not None:
                    bx = float(np.clip(bar_pt_px[0][0][0] / width, 0.0, 1.0))
                    by = float(np.clip(bar_pt_px[0][0][1] / height, 0.0, 1.0))
                    ft.barbell = Point2D(
                        x=round(bx, 4),
                        y=round(by, 4),
                        confidence=0.82 if bar_track_source == "observed" else 0.45,
                        source=bar_track_source,
                    )
                    if bar_track_source == "observed":
                        bar_observed_frames += 1
                else:
                    # Honest fallback: mark as estimated shoulder-region proxy with low confidence
                    ft.barbell = Point2D(
                        x=ft.shoulder.x,
                        y=ft.shoulder.y,
                        confidence=0.35,
                        source="estimated",
                    )

            prev_gray = gray
            frames_out.append(ft)
            raw_idx += 1

    cap.release()

    analyzed_n = len(frames_out)
    if analyzed_n == 0:
        raise ValueError("No frames could be decoded from the uploaded video.")

    pose_rate = pose_detected_frames / analyzed_n
    bar_rate = bar_observed_frames / analyzed_n

    # Majority facing direction
    facings = [f.facing for f in frames_out if f.facing != "unknown"]
    overall_facing: Literal["left", "right", "unknown"] = (
        max(set(facings), key=facings.count) if facings else "unknown"
    )

    quality_warnings: list[str] = []
    if pose_rate < 0.70:
        quality_warnings.append(
            f"Low pose detection rate ({pose_rate:.0%}) — partial framing or occlusion detected."
        )
    if bar_rate < 0.40:
        quality_warnings.append(
            f"Barbell plate/sleeve circle was only directly observed in {bar_rate:.0%} of frames; remaining frames use an estimated shoulder-region proxy."
        )

    # MediaPipe can extrapolate feet just outside the frame while still reporting
    # high confidence. Treat repeated bottom-edge foot points as cropped evidence.
    boundary_foot_frames = sum(
        1
        for frame in frames_out
        if (
            (frame.heel and frame.heel.source == "observed" and frame.heel.y >= 0.985)
            or (frame.toe and frame.toe.source == "observed" and frame.toe.y >= 0.985)
        )
    )
    feet_cropped = boundary_foot_frames >= max(3, int(analyzed_n * 0.25))
    if feet_cropped:
        quality_warnings.append(
            "Foot landmarks repeatedly touch the bottom image boundary; feet may be cropped."
        )

    rep_ranges = _segment_reps(frames_out, effective_fps)
    reps_out: list[RepSummary] = []

    # Baseline heel y from standing frames
    all_heel_ys = [f.heel.y for f in frames_out if f.heel and f.heel.source == "observed"]
    baseline_heel_y = float(np.median(all_heel_ys)) if all_heel_ys else None

    for idx_rep, (s_i, b_i, e_i) in enumerate(rep_ranges, start=1):
        rep_frames = frames_out[s_i : e_i + 1]
        bf = frames_out[b_i]
        warnings: list[str] = []
        if feet_cropped:
            warnings.append(
                "Feet may be cropped at the bottom image boundary; foot-dependent checks are unreliable."
            )

        # Depth
        depth_delta: Optional[float] = None
        depth_hint = "cannot_assess"
        if bf.hip and bf.knee and bf.hip.source != "occluded" and bf.knee.source != "occluded":
            depth_delta = round(bf.hip.y - bf.knee.y, 4)
            depth_hint = "below_parallel" if depth_delta > 0 else "above_parallel"
        else:
            warnings.append("Hip or knee landmark occluded at bottom position.")

        # Bottom pause duration (frames within 1.5% y of bottom)
        bottom_pause_sec = 0.0
        if bf.hip:
            pause_frames = sum(
                1
                for f in rep_frames
                if f.hip and abs(f.hip.y - bf.hip.y) <= 0.015
            )
            bottom_pause_sec = round(pause_frames / effective_fps, 2)

        # Back angles
        back_angles = [f.back_angle_deg for f in rep_frames if f.back_angle_deg is not None]
        min_ba = min(back_angles) if back_angles else None
        max_ba = max(back_angles) if back_angles else None

        # Knee forward of toe
        knee_toe: Optional[float] = None
        if not feet_cropped and bf.knee and bf.toe and overall_facing != "unknown":
            sign = 1.0 if overall_facing == "right" else -1.0
            knee_toe = round((bf.knee.x - bf.toe.x) * sign, 4)

        # Bar drift & midfoot offset
        obs_bars = [f.barbell for f in rep_frames if f.barbell and f.barbell.source == "observed"]
        bar_drift: Optional[float] = None
        bar_midfoot_off: Optional[float] = None
        if len(obs_bars) >= max(3, int(len(rep_frames) * 0.4)):
            xs = [b.x for b in obs_bars]
            bar_drift = round(max(xs) - min(xs), 4)
            paired = [
                (f.barbell.x, f.midfoot.x)
                for f in rep_frames
                if f.barbell and f.barbell.source == "observed" and f.midfoot
            ]
            if paired and overall_facing != "unknown" and not feet_cropped:
                sign = 1.0 if overall_facing == "right" else -1.0
                bar_midfoot_off = round(
                    float(np.mean([(bx - mx) * sign for bx, mx in paired])), 4
                )
        else:
            warnings.append("Direct barbell tracking unavailable for most of this rep (estimated proxy used in overlay).")

        # Heel lift
        heel_lift: Optional[bool] = None
        if baseline_heel_y is not None and not feet_cropped:
            rep_heels = [f.heel.y for f in rep_frames if f.heel and f.heel.source == "observed"]
            if rep_heels:
                heel_lift = bool((baseline_heel_y - min(rep_heels)) > 0.015)

        # Hip drive (first 35% of ascent: compare shoulder rise vs hip rise)
        ascent_len = e_i - b_i
        ascent_ratio: Optional[float] = None
        if ascent_len >= 4:
            early_end = b_i + max(2, int(ascent_len * 0.35))
            f0, f1 = frames_out[b_i], frames_out[early_end]
            if f0.hip and f1.hip and f0.shoulder and f1.shoulder:
                hip_rise = f0.hip.y - f1.hip.y
                sh_rise = f0.shoulder.y - f1.shoulder.y
                if abs(hip_rise) > 0.005:
                    ascent_ratio = round(sh_rise / hip_rise, 2)

        reps_out.append(
            RepSummary(
                rep_number=idx_rep,
                start_sec=frames_out[s_i].timestamp_sec,
                start_frame=s_i,
                bottom_sec=bf.timestamp_sec,
                bottom_frame=b_i,
                end_sec=frames_out[e_i].timestamp_sec,
                end_frame=e_i,
                bottom_pause_sec=bottom_pause_sec,
                depth_hip_minus_knee_norm=depth_delta,
                depth_status_hint=depth_hint,
                bottom_back_angle_deg=bf.back_angle_deg,
                min_back_angle_deg=min_ba,
                max_back_angle_deg=max_ba,
                knee_ahead_of_toe_norm=knee_toe,
                bar_horizontal_drift_norm=bar_drift,
                bar_vs_midfoot_offset_norm=bar_midfoot_off,
                heel_lift_detected=heel_lift,
                ascent_chest_rise_vs_hip_ratio=ascent_ratio,
                tracking_warnings=warnings,
            )
        )

    return MovementEvidence(
        metadata=VideoMetadata(
            filename=original_filename,
            width=width,
            height=height,
            fps=round(effective_fps, 2),
            total_frames=total_frames,
            duration_sec=round(duration_sec, 2),
            analyzed_frames=analyzed_n,
            facing_direction=overall_facing,
            pose_detection_rate=round(pose_rate, 3),
            bar_tracking_rate=round(bar_rate, 3),
            quality_warnings=quality_warnings,
        ),
        reps=reps_out,
        frames=frames_out,
    )
