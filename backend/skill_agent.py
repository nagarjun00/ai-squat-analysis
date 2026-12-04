import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from google import genai
from google.genai import types

from models import CriterionFinding, MovementEvidence, SkillAssessment

load_dotenv(override=True)


DEFAULT_SKILL_PATH = Path(__file__).resolve().parent.parent / "skills" / "squat_standards.md"

PER_REP_CRITERIA = {
    "Squat Depth (Below Parallel)",
    "Barbell Path Verticality & Balance Over Midfoot",
    "Back Angle (Torso Inclination)",
    "Hip Drive & Ascent Mechanics",
    "Knee Forward Travel Relative to Toes",
    "Bottom Turnaround (Stretch Reflex / No Pause)",
    "Feet Flat on Floor (Heels Down)",
    "Eye Gaze & Head/Neck Position",
    "Back Rigidity (Lumbar & Thoracic Extension)",
    "Low-Bar Placement (Below Spine of Scapula)",
}
SET_LEVEL_CRITERIA = {
    "Unracking & Racking Safety",
    "Stance Width (Heels Shoulder-Width Apart)",
    "Toe-Out Angle & Knees Tracking Parallel to Feet",
    "Grip Width, Symmetry, Thumbs-on-Top & Wrist Alignment",
    "Breathing / Valsalva Bracing",
}


def _validate_skill_assessment(
    assessment: SkillAssessment, evidence: MovementEvidence
) -> Optional[str]:
    """Reject incomplete or ungrounded LLM output before it reaches the UI."""
    by_rep: dict[int, set[str]] = {}
    reps_by_number = {rep.rep_number: rep for rep in evidence.reps}
    for finding in assessment.findings:
        if not finding.source_citation.strip():
            return f"{finding.criterion} is missing a source citation"
        if not finding.observed_measurement.strip() or not finding.uncertainty.strip():
            return f"{finding.criterion} is missing evidence or uncertainty"
        if finding.rep_number > 0 and (
            finding.timestamp_sec is None or finding.frame_index is None
        ):
            # A criterion can honestly be unassessable because its visual target is
            # occluded. Attach the detected rep bottom as a navigation anchor rather
            # than rejecting the entire otherwise-grounded assessment.
            if finding.result == "cannot assess" and finding.rep_number in reps_by_number:
                rep = reps_by_number[finding.rep_number]
                finding.timestamp_sec = rep.bottom_sec
                finding.frame_index = rep.bottom_frame
            else:
                return f"{finding.criterion} is missing frame evidence"
        by_rep.setdefault(finding.rep_number, set()).add(finding.criterion)

    for rep in evidence.reps:
        missing = PER_REP_CRITERIA - by_rep.get(rep.rep_number, set())
        if missing:
            return f"rep {rep.rep_number} is missing criteria: {', '.join(sorted(missing))}"
    return None


def _add_missing_set_level_findings(
    assessment: SkillAssessment, evidence: MovementEvidence, skill_version: str
) -> None:
    """Add deterministic camera-scope findings that are independent of LLM judgment."""
    for finding in assessment.findings:
        if finding.criterion == "Unracking & Racking Safety (Set-Level)":
            finding.criterion = "Unracking & Racking Safety"
    existing = {f.criterion for f in assessment.findings if f.rep_number == 0}
    if SET_LEVEL_CRITERIA.issubset(existing):
        return
    fallback = _deterministic_fallback_assessment(
        evidence, skill_version, "Set-level camera-scope findings added automatically"
    )
    assessment.findings.extend(
        finding
        for finding in fallback.findings
        if finding.rep_number == 0 and finding.criterion not in existing
    )


