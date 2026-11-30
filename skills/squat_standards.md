# Barbell Squat Analysis Skill (Derived from `Document_for_skill.pdf`)

> **Version**: 1.0.0
> **Source Document**: `Document_for_skill.pdf` — Reference pages **1–35** (combined PDF pages **4–38**).
> **Purpose**: Reusable, inspectable rule set for evaluating side-view barbell squat repetitions from movement evidence.

---

## 1. Agent Operating Rules (Strict Grounding)

1. **Document-Only Standards**: Evaluate repetitions **strictly** against the criteria below. Do **NOT** invent numeric thresholds (e.g., arbitrary degree cutoffs or millimeter tolerances) and present them as document requirements.
2. **Honest Uncertainty**: If a landmark is occluded, low-confidence, out of frame, or cannot be observed from a 2D side-view camera, return `cannot assess` rather than guessing. An unassessable result is always preferable to invented precision.
3. **Observed vs. Estimated**: Acknowledge when a measurement relies on an estimated proxy (e.g., pose-model hip joint vs. actual shorts crease; midpoint of ankle/toe vs. exact shoe sole center).
4. **Required Finding Fields**: Every finding for every repetition must include:
   - `rep_number` (integer, or `0` for set-level/unrack/rack observations)
   - `criterion` (exact criterion name from Section 2 or 3)
   - `source_citation` (exact `Ref p.` / `PDF p.` / `Figure` citation)
   - `result`: `"meets standard"` | `"does not meet standard"` | `"cannot assess"`
   - `timestamp_sec` and `frame_index` (supporting evidence moment)
   - `observed_measurement` (concrete measurement or visual observation from the trace, or `"N/A - occluded/not visible"`)
   - `explanation` (short, evidence-backed explanation)
   - `actionable_feedback` (grounded in the reference document's cues)
   - `uncertainty` (any tracking, camera-angle, occlusion, or proxy limitation affecting the conclusion)

---

## 2. Side-View Assessable & Partially Assessable Criteria

### Rule 1: Squat Depth (Below Parallel)
- **Source**: Ref p. 2 (Figure 2-1), Ref p. 15, Ref p. 17 (Figure 2-10), Ref p. 35 (`PDF p. 5, 18, 20, 38`)
- **Side-View Assessability**: `Assessable` (requires visible hip joint/crease and knee/patella)
- **Standard**: At the bottom of the squat, the hip joint—identified by the apex in the crease of the shorts (Point B)—must drop **below parallel** with the ground relative to the top of the patella (Point A). Anything higher is a partial squat (quarter-squat or half-squat).
- **Assessment Logic**:
  - `meets standard`: At the bottom position, the hip landmark/crease clearly drops below the level of the top of the patella.
  - `does not meet standard`: At the bottom position, the hip remains level with or above the top of the patella.
  - `cannot assess`: Hip or knee landmark is occluded (e.g., by plates, rack uprights, baggy clothing) or out of frame, or tracking confidence is low.
- **Document-Grounded Feedback**:
  - Ref p. 15, 22, 33, 35: Partial squats stress the knees/quads without recruiting the posterior chain. Ensure stance is shoulder-width with toes out ~30° and shove knees out so the hips can drop below parallel.

### Rule 2: Barbell Path Verticality & Balance Over Midfoot
- **Source**: Ref p. 6–7 (Figure 2-3), Ref p. 8–12 (Figures 2-4, 2-5, 2-6, 2-7), Ref p. 32 (Figure 2-22) (`PDF p. 9–15, 35`)
- **Side-View Assessability**: `Assessable` (requires tracked barbell and visible foot/shoe)
- **Standard**: Gravity acts strictly vertically. The most efficient bar path is a **straight vertical line** directly over the **midfoot** (the balance point halfway between the heel and toe of the sole of the shoe) throughout the complete range of motion. Horizontal deviation forward or backward wastes energy and creates bad leverage.
- **Assessment Logic**:
  - `meets standard`: Bar path remains close to a vertical line over the estimated midfoot with minimal horizontal drift during descent and ascent.
  - `does not meet standard`: Clear forward or backward horizontal drift away from the midfoot line (e.g., bar swinging forward over toes or drifting back toward heels).
  - `cannot assess`: Barbell tracking is lost/occluded, or the foot/shoe is out of frame so midfoot cannot be located.
- **Document-Grounded Feedback**:
  - Ref p. 11, 32–33: Keep the bar balanced over the middle of the foot throughout the rep. If drifting forward ("flopping forward"), keep the chest lifted/back tight and drive hips straight up out of the bottom.

### Rule 3: Back Angle (Torso Inclination)
- **Source**: Ref p. 9 (Figure 2-5), Ref p. 11, Ref p. 13, Ref p. 22 (Figure 2-13), Ref p. 32 (Figure 2-22), Ref p. 35 (`PDF p. 12, 14, 16, 25, 35, 38`)
- **Side-View Assessability**: `Assessable` (requires visible shoulder and hip landmarks)
- **Standard**: The back angle is formed by the plane of the torso and the horizontal floor. For the low-bar squat, the torso is **not vertical**—it inclines to roughly **about 45 degrees** at the bottom so the bar stays over the midfoot and the hamstrings/posterior chain are loaded. Common errors are being **too vertical** (high-bar/front-squat mechanics, killing hip drive) or **too horizontal** (failing to keep chest up / flopping forward).
- **Assessment Logic**:
  - `meets standard`: Torso assumes a stable, non-vertical forward inclination (around the ~45° low-bar reference) that keeps the bar balanced over midfoot without collapsing horizontally.
  - `does not meet standard`: Torso stays overly vertical throughout the squat (shifting load onto knees/quads) OR collapses overly horizontal / pitches forward during ascent.
  - `cannot assess`: Shoulder or hip landmarks are occluded or tracking confidence is low.
- **Document-Grounded Feedback**:
  - Ref p. 32–33, 35: Remember the back angle should not be vertical; sit back, lean forward appropriately, keep the thoracic spine extended ("chest up"), and maintain the angle out of the bottom.

### Rule 4: Hip Drive & Ascent Mechanics
- **Source**: Ref p. 1, Ref p. 22–23 (Figure 2-14), Ref p. 32 (Figure 2-22), Ref p. 35 (`PDF p. 4, 25–26, 35, 38`)
- **Side-View Assessability**: `Assessable`
- **Standard**: Out of the bottom, the lifter must initiate the ascent by driving the **hips/sacral area straight up** ("Up, not forward"), like a chain hooked to the hips pulling straight up. Common errors: lifting the chest first (making the back angle vertical too early and killing posterior chain power) or hips shooting back while the chest/bar drops forward.
- **Assessment Logic**:
  - `meets standard`: Hips rise smoothly out of the bottom while maintaining the back angle without the chest popping up prematurely or the bar pitching forward.
  - `does not meet standard`: Chest rises prematurely (back angle verticalizes immediately out of the bottom) OR hips rise faster than shoulders causing the torso to pitch forward.
  - `cannot assess`: Occlusion or uncertain hip/shoulder/bar tracking during the initial ascent phase.
- **Document-Grounded Feedback**:
  - Ref p. 22–23: Think of a chain pulling your hips straight up out of the bottom ("Up, not forward"). Do not lift your chest first.

### Rule 5: Knee Forward Travel Relative to Toes
- **Source**: Ref p. 17, Ref p. 22 (Figure 2-13) (`PDF p. 20, 25`)
- **Side-View Assessability**: `Assessable` (requires visible knee and toe/foot_index landmarks)
- **Standard**: In the low-bar squat bottom position, the hips are pushed back and the knees should be **just a little forward of the toes**—not shoved excessively far forward past the toes (which occurs in partial/front squats and places anterior shear/quad dominance on the knee).
- **Assessment Logic**:
  - `meets standard`: At bottom, knees sit roughly over or slightly ahead of the toes while hips sit back.
  - `does not meet standard`: Knees travel excessively far past the toes while hips fail to sit back.
  - `cannot assess`: Knee or toe landmark is out of frame or occluded.
- **Document-Grounded Feedback**:
  - Ref p. 17, 22: Sit the hips back and keep the knees from sliding excessively forward so the posterior chain shares the load.

### Rule 6: Bottom Turnaround (Stretch Reflex / No Pause)
- **Source**: Ref p. 2–3, Ref p. 16, Ref p. 32 (`PDF p. 5–6, 19, 35`)
- **Side-View Assessability**: `Assessable`
- **Standard**: With the barbell, the lifter should **not stop or pause at the bottom**: *"Just go down and immediately come back up"*, using the stretch-shortening cycle (stretch reflex rebound) of the hamstrings, adductors, and glutes.
- **Assessment Logic**:
  - `meets standard`: Smooth, immediate turnaround at the bottom position without a prolonged dead-stop pause.
  - `does not meet standard`: Lifter visibly pauses/stops at the bottom before initiating ascent (unless intentionally performing a paused variation, which is outside this standard).
  - `cannot assess`: Frame rate too low or tracking too noisy to distinguish turnaround timing.
- **Document-Grounded Feedback**:
  - Ref p. 3, 32: Don't stop at the bottom with the bar; descend to full depth and rebound immediately by driving the hips straight up.

### Rule 7: Feet Flat on Floor (Heels Down)
- **Source**: Ref p. 22 (Figure 2-13) (`PDF p. 25`)
- **Side-View Assessability**: `Assessable` (requires visible heel and toe)
- **Standard**: Feet must remain **flat on the floor** throughout the squat, keeping weight balanced over the midfoot.
- **Assessment Logic**:
  - `meets standard`: Heels and toes stay planted flat on the floor through the entire rep.
  - `does not meet standard`: Heels visibly lift off the floor or toes lift off as weight shifts.
  - `cannot assess`: Feet/shoes are cropped out of the video frame or occluded by plates/equipment.
- **Document-Grounded Feedback**:
  - Ref p. 10, 22: Keep weight balanced over the midfoot with heels flat on the floor.

### Rule 8: Eye Gaze & Head/Neck Position
- **Source**: Ref p. 23–26 (Figures 2-15, 2-16), Ref p. 35 (`PDF p. 26–29, 38`)
- **Side-View Assessability**: `Partially Assessable` (head/neck often occluded by weight plates in side view)
- **Standard**: Keep the **chin down slightly** and **eyes looking down** at a spot on the floor ~4–5 feet in front of the lifter. Looking up at the ceiling hyperextends the cervical spine and slacks the hamstrings, killing hip drive.
- **Assessment Logic**:
  - `meets standard`: Head/neck remains in neutral alignment with gaze directed downward/forward toward the floor.
  - `does not meet standard`: Head visibly tilts upward toward the ceiling during descent or drive out of the bottom.
  - `cannot assess`: Weight plates, arms, or rack uprights occlude the head/face in the side view.
- **Document-Grounded Feedback**:
  - Ref p. 24–26: Fix your eyes on a spot on the floor 4–5 feet in front of you with your chin slightly down to preserve cervical alignment and hip drive.

### Rule 9: Back Rigidity (Lumbar & Thoracic Extension)
- **Source**: Ref p. 11, Ref p. 22, Ref p. 29, Ref p. 32 (Figure 2-22) (`PDF p. 14, 25, 32, 35`)
- **Side-View Assessability**: `Partially Assessable`
- **Standard**: The back must be held **tight and flat/rigid** in lumbar and thoracic extension throughout the squat (avoiding a "round-back" position).
- **Assessment Logic**:
  - `meets standard`: No visible rounding of the upper or lower back during the rep.
  - `does not meet standard`: Clear visible rounding/flexion of the lumbar or thoracic spine under load.
  - `cannot assess`: Baggy clothing, plates, or low video resolution prevent reliable assessment of spinal curvature.
- **Document-Grounded Feedback**:
  - Ref p. 29, 32: Lift your chest and tighten the back muscles before unracking and hold the spine rigid through the entire rep.

### Rule 10: Low-Bar Placement (Below Spine of Scapula)
- **Source**: Ref p. 13, Ref p. 29–30 (Figures 2-19, 2-20), Ref p. 35 (`PDF p. 16, 32–33, 38`)
- **Side-View Assessability**: `Partially Assessable` (often occluded by plates/arms)
- **Standard**: The bar should sit in the **low-bar position**, just below the spine of the scapula on top of the posterior deltoids, rather than high on top of the traps.
- **Assessment Logic**:
  - `meets standard` / `does not meet standard` only if bar-to-shoulder contact is clearly visible.
  - `cannot assess`: Weight plates or arms block the view of where the bar rests on the back (common in side-view videos).
- **Document-Grounded Feedback**:
  - Ref p. 29: Place the bar just below the spine of the scapula and trap it by lifting elbows and chest.

### Rule 11: Unracking & Racking Safety (Set-Level)
- **Source**: Ref p. 26–27, Ref p. 30–33 (Figure 2-21), Ref p. 35 (`PDF p. 29–30, 33–36, 38`)
- **Side-View Assessability**: `Partially Assessable` (only if clip includes unrack/rack)
- **Standard**: Rack height at mid-sternum; tighten back/chest before unracking with both feet under the bar (never lunge out); **always step backward out of the rack** (one step) and **walk forward into the uprights** to rack.
- **Assessment Logic**: Assess at set level (`rep_number: 0`) if unrack/rack is present in the video; otherwise mark `cannot assess` (not shown in clip).

---

## 3. Criteria NOT Assessable from a Pure Side-View Video

The following document criteria **must** be marked `cannot assess` when analyzing a single 2D side-view video, with an explanation of why a different camera angle or non-visual data is required:

1. **Stance Width (Heels Shoulder-Width Apart)** — *Ref p. 19–21 (Figure 2-12), Ref p. 35* (`PDF p. 22–24, 38`). Requires a front or rear view.
2. **Toe-Out Angle (~30°) & Knees Tracking Parallel to Feet ("Knees Out")** — *Ref p. 14, Ref p. 19–21 (Figures 2-12, 2-13), Ref p. 33, Ref p. 35* (`PDF p. 17, 22–24, 36, 38`). Lateral knee cave/tracking requires a front or oblique view.
3. **Grip Width, Symmetry, Thumbs-on-Top & Wrist Alignment** — *Ref p. 27–29 (Figures 2-17, 2-18)* (`PDF p. 30–32`). Requires a rear/front view; side view is occluded by plates.
4. **Breathing / Valsalva Bracing ("Take a big breath and hold it")** — *Ref p. 32* (`PDF p. 35`). Cannot be reliably verified from video alone.
