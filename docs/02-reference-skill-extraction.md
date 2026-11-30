# 02 — Reference Document Skill Extraction (`Document_for_skill.pdf`)

Extracted from `Document_for_skill.pdf` (Reference pages **1–35**, combined PDF pages **4–38**).
This document is the single source of truth for the embedded AI agent skill. Every rule below cites its exact **Reference Page (`Ref p. X`)** and **PDF Page (`PDF p. Y`)**.

---

## 1. Side-View Assessability Matrix

Before building the skill, the system must distinguish what **can** be observed from a 2D side-view camera versus what **cannot** (or can only be inferred with high uncertainty).

| # | Criterion | Source Citation | Side-View Assessability | Why / Notes |
|---|-----------|-----------------|-------------------------|-------------|
| 1 | **Squat Depth (Below Parallel)** | Ref p. 2 (Fig 2-1), Ref p. 15, Ref p. 17 (Fig 2-10), Ref p. 35 | **Assessable** (if hip crease & top of patella are visible) | Compare vertical y-coordinate of hip joint (apex of shorts crease, B) vs. top of patella (A). Hip crease must drop below top of patella. Occlusion by plates/rack/baggy clothing triggers `cannot assess` or uncertainty note. |
| 2 | **Barbell Path (Verticality)** | Ref p. 6–7 (Fig 2-3), Ref p. 11 | **Assessable** | Gravity acts vertically. Most efficient bar path is a straight vertical line over the midfoot. Horizontal drift forward/backward is directly measurable in 2D side view. |
| 3 | **Bar Over Midfoot (Balance)** | Ref p. 8–12 (Fig 2-4, 2-5, 2-6, 2-7), Ref p. 32 (Fig 2-22) | **Assessable** (if full shoe/foot is visible) | Midfoot is halfway between heel and toe of the shoe sole. Compare bar's x-coordinate to midfoot x-coordinate throughout the rep. |
| 4 | **Back Angle (Torso Inclination)** | Ref p. 9 (Fig 2-5), Ref p. 11, Ref p. 13, Ref p. 22 (Fig 2-13), Ref p. 32 (Fig 2-22), Ref p. 35 | **Assessable** | Angle between torso plane (hip-to-shoulder) and horizontal floor. Low-bar squat requires a non-vertical, ~45° inclined back angle at bottom (too vertical = imbalance/high-bar mechanics; too horizontal = flopping forward). |
| 5 | **Hip & Knee Angles** | Ref p. 9 (Fig 2-5), Ref p. 11, Ref p. 12–13 (Fig 2-8) | **Assessable** | Hip angle = torso plane to femur. Knee angle = femur to tibia. Useful for checking movement mechanics and front/high-bar vs low-bar patterns. |
| 6 | **Knee Forward Travel vs. Toes** | Ref p. 17, Ref p. 22 (Fig 2-13) | **Assessable** | At bottom of low-bar squat, knees should be just a little forward of the toes (not excessively forward past toes as in partial/front squats). |
| 7 | **Hip Drive / Ascent Mechanics** | Ref p. 1, Ref p. 22–23 (Fig 2-14), Ref p. 32 (Fig 2-22), Ref p. 35 | **Assessable** | Hips/sacrum should drive straight up out of the bottom first ("Up, not forward"). Lifting chest first (back angle becoming suddenly more vertical) or hips shooting back without bar rising ("flopping forward") are visible in side view. |
| 8 | **Bottom Pause / Bounce (Stretch Reflex)** | Ref p. 2–3, Ref p. 16, Ref p. 32 | **Assessable** | With the bar, lifter should not stop/pause at the bottom ("just go down and immediately come back up"), utilizing the stretch reflex rebound. |
| 9 | **Eye Gaze / Head & Neck Position** | Ref p. 23–26 (Fig 2-15, 2-16), Ref p. 35 | **Partially Assessable** | Head/neck tilt (chin down vs. looking up at ceiling) is often visible in side view unless occluded by plates/arms, though exact focal point on floor (4–5 ft ahead) is inferred. |
| 10 | **Low-Bar Placement (Below Spine of Scapula)** | Ref p. 13, Ref p. 29–30 (Fig 2-19, 2-20), Ref p. 35 | **Partially Assessable** | Can sometimes see if bar is high on traps/neck vs. lower on posterior delts in side view, but plates/arms often occlude exact scapular spine landmark -> mark `cannot assess` if occluded. |
| 11 | **Feet Flat on Floor (Heels Down)** | Ref p. 22 (Fig 2-13) | **Assessable** (if feet are in frame) | Heel lift or rocking onto toes is visible in side view. |
| 12 | **Back Rigidity / Thoracic & Lumbar Extension** | Ref p. 11, Ref p. 22, Ref p. 29, Ref p. 32 (Fig 2-22) | **Partially Assessable** | Gross lumbar/thoracic rounding ("round-back") can be seen from side view if clothing isn't too baggy, though subtle spinal flexion is uncertain. |
| 13 | **Unracking & Racking Safety** | Ref p. 26–27, Ref p. 30–33 (Fig 2-21), Ref p. 35 | **Partially Assessable** (only if video includes unrack/rack) | Rack height (~mid-sternum), stepping *back* out of rack (one step, both feet under bar), walking forward into uprights to rack. Usually clipped out of squat videos -> `cannot assess` if not in clip. |
| 14 | **Stance Width (Shoulder-Width Heels)** | Ref p. 19–21 (Fig 2-12), Ref p. 35 | **Not Assessable from Side View** | Requires front/rear/overhead view to measure heel-to-heel distance relative to shoulder width. |
| 15 | **Toe-Out Angle (~30°) & Knees Tracking Parallel to Feet** | Ref p. 14, Ref p. 19–21 (Fig 2-12, 2-13), Ref p. 33, Ref p. 35 | **Not Assessable from Side View** | Lateral/medial knee tracking ("knees shoved out") and 30° toe angle require front or 45° oblique view. |
| 16 | **Grip Width & Symmetry / Thumbs on Top** | Ref p. 27–29 (Fig 2-17, 2-18) | **Not Assessable from Side View** | Grip width between knurl markings and symmetry require rear/front view; thumb-over-bar & straight wrist may be occluded by plates in side view. |
| 17 | **Breathing / Valsalva Bracing** | Ref p. 32 | **Not Assessable from Side View** | "Take a big breath and hold it" cannot be reliably verified from video alone. |