def _apply_evidence_guardrails(
    assessment: SkillAssessment, evidence: MovementEvidence
) -> None:
    """Override LLM verdicts when CV evidence says a required visual target is cropped."""
    feet_cropped = any(
        "Foot landmarks repeatedly touch the bottom image boundary" in warning
        for warning in evidence.metadata.quality_warnings
    )
    if not feet_cropped:
        return

    foot_dependent = {
        "Barbell Path Verticality & Balance Over Midfoot",
        "Knee Forward Travel Relative to Toes",
        "Feet Flat on Floor (Heels Down)",
    }
    for finding in assessment.findings:
        if finding.criterion not in foot_dependent:
            continue
        finding.result = "cannot assess"
        finding.observed_measurement = "N/A - feet are cropped at the lower image boundary."
        finding.explanation = (
            "Cannot verify this criterion because the foot, toe, heel, or estimated midfoot "
            "is not reliably visible in the frame."
        )
        finding.actionable_feedback = "Record the full shoe and floor contact area in frame."
        finding.uncertainty = (
            "Pose landmarks at the image boundary can be extrapolated even when the foot is cropped."
        )


def load_skill_text(skill_path: Optional[str] = None) -> tuple[str, str]:
    """Load the external squat standards skill file dynamically from disk."""
    path = Path(skill_path or os.getenv("SKILL_PATH", str(DEFAULT_SKILL_PATH)))
    if not path.is_absolute():
        path = (Path(__file__).resolve().parent / path).resolve()
    if not path.exists():
        raise FileNotFoundError(f"Agent skill file not found at: {path}")
    text = path.read_text(encoding="utf-8")
    version = "1.0.0"
    for line in text.splitlines()[:15]:
        if "**Version**:" in line:
            version = line.split("**Version**:", 1)[1].strip()
            break
    return text, version


def _build_compact_evidence_payload(evidence: MovementEvidence) -> dict:
    """Summarize movement evidence for the LLM without sending thousands of raw frames."""
    return {
        "metadata": evidence.metadata.model_dump(),
        "reps": [r.model_dump() for r in evidence.reps],
        "note": (
            "Coordinate conventions: normalized [0..1] image space where y increases downward. "
            "depth_hip_minus_knee_norm > 0 means hip landmark is lower in the image (deeper) than knee landmark. "
            "back_angle_deg is angle between torso (hip->shoulder) and horizontal floor (0=horizontal, 90=vertical). "
            "bar_vs_midfoot_offset_norm is signed horizontal offset in facing direction (+ = forward of midfoot, - = behind midfoot)."
        ),
    }


