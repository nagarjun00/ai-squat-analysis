# 01 — Assignment Requirements & Evaluation Spec

Extracted from the Hiring Assignment PDF (combined PDF pages 1–3).

---

## 1. Core Objective
Build a **consumer-facing application** that:
1. Accepts a **side-view video** of a person performing **barbell squats**.
2. **Annotates the movement** (body landmarks, barbell path, repetition boundaries, bottom positions).
3. Provides **structured feedback** grounded in the attached reference document (`Document_for_skill.pdf`, reference pages 1–35 / combined PDF pages 4–38).
4. Uses a **reusable, inspectable agent skill** parsed from the reference document—generic squat advice from an LLM is explicitly not enough.

### Test Inputs Required
- **Common sample**: The PDF references `"View squat video on YouTube"` (page 1). Note: If the link is inaccessible or unavailable in your environment, explicitly report that and identify your substitute (page 3).
- **Additional difficult/unsuitable recording**: At least one challenging video (e.g., poor framing, occlusion, partial reps, bad angle, lighting issues) to demonstrate honest uncertainty handling.

---

## 2. Time Box & Freedom
- **Target Time Box**: Approximately **4–6 hours** (you must report your actual time spent).
- **Scope Expectation**: End-to-end working prototype, not production-grade accuracy across every video.
- **Stack Freedom**: Web, Android, or iOS; any stack, models, agents, libraries, or managed services.
- **Ownership**: You own all behavior and must understand the important code and decisions, regardless of whether AI generated them.

---

## 3. Functional Requirements ("What the application must do")

### A. Turn the Document into an Agent Skill
- Extract the supplied standards into a **reusable, inspectable set of instructions or rules** that the embedded agent actually uses.
- Format is your choice (e.g., structured Markdown skill file, YAML/JSON rule spec, or modular prompt-skill).
- **Cite source pages or sections** for each criterion (Reference pages 1–35 / combined PDF pages 4–38).
- Keep the skill **separate enough to update without rewriting the application** (critical for the live review, where a rule may be changed).
- Explicitly identify **which criteria can be assessed from a side-view video and which cannot**.

### B. Accept and Process a Squat Video
- Allow a user to upload a side-view video.
- Display **upload progress**, **processing status**, and **any failure** clearly.
- Support **multiple repetitions** in a single video.
- State **supported formats**, **duration limits**, and **recording requirements** in the UI.

### C. Identify and Annotate the Movement
- Identify and track relevant visible landmarks:
  - **Hips**
  - **Knees**
  - **Ankles**
  - **Points needed to estimate torso / back angle** (e.g., shoulders / mid-torso / hip)
- **Track the barbell** and show its **bar path**.
- Identify **repetitions** and their **bottom positions**.
- Return **playable annotated video** OR **synchronized video overlays**, with markings that follow the actual movement.
- Make measurements and evidence understandable.
- **Distinguish observed points from estimates**.
- **Handle occlusion, poor framing, and uncertain tracking explicitly**—an unassessable result is preferable to invented precision.

### D. Assess Against the Supplied Standards
Use the movement evidence and document-derived skill to assess **each repetition**. Present a clear overall summary and structured findings. Each finding must include:
1. **Repetition and criterion** being assessed, with its **source section/page** in the document.
2. **Result**: `meets standard`, `does not meet standard`, or `cannot assess`.
3. **Supporting timestamp or frame**, **observed measurement** (where relevant), and a **short explanation**.
4. **Actionable feedback** grounded in the supplied standard, plus **any uncertainty** that affects the conclusion.

**Strict Rules**:
- Do **NOT** add unsupported thresholds or rules and present them as document requirements.
- Explain how the system behaves when the document or video does not provide enough information.

### E. Deliver a Consumer Experience
- Coherent, polished path: `upload -> analysis -> annotation -> feedback`.
- A non-technical user should understand what happened, where the evidence is, and what to do next.
- Must run live on a newly uploaded video (a prepared result or video of an interface alone does not satisfy the requirement).
- Disclose any mocked components or manual steps.

---

## 4. Submission Deliverables (Page 3)
1. **Working application**: Live link or installable build with access instructions (or a reproducible local launch with an explanation of the hosting constraint).
2. **Source repository**: Including the document-derived skill and concise setup instructions (required services, environment variable names—**no secret values**).
3. **Short build note**:
   - Architecture, model, and tool choices
   - Actual time spent
   - Approximate build and per-video costs
   - Key trade-offs and known limitations
4. **AI usage account**:
   - What you delegated vs. what you inspected
   - At least **one meaningful mistake or failure** you caught and corrected
   - Selected prompts/traces welcome (exhaustive transcript unnecessary)
5. **Verification evidence**:
   - Common sample video + at least one difficult/unsuitable recording
   - What you verified about landmark placement, bar path, source grounding, and final feedback

---

## 5. Demonstration & Evaluation Criteria (Page 3)

### 15-Minute Walkthrough Format
- **~5 minutes**: Present the product and its value to a prospective customer.
- **~10 minutes**: Demonstrate the application and explain how it works.
  - Reviewers may supply a **new video** or **change a rule in the source document** during the review.
  - Be ready to explain the critical path, investigate an incorrect result, and show how a skill change affects the assessment.

### 5 Evaluation Pillars
> *"Accuracy and defensible evidence carry more weight than visual polish. A simpler application with verified results will score above a polished one with incorrect annotations or unsupported conclusions."*

1. **Ownership and delivery**: Progress through ambiguity, obstacle resolution, shipped core experience, clear account of unfinished work.
2. **AI fluency and understanding**: Effective agent usage, output verification, command of the resulting system.
3. **Architecture and efficiency**: Choices appropriate to the 4–6 hour time box, sensible trade-offs in accuracy, complexity, latency, and cost.
4. **Evidence and reliability**: Annotations match the video, conclusions follow supplied standards, limitations represented honestly.
5. **Product and commercial judgment**: Usable experience, customer need discovery, value communication, thoughtful response to objections/changed constraints.
