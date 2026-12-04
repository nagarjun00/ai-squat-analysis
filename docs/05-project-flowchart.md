# AI Squat Analysis — Project Flowchart

```mermaid
flowchart TD
    A[User uploads side-view squat video] --> B[Next.js frontend validates file<br/>type, size, duration]
    B --> C[POST /analyze to FastAPI backend]

    C --> D{Video valid?}
    D -- No --> E[Return clear error message]
    D -- Yes --> F[Store upload in temporary job folder]

    F --> G[OpenCV reads video frames]
    G --> H[MediaPipe detects pose landmarks<br/>ear, shoulder, hip, knee, ankle, heel, toe]
    H --> I[Track barbell<br/>Hough circle detection + optical flow]
    I --> J[Calculate biomechanics per frame<br/>angles, midfoot, depth, bar position]

    J --> K[Segment complete squat reps<br/>descent to bottom to ascent]
    K --> L[Create movement evidence<br/>rep summaries, confidence, warnings]

    L --> M[Load squat standards skill dynamically<br/>skills/squat_standards.md]
    M --> N{LLM available?}

    N -- Ollama --> O[Local Ollama assessment]
    N -- Gemini configured --> P[Gemini assessment]
    N -- Neither or failure --> Q[Deterministic conservative fallback]

    O --> R[Validate findings<br/>citations, timestamps, evidence guardrails]
    P --> R
    Q --> R

    R --> S[Return JSON response<br/>evidence + assessment + findings]
    S --> T[Frontend results dashboard]

    T --> U[Annotated video player<br/>landmarks, bar path, midfoot line]
    T --> V[Rep-by-rep findings<br/>pass, flag, or cannot assess]
    T --> W[Timestamp links, coaching cues,<br/>citations, uncertainty disclosures]
```

## Explanation

The application deliberately separates the measured video evidence from the coaching judgement:

1. The computer-vision pipeline turns the video into landmark tracking, barbell tracking, repetition summaries, and quality warnings.
2. The external squat-standard skill provides the coaching rules and sources.
3. Ollama or Gemini interprets the evidence against those rules. If neither produces a trustworthy result, the app uses a transparent conservative fallback.
4. The frontend makes the result inspectable through video overlays, timestamped findings, citations, coaching cues, and uncertainty disclosures.