def _legacy_threshold_fallback_do_not_use(
    evidence: MovementEvidence, skill_version: str, reason: str
) -> SkillAssessment:
    """Transparent fallback when no LLM API key is configured or API call fails."""
    findings: list[CriterionFinding] = []
    for rep in evidence.reps:
        # 1. Depth
        if rep.depth_hip_minus_knee_norm is None:
            depth_res = "cannot assess"
            depth_obs = "Hip or knee landmark occluded/missing at bottom."
            depth_exp = "Cannot verify depth because hip or knee landmark visibility was insufficient."
        elif rep.depth_hip_minus_knee_norm > 0.0:
            depth_res = "meets standard"
            depth_obs = f"Hip landmark {rep.depth_hip_minus_knee_norm:.3f} (norm) below knee landmark at {rep.bottom_sec:.2f}s."
            depth_exp = "Hip joint dropped below the level of the top of the patella proxy at the bottom position."
        else:
            depth_res = "does not meet standard"
            depth_obs = f"Hip landmark {abs(rep.depth_hip_minus_knee_norm):.3f} (norm) above knee landmark at {rep.bottom_sec:.2f}s."
            depth_exp = "Hip joint did not drop below parallel with the top of the patella proxy."

        findings.append(
            CriterionFinding(
                rep_number=rep.rep_number,
                criterion="Squat Depth (Below Parallel)",
                source_citation="Ref p. 2 (Figure 2-1), Ref p. 15, Ref p. 17 (Figure 2-10)",
                result=depth_res,
                timestamp_sec=rep.bottom_sec,
                frame_index=rep.bottom_frame,
                observed_measurement=depth_obs,
                explanation=depth_exp,
                actionable_feedback=(
                    "Maintain full depth below parallel by setting heels shoulder-width, toes ~30 deg out, and shoving knees out."
                    if depth_res != "meets standard"
                    else "Depth meets the full-squat standard; keep reaching below parallel consistently."
                ),
                uncertainty="Pose hip landmark estimates the greater trochanter rather than exact shorts crease; camera perspective may shift apparent parallel slightly.",
            )
        )

        # 2. Bar Path & Midfoot
        if rep.bar_horizontal_drift_norm is None:
            bar_res = "cannot assess"
            bar_obs = "Barbell tracking lost or occluded."
            bar_exp = "Barbell center could not be tracked reliably across this repetition."
        elif rep.bar_horizontal_drift_norm <= 0.06:
            bar_res = "meets standard"
            bar_obs = f"Horizontal bar drift {rep.bar_horizontal_drift_norm:.3f} (norm)."
            bar_exp = "Barbell traveled along a near-vertical path over the base of support."
        else:
            bar_res = "does not meet standard"
            bar_obs = f"Horizontal bar drift {rep.bar_horizontal_drift_norm:.3f} (norm)."
            bar_exp = "Barbell exhibited noticeable horizontal drift away from a straight vertical line."

        findings.append(
            CriterionFinding(
                rep_number=rep.rep_number,
                criterion="Barbell Path Verticality & Balance Over Midfoot",
                source_citation="Ref p. 6–7 (Figure 2-3), Ref p. 8–12 (Figures 2-4 to 2-7)",
                result=bar_res,
                timestamp_sec=rep.bottom_sec,
                frame_index=rep.bottom_frame,
                observed_measurement=bar_obs,
                explanation=bar_exp,
                actionable_feedback="Keep the barbell balanced directly over the midfoot throughout descent and ascent.",
                uncertainty="2D barbell tracking can be affected by plate occlusion or rack uprights; midfoot is estimated as the midpoint of heel and toe landmarks.",
            )
        )

        # 3. Back Angle
        if rep.bottom_back_angle_deg is None:
            back_res = "cannot assess"
            back_obs = "Shoulder or hip landmark missing at bottom."
            back_exp = "Torso inclination could not be computed due to low landmark visibility."
        elif 30.0 <= rep.bottom_back_angle_deg <= 60.0:
            back_res = "meets standard"
            back_obs = f"Bottom back angle {rep.bottom_back_angle_deg:.1f}° from horizontal."
            back_exp = "Torso inclination is non-vertical and consistent with the ~45° low-bar reference."
        else:
            back_res = "does not meet standard"
            back_obs = f"Bottom back angle {rep.bottom_back_angle_deg:.1f}° from horizontal."
            back_exp = "Back angle appears overly vertical (>60°) or overly horizontal (<30°) relative to the ~45° low-bar reference."

        findings.append(
            CriterionFinding(
                rep_number=rep.rep_number,
                criterion="Back Angle (Torso Inclination)",
                source_citation="Ref p. 9 (Figure 2-5), Ref p. 22 (Figure 2-13), Ref p. 35",
                result=back_res,
                timestamp_sec=rep.bottom_sec,
                frame_index=rep.bottom_frame,
                observed_measurement=back_obs,
                explanation=back_exp,
                actionable_feedback="Sit hips back and incline torso (~45° reference) with chest lifted and back held rigid.",
                uncertainty="Note: the reference document cites ~45° as a descriptive guide rather than a rigid numeric cutoff.",
            )
        )

    # Unassessable side-view criteria
    findings.append(
        CriterionFinding(
            rep_number=0,
            criterion="Stance Width, Toe-Out Angle & Knee Tracking",
            source_citation="Ref p. 19–21 (Figure 2-12), Ref p. 35",
            result="cannot assess",
            timestamp_sec=None,
            frame_index=None,
            observed_measurement="N/A - not visible from 2D side view",
            explanation="Heel-to-heel width, 30° toe-out angle, and lateral knee tracking require a front or rear camera view.",
            actionable_feedback="Record an additional front/45° angle if you want stance width and knees-out tracking verified.",
            uncertainty="Single side-view camera cannot observe mediolateral (left-right) alignment.",
        )
    )

    return SkillAssessment(
        overall_summary=(
            f"Analyzed {len(evidence.reps)} repetition(s). "
            f"[Fallback mode active: {reason}]"
        ),
        skill_version=skill_version,
        assessable_summary="Evaluated depth, barbell path, and back angle from side-view landmarks.",
        unassessable_note="Stance width, toe-out/knees-out tracking, grip symmetry, and breathing cannot be assessed from a side-view video.",
        findings=findings,
        used_fallback=True,
        provider_used="deterministic_fallback",
    )


