# Scenario Video Pack

Use these files to demonstrate both successful analysis and safe failure handling.

| File | Scenario | Expected behavior |
| --- | --- | --- |
| `../barbell_squat_demo.mp4` | Clear side-view, one rep | One repetition with high pose and bar tracking. |
| `../squat_sample_2.mp4` | Clear side-view, multiple reps | Two repetitions with distinct bottom frames. |
| `blank_no_person.mp4` | Empty/unsuitable recording | Zero reps, zero pose confidence, and `cannot assess`. |
| `cropped_feet.mp4` | Partial framing | Use to discuss why feet/midfoot evidence may be unreliable. |
| `low_light.mp4` | Low-light recording | Use to check whether tracking remains stable under degraded image quality. |
| `rotated_wrong_angle.mp4` | Incorrect camera orientation | Use to demonstrate that camera setup still needs human review. |
| `over_60_seconds.mp4` | Duration-limit validation | Rejected before pose analysis because it exceeds 60 seconds. |
| `over_50_mb.mp4` | Upload-size validation | Rejected with HTTP 413 before video decoding because it exceeds 50 MB. |
| `not_a_video.mp4` | Malformed upload | Rejected because it cannot be decoded as a video. |

These clips are testing fixtures. The transformed clips are derived from the bundled sample video and are intended to test safe behavior, not to prove biomechanics accuracy under adverse recording conditions.
