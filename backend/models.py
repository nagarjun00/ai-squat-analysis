from typing import Literal, Optional
from pydantic import BaseModel, Field


class Point2D(BaseModel):
    """Normalized [0..1] image coordinate with explicit provenance."""
    x: float
    y: float
    confidence: float = Field(ge=0.0, le=1.0)
    source: Literal["observed", "estimated", "occluded"] = "observed"


class FrameTracking(BaseModel):
    """Per-frame landmarks, barbell position, and derived angles."""
    frame_index: int
    timestamp_sec: float
    facing: Literal["left", "right", "unknown"] = "unknown"
    shoulder: Optional[Point2D] = None
    hip: Optional[Point2D] = None
    knee: Optional[Point2D] = None
    ankle: Optional[Point2D] = None
    heel: Optional[Point2D] = None
    toe: Optional[Point2D] = None
    ear: Optional[Point2D] = None
    midfoot: Optional[Point2D] = None  # Always 'estimated' from heel & toe
    barbell: Optional[Point2D] = None
    back_angle_deg: Optional[float] = None
    knee_angle_deg: Optional[float] = None
    hip_angle_deg: Optional[float] = None


class RepSummary(BaseModel):
    """Biomechanical summary for a single detected squat repetition."""
    rep_number: int
    start_sec: float
    start_frame: int
    bottom_sec: float
    bottom_frame: int
    end_sec: float
    end_frame: int
    bottom_pause_sec: float
    depth_hip_minus_knee_norm: Optional[float] = None  # Positive = hip below knee in image y
    depth_status_hint: str = "unknown"
    bottom_back_angle_deg: Optional[float] = None
    min_back_angle_deg: Optional[float] = None
    max_back_angle_deg: Optional[float] = None
    knee_ahead_of_toe_norm: Optional[float] = None
    bar_horizontal_drift_norm: Optional[float] = None
    bar_vs_midfoot_offset_norm: Optional[float] = None
    heel_lift_detected: Optional[bool] = None
    ascent_chest_rise_vs_hip_ratio: Optional[float] = None
    tracking_warnings: list[str] = Field(default_factory=list)


class VideoMetadata(BaseModel):
    filename: str
    width: int
    height: int
    fps: float
    total_frames: int
    duration_sec: float
    analyzed_frames: int
    facing_direction: Literal["left", "right", "unknown"] = "unknown"
    pose_detection_rate: float
    bar_tracking_rate: float
    quality_warnings: list[str] = Field(default_factory=list)


class MovementEvidence(BaseModel):
    metadata: VideoMetadata
    reps: list[RepSummary]
    frames: list[FrameTracking]


class CriterionFinding(BaseModel):
    rep_number: int
    criterion: str
    source_citation: str
    result: Literal["meets standard", "does not meet standard", "cannot assess"]
    timestamp_sec: Optional[float] = None
    frame_index: Optional[int] = None
    observed_measurement: str
    explanation: str
    actionable_feedback: str
    uncertainty: str


class SkillAssessment(BaseModel):
    overall_summary: str
    skill_version: str
    assessable_summary: str
    unassessable_note: str
    findings: list[CriterionFinding]
    used_fallback: bool = False
    provider_used: Literal["gemini", "ollama", "deterministic_fallback", "unknown"] = "unknown"
    fallback_reason: Optional[str] = None


class AnalysisResponse(BaseModel):
    job_id: str
    status: Literal["completed", "failed"]
    evidence: MovementEvidence
    assessment: SkillAssessment