def _deterministic_fallback_assessment(
    evidence: MovementEvidence, skill_version: str, reason: str
) -> SkillAssessment:
    """Conservative fallback: never create form thresholds absent from the skill."""
    findings: list[CriterionFinding] = []

    def cannot_assess(
        rep_number: int,
        criterion: str,
        citation: str,
        timestamp: float | None,
        frame: int | None,
        observed: str,
        feedback: str,
        uncertainty: str,
    ) -> None:
        findings.append(
            CriterionFinding(
                rep_number=rep_number,
                criterion=criterion,
                source_citation=citation,
                result="cannot assess",
                timestamp_sec=timestamp,
                frame_index=frame,
                observed_measurement=observed,
                explanation=(
                    "Measurement recorded, but fallback mode cannot make a pass/fail "
                    "decision without applying an undocumented numeric threshold."
                ),
                actionable_feedback=feedback,
                uncertainty=uncertainty,
            )
        )

    for rep in evidence.reps:
        if rep.depth_hip_minus_knee_norm is None:
            depth_result = "cannot assess"
            depth_observed = "Hip or knee landmark is missing or occluded at the bottom."
            depth_explanation = "Depth cannot be verified because the required landmarks are unavailable."
        elif rep.depth_hip_minus_knee_norm > 0:
            depth_result = "meets standard"
            depth_observed = (
                f"Hip landmark is {rep.depth_hip_minus_knee_norm:.3f} normalized image units "
                f"below the knee landmark at {rep.bottom_sec:.2f}s."
            )
            depth_explanation = "The hip proxy is below the patella proxy at the bottom position."
        else:
            depth_result = "does not meet standard"
            depth_observed = (
                f"Hip landmark is {abs(rep.depth_hip_minus_knee_norm):.3f} normalized image units "
                f"above the knee landmark at {rep.bottom_sec:.2f}s."
            )
            depth_explanation = "The hip proxy is not below the patella proxy at the bottom position."

        findings.append(
            CriterionFinding(
                rep_number=rep.rep_number,
                criterion="Squat Depth (Below Parallel)",
                source_citation="Ref p. 2 (Figure 2-1), Ref p. 15, Ref p. 17 (Figure 2-10)",
                result=depth_result,
                timestamp_sec=rep.bottom_sec,
                frame_index=rep.bottom_frame,
                observed_measurement=depth_observed,
                explanation=depth_explanation,
                actionable_feedback="Reach full depth below parallel while keeping the knees and hips visible to the camera.",
                uncertainty="The pose hip point is an anatomical proxy, not the exact shorts-crease landmark in the reference.",
            )
        )

        cannot_assess(
            rep.rep_number,
            "Barbell Path Verticality & Balance Over Midfoot",
            "Ref p. 6-7 (Figure 2-3), Ref p. 8-12 (Figures 2-4 to 2-7)",
            rep.bottom_sec,
            rep.bottom_frame,
            "Barbell tracking lost or occluded."
            if rep.bar_horizontal_drift_norm is None
            else f"Horizontal bar drift: {rep.bar_horizontal_drift_norm:.3f} normalized image units; mean bar-to-midfoot offset: {rep.bar_vs_midfoot_offset_norm!r}.",
            "Keep the barbell balanced directly over the midfoot through the full range of motion.",
            "The reference supplies no allowed drift tolerance, and midfoot is an estimated heel-to-toe midpoint.",
        )
        cannot_assess(
            rep.rep_number,
            "Back Angle (Torso Inclination)",
            "Ref p. 9 (Figure 2-5), Ref p. 22 (Figure 2-13), Ref p. 35",
            rep.bottom_sec,
            rep.bottom_frame,
            "Shoulder or hip landmark missing at bottom."
            if rep.bottom_back_angle_deg is None
            else f"Bottom torso angle: {rep.bottom_back_angle_deg:.1f} degrees from horizontal.",
            "Sit hips back, keep the chest lifted, and maintain a stable low-bar torso angle.",
            "About 45 degrees is a document reference, not a rigid pass/fail band.",
        )
        cannot_assess(
            rep.rep_number,
            "Hip Drive & Ascent Mechanics",
            "Ref p. 1, Ref p. 22-23 (Figure 2-14), Ref p. 32, Ref p. 35",
            rep.bottom_sec,
            rep.bottom_frame,
            "Early-ascent shoulder-to-hip rise ratio unavailable."
            if rep.ascent_chest_rise_vs_hip_ratio is None
            else f"Early-ascent shoulder-to-hip rise ratio: {rep.ascent_chest_rise_vs_hip_ratio:.2f}.",
            "Drive the hips straight up out of the bottom; do not lift the chest first.",
            "The document provides qualitative movement cues, not a ratio that supports deterministic classification.",
        )
        cannot_assess(
            rep.rep_number,
            "Knee Forward Travel Relative to Toes",
            "Ref p. 17, Ref p. 22 (Figure 2-13)",
            rep.bottom_sec,
            rep.bottom_frame,
            "Knee-to-toe offset unavailable."
            if rep.knee_ahead_of_toe_norm is None
            else f"Knee-to-toe offset: {rep.knee_ahead_of_toe_norm:.3f} normalized image units.",
            "Sit the hips back and avoid letting the knees slide excessively forward.",
            "The document says 'just a little' forward and gives no numeric tolerance; toe location is also a pose proxy.",
        )
        cannot_assess(
            rep.rep_number,
            "Bottom Turnaround (Stretch Reflex / No Pause)",
            "Ref p. 2-3, Ref p. 16, Ref p. 32",
            rep.bottom_sec,
            rep.bottom_frame,
            f"Frames near the bottom position span {rep.bottom_pause_sec:.2f}s.",
            "Descend to full depth and rebound immediately by driving the hips straight up.",
            "Frame sampling cannot establish a document-defined pause duration without an invented threshold.",
        )
        cannot_assess(
            rep.rep_number,
            "Feet Flat on Floor (Heels Down)",
            "Ref p. 22 (Figure 2-13)",
            rep.bottom_sec,
            rep.bottom_frame,
            "Heel-lift signal unavailable."
            if rep.heel_lift_detected is None
            else f"Pipeline heel-lift signal: {rep.heel_lift_detected}.",
            "Keep the feet flat and the weight balanced over the midfoot.",
            "The heel-lift signal is a pose-derived heuristic and requires visual review before a form verdict.",
        )
        for criterion, citation, observed, feedback, uncertainty in (
            (
                "Eye Gaze & Head/Neck Position",
                "Ref p. 23-26 (Figures 2-15 and 2-16), Ref p. 35",
                "No reliable gaze or neck-orientation measurement is produced by the pipeline.",
                "Keep the chin slightly down and look at a point on the floor in front of you.",
                "A side-view pose trace cannot determine gaze reliably, and plates or arms may occlude the head.",
            ),
            (
                "Back Rigidity (Lumbar & Thoracic Extension)",
                "Ref p. 11, Ref p. 22, Ref p. 29, Ref p. 32 (Figure 2-22)",
                "No spinal-curvature measurement is produced by the pipeline.",
                "Keep the back tight and rigid through the repetition.",
                "Shoulder and hip points cannot reliably distinguish subtle lumbar or thoracic rounding.",
            ),
            (
                "Low-Bar Placement (Below Spine of Scapula)",
                "Ref p. 13, Ref p. 29-30 (Figures 2-19 and 2-20), Ref p. 35",
                "No bar-to-scapula contact measurement is produced by the pipeline.",
                "Place the bar below the spine of the scapula on the posterior deltoids.",
                "The required contact point is commonly occluded by plates and arms in a side view.",
            ),
        ):
            cannot_assess(rep.rep_number, criterion, citation, rep.bottom_sec, rep.bottom_frame, observed, feedback, uncertainty)

    cannot_assess(
        0,
        "Unracking & Racking Safety",
        "Ref p. 26-27, Ref p. 30-33 (Figure 2-21), Ref p. 35",
        None,
        None,
        "The pipeline does not determine whether the clip contains the unrack or rack sequence.",
        "Unrack with both feet under the bar, step back once, and walk forward into the uprights to rack.",
        "This set-level criterion requires visible rack footage and a dedicated safety review.",
    )
    for criterion, citation, explanation, feedback in (
        ("Stance Width (Heels Shoulder-Width Apart)", "Ref p. 19-21 (Figure 2-12), Ref p. 35", "Heel-to-heel width requires a front or rear camera view.", "Record a front or rear view to verify stance width."),
        ("Toe-Out Angle & Knees Tracking Parallel to Feet", "Ref p. 14, Ref p. 19-21 (Figures 2-12 and 2-13), Ref p. 33, Ref p. 35", "Toe angle and lateral knee tracking require a front or oblique camera view.", "Record a front or 45-degree view to verify toe-out and knees-out tracking."),
        ("Grip Width, Symmetry, Thumbs-on-Top & Wrist Alignment", "Ref p. 27-29 (Figures 2-17 and 2-18)", "Grip and wrist alignment are not reliably visible from this side-view trace.", "Record a rear or front view to verify grip and wrist position."),
        ("Breathing / Valsalva Bracing", "Ref p. 32", "Breathing and bracing cannot be verified from video alone.", "Confirm bracing technique verbally or with a coached recording."),
    ):
        cannot_assess(0, criterion, citation, None, None, "N/A - not assessable from a pure 2D side-view video.", feedback, explanation)

    return SkillAssessment(
        overall_summary=f"Analyzed {len(evidence.reps)} repetition(s). [Fallback mode active: {reason}]",
        skill_version=skill_version,
        assessable_summary="Depth is evaluated geometrically when landmarks are visible. Other measurements are reported without unsupported numeric pass/fail thresholds.",
        unassessable_note="Stance width, toe-out/knees-out tracking, grip symmetry, and breathing require another camera angle or non-visual evidence.",
        findings=findings,
        used_fallback=True,
        provider_used="deterministic_fallback",
        fallback_reason=reason,
    )


