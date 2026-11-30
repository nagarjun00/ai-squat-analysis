# Sample Video Verification Results

Both real side-view barbell squat sample videos are saved in `samples/` and were analyzed end-to-end with `backend/cv_pipeline.py` and `backend/skill_agent.py`.

---

## 1. `samples/barbell_squat_demo.mp4`
- **Source**: Public GitHub sample (`jordanmargolis/Barflow-Website`, `assets/demo-squat.mp4`)
- **Video Metadata**: `1080x1920`, `30.0 fps`, `5.07s` (`152` analyzed frames), facing `right`
- **Tracking Quality**: Pose detection `100%`, Direct barbell lock `100%`, Quality warnings: `none`
- **Detected Repetitions**: **1 rep**
  - Rep 1: `2.47s -> bottom 3.40s -> 4.07s`
  - Depth: `below_parallel` (`+0.0277` norm hip-minus-knee)
  - Bottom back angle: `57.2°` (min `48.0°`, max `87.5°`)
  - Bar horizontal drift: `0.1418` norm; bar vs. midfoot offset: `-0.0154` norm
  - Heel lift detected: `False`
- **Generated Findings**: `4` structured findings (Depth, Bar Path, Back Angle, and Side-View Unassessable Criteria).

---

## 2. `samples/squat_sample_2.mp4`
- **Source**: Public GitHub sample (`rohanx01/Squat-Analysis-Model`, `squat.mp4`)
- **Video Metadata**: `608x1080`, `29.97 fps`, `20.49s` (`614` analyzed frames), facing `right`
- **Tracking Quality**: Pose detection `100%`, Direct barbell lock `100%`, Quality warnings: `none`
- **Detected Repetitions**: **2 reps**
  - **Rep 1**: `7.71s -> bottom 10.58s -> 11.28s` | Depth: `above_parallel` (`-0.0116` norm) | Back angle: `38.4°` | Bar drift: `0.0724` norm
  - **Rep 2**: `15.45s -> bottom 17.35s -> 18.05s` | Depth: `above_parallel` (`-0.0101` norm) | Back angle: `36.5°` | Bar drift: `0.0562` norm
- **Generated Findings**: `7` structured findings across both reps + side-view unassessable criteria.