---

## 2. Detailed Standards & Rules (For the Agent Skill)

When writing the inspectable skill file (e.g. `skills/squat-analysis-skill.md` or `skills/squat_rules.yaml`), structure each rule with:
- `id` & `name`
- `source_citation` (Reference page + PDF page + Figure)
- `side_view_assessable` (`true` | `partial` | `false`)
- `standard_description` (exact rule from the text—**no invented numeric thresholds**)
- `pass_condition` / `fail_condition` / `cannot_assess_condition`
- `actionable_feedback_template` (grounded in the document's cues)

### Key Document Grounding Warnings (Do NOT Invent Rules!)
1. **Depth**: The document defines depth geometrically via **Figure 2-1 (Ref p. 2)**: *"The top of the patella (A) and the hip joint, as identified by the apex in the crease of the shorts (B). The B side of the plane formed by these two points must drop below parallel with the ground."* Do NOT invent arbitrary knee-angle degrees (e.g. "knee angle < 90°") and claim the document requires it.
2. **Back Angle**: The document mentions *"about a 45-degree angle, not at all vertical"* in **Ref p. 22 (Fig 2-13)** as an illustrative observation for the bottom position, and states in **Ref p. 35** that *"Your back will (usually) be too vertical... or too horizontal"*. Treat ~45° as a reference guide, not a rigid pass/fail cutoff like "must be 42°–48°".
3. **Bar Path**: The document states *"a straight vertical line is also the most efficient bar path"* (**Ref p. 6**) and *"keeping the bar directly over the midfoot through the complete ROM"* (**Ref p. 11**). It does NOT specify a millimeter/centimeter tolerance (e.g., "within 2 cm"); instead, report observed horizontal deviation qualitatively/quantitatively as an observation and note that heavier weights tolerate less deviation (**Ref p. 11**).
4. **Unassessable Criteria**: Criteria 14–17 (stance width, knees-out tracking, grip symmetry, breathing) **must** default to `cannot assess` from a pure side-view video, explaining *why* (requires front/rear view or non-visual observation).