def _assess_with_ollama(prompt: str, skill_version: str) -> Optional[SkillAssessment]:
    """Call a free local Ollama model (no API key required) with structured JSON output."""
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    model = os.getenv("OLLAMA_MODEL", "llama3.1:8b").strip()
    timeout_sec = int(os.getenv("OLLAMA_TIMEOUT_SEC", "20"))
    schema_dict = SkillAssessment.model_json_schema()
    schema_hint = json.dumps(schema_dict, indent=2)

    system_msg = (
        "Respond ONLY with a single valid JSON object matching the SkillAssessment schema.\n"
        "Required top-level keys: overall_summary (string), skill_version (string), "
        "assessable_summary (string), unassessable_note (string), findings (array of objects), "
        "used_fallback (boolean).\n"
        "Do NOT wrap the response in a 'reps' key.\n\n"
        f"JSON Schema:\n{schema_hint}"
    )

    def _post_chat(fmt: object) -> str:
        req_body = json.dumps(
            {
                "model": model,
                "stream": False,
                "format": fmt,
                "messages": [
                    {"role": "system", "content": system_msg},
                    {"role": "user", "content": prompt},
                ],
                "options": {"temperature": 0.1},
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            f"{base_url}/api/chat",
            data=req_body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["message"]["content"]

    try:
        # Modern Ollama (>=0.5) enforces the JSON schema directly via grammar-constrained decoding
        content = _post_chat(schema_dict)
    except urllib.error.HTTPError as exc:
        if exc.code == 400:
            # Older Ollama versions only accept format="json"
            content = _post_chat("json")
        else:
            raise

    parsed = SkillAssessment.model_validate_json(content)
    parsed.skill_version = skill_version
    parsed.used_fallback = False
    return parsed


def assess_squat_with_skill(
    evidence: MovementEvidence,
    skill_path: Optional[str] = None,
    provider_override: Optional[str] = None,
) -> SkillAssessment:
    """Run the embedded AI agent grounded in the external squat_standards.md skill."""
    skill_text, skill_version = load_skill_text(skill_path)

    if not evidence.reps:
        return SkillAssessment(
            overall_summary="No complete squat repetitions were detected in the uploaded video.",
            skill_version=skill_version,
            assessable_summary="Insufficient repetition data.",
            unassessable_note="Ensure a full side-view squat repetition (descent, bottom, ascent) is visible in frame.",
            findings=[
                CriterionFinding(
                    rep_number=0,
                    criterion="Repetition Detection",
                    source_citation="Ref p. 2, Ref p. 15",
                    result="cannot assess",
                    timestamp_sec=0.0,
                    frame_index=0,
                    observed_measurement=f"Pose detection rate: {evidence.metadata.pose_detection_rate:.0%}",
                    explanation="Could not segment a complete descent-to-ascent squat cycle.",
                    actionable_feedback="Upload a clear side-view video with the full body visible from head to shoes.",
                    uncertainty="; ".join(evidence.metadata.quality_warnings) or "No clear vertical hip cycle detected.",
                )
            ],
            used_fallback=False,
        )

    provider = (provider_override or os.getenv("LLM_PROVIDER", "auto")).strip().lower()
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    has_gemini = bool(api_key and api_key != "your_gemini_api_key_here")

    model_name = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite").strip()
    payload = _build_compact_evidence_payload(evidence)

    prompt = (
        "You are an AI biomechanics coach embedded in a barbell squat analysis application.\n"
        "Follow the SKILL INSTRUCTIONS below strictly. Do NOT invent rules or numeric thresholds "
        "that are not in the skill. Cite exact source pages from the skill for every finding.\n\n"
        "=== SKILL INSTRUCTIONS ===\n"
        f"{skill_text}\n"
        "=== END SKILL INSTRUCTIONS ===\n\n"
        "Evaluate each detected repetition in the MOVEMENT EVIDENCE JSON below. "
        "You MUST return one finding for every named criterion in the skill: all per-rep "
        "criteria for every detected repetition and all set-level criteria with rep_number 0. "
        "Use 'cannot assess' whenever the video cannot support a conclusion. Every per-rep "
        "finding needs the supporting timestamp and frame index from the evidence.\n\n"
        "=== MOVEMENT EVIDENCE JSON ===\n"
        f"{json.dumps(payload, indent=2)}\n"
    )

    if provider == "ollama" or (provider == "auto" and not has_gemini):
        try:
            ollama_res = _assess_with_ollama(prompt, skill_version)
            if ollama_res is not None:
                _apply_evidence_guardrails(ollama_res, evidence)
                _add_missing_set_level_findings(ollama_res, evidence, skill_version)
                validation_error = _validate_skill_assessment(ollama_res, evidence)
                if validation_error:
                    return _deterministic_fallback_assessment(
                        evidence, skill_version, f"Ollama output rejected: {validation_error}"
                    )
                ollama_res.provider_used = "ollama"
                return ollama_res
        except Exception as exc:
            if provider == "ollama":
                return _deterministic_fallback_assessment(
                    evidence, skill_version, f"Ollama error: {exc}"
                )

    if not has_gemini:
        return _deterministic_fallback_assessment(
            evidence, skill_version, "No GEMINI_API_KEY or running Ollama instance configured"
        )

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=SkillAssessment,
                temperature=0.1,
            ),
        )
        parsed = SkillAssessment.model_validate_json(response.text)
        parsed.skill_version = skill_version
        parsed.used_fallback = False
        _apply_evidence_guardrails(parsed, evidence)
        _add_missing_set_level_findings(parsed, evidence, skill_version)
        validation_error = _validate_skill_assessment(parsed, evidence)
        if validation_error:
            return _deterministic_fallback_assessment(
                evidence, skill_version, f"Gemini output rejected: {validation_error}"
            )
        parsed.provider_used = "gemini"
        return parsed
    except Exception as exc:
        return _deterministic_fallback_assessment(
            evidence, skill_version, f"Gemini API error: {exc}"
        )
