import json
import os
import urllib.request
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from google import genai
from google.genai import types

from models import CriterionFinding, MovementEvidence, SkillAssessment

load_dotenv()


DEFAULT_SKILL_PATH = Path(__file__).resolve().parent.parent / "skills" / "squat_standards.md"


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


def _deterministic_fallback_assessment(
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
    )


def _assess_with_ollama(prompt: str, skill_version: str) -> Optional[SkillAssessment]:
    """Call a free local Ollama model (no API key required) with JSON output."""
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    model = os.getenv("OLLAMA_MODEL", "llama3.1:8b").strip()
    schema_hint = json.dumps(SkillAssessment.model_json_schema(), indent=2)
    req_body = json.dumps(
        {
            "model": model,
            "stream": False,
            "format": "json",
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Respond ONLY with valid JSON matching this Pydantic JSON schema:\n"
                        f"{schema_hint}"
                    ),
                },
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
    with urllib.request.urlopen(req, timeout=45) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    content = data["message"]["content"]
    parsed = SkillAssessment.model_validate_json(content)
    parsed.skill_version = skill_version
    parsed.used_fallback = False
    return parsed


def assess_squat_with_skill(
    evidence: MovementEvidence, skill_path: Optional[str] = None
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

    provider = os.getenv("LLM_PROVIDER", "auto").strip().lower()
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
        "Include findings for the side-view assessable criteria per rep, plus explicit 'cannot assess' "
        "findings for criteria that are occluded or not observable from a side view.\n\n"
        "=== MOVEMENT EVIDENCE JSON ===\n"
        f"{json.dumps(payload, indent=2)}\n"
    )

    if provider == "ollama" or (provider == "auto" and not has_gemini):
        try:
            ollama_res = _assess_with_ollama(prompt, skill_version)
            if ollama_res is not None:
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
        return parsed
    except Exception as exc:
        return _deterministic_fallback_assessment(
            evidence, skill_version, f"Gemini API error: {exc}"
        )
