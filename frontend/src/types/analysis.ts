export type PointSource = "observed" | "estimated" | "occluded";

export interface Point2D {
  x: number;
  y: number;
  confidence: number;
  source: PointSource;
}

export interface FrameTracking {
  frame_index: number;
  timestamp_sec: number;
  facing: "left" | "right" | "unknown";
  shoulder: Point2D | null;
  hip: Point2D | null;
  knee: Point2D | null;
  ankle: Point2D | null;
  heel: Point2D | null;
  toe: Point2D | null;
  ear: Point2D | null;
  midfoot: Point2D | null;
  barbell: Point2D | null;
  back_angle_deg: number | null;
  knee_angle_deg: number | null;
  hip_angle_deg: number | null;
}

export interface RepSummary {
  rep_number: number;
  start_sec: number;
  start_frame: number;
  bottom_sec: number;
  bottom_frame: number;
  end_sec: number;
  end_frame: number;
  bottom_pause_sec: number;
  depth_hip_minus_knee_norm: number | null;
  depth_status_hint: string;
  bottom_back_angle_deg: number | null;
  min_back_angle_deg: number | null;
  max_back_angle_deg: number | null;
  knee_ahead_of_toe_norm: number | null;
  bar_horizontal_drift_norm: number | null;
  bar_vs_midfoot_offset_norm: number | null;
  heel_lift_detected: boolean | null;
  ascent_chest_rise_vs_hip_ratio: number | null;
  tracking_warnings: string[];
}

export interface VideoMetadata {
  filename: string;
  width: number;
  height: number;
  fps: number;
  total_frames: number;
  duration_sec: number;
  analyzed_frames: number;
  facing_direction: "left" | "right" | "unknown";
  pose_detection_rate: number;
  bar_tracking_rate: number;
  quality_warnings: string[];
}

export interface MovementEvidence {
  metadata: VideoMetadata;
  reps: RepSummary[];
  frames: FrameTracking[];
}

export interface CriterionFinding {
  rep_number: number;
  criterion: string;
  source_citation: string;
  result: "meets standard" | "does not meet standard" | "cannot assess";
  timestamp_sec: number | null;
  frame_index: number | null;
  observed_measurement: string;
  explanation: string;
  actionable_feedback: string;
  uncertainty: string;
}

export interface SkillAssessment {
  overall_summary: string;
  skill_version: string;
  assessable_summary: string;
  unassessable_note: string;
  findings: CriterionFinding[];
  used_fallback: boolean;
  provider_used: "gemini" | "ollama" | "deterministic_fallback" | "unknown";
  fallback_reason: string | null;
}

export interface AnalysisResponse {
  job_id: string;
  status: "completed" | "failed";
  evidence: MovementEvidence;
  assessment: SkillAssessment;
}

export interface LLMProviderSettings {
  provider: "gemini" | "ollama";
  gemini_configured: boolean;
  gemini_model: string;
  ollama_model: string;
}
