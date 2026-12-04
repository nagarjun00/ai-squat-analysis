import os
import shutil
import tempfile
import uuid
from pathlib import Path
from typing import Literal, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from cv_pipeline import analyze_squat_video
from models import AnalysisResponse
from skill_agent import assess_squat_with_skill, load_skill_text

load_dotenv(override=True)

ALLOWED_EXTENSIONS = {".mp4", ".mov", ".webm", ".m4v"}
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "50"))
MAX_VIDEO_SECONDS = int(os.getenv("MAX_VIDEO_SECONDS", "60"))
ACTIVE_LLM_PROVIDER: Literal["gemini", "ollama"] = (
    "gemini" if os.getenv("LLM_PROVIDER", "auto").strip().lower() == "gemini" else "ollama"
)


class LLMProviderSettings(BaseModel):
    provider: Literal["gemini", "ollama"]

app = FastAPI(title="AI Squat Analysis API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check():
    try:
        _, version = load_skill_text()
        skill_ok = True
    except Exception:
        version = "missing"
        skill_ok = False
    return {
        "status": "ok",
        "skill_loaded": skill_ok,
        "skill_version": version,
        "gemini_configured": bool(
            os.getenv("GEMINI_API_KEY", "").strip()
            and os.getenv("GEMINI_API_KEY", "").strip() != "your_gemini_api_key_here"
        ),
    }


@app.get("/skill")
def get_skill():
    """Expose the active, inspectable skill file so users/reviewers can verify rule grounding."""
    text, version = load_skill_text()
    return {"version": version, "content": text}


@app.get("/llm-provider")
def get_llm_provider():
    """Return the active runtime provider without exposing credentials."""
    return {
        "provider": ACTIVE_LLM_PROVIDER,
        "gemini_configured": bool(
            os.getenv("GEMINI_API_KEY", "").strip()
            and os.getenv("GEMINI_API_KEY", "").strip() != "your_gemini_api_key_here"
        ),
        "ollama_model": os.getenv("OLLAMA_MODEL", "llama3.1:8b"),
        "gemini_model": os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite"),
    }


@app.put("/llm-provider")
def set_llm_provider(settings: LLMProviderSettings):
    """Switch the provider for new analyses in this server process only."""
    global ACTIVE_LLM_PROVIDER
    if settings.provider == "gemini" and not get_llm_provider()["gemini_configured"]:
        raise HTTPException(
            status_code=400,
            detail="Gemini is not configured. Add a valid GEMINI_API_KEY first.",
        )
    ACTIVE_LLM_PROVIDER = settings.provider
    return get_llm_provider()


@app.post("/analyze", response_model=AnalysisResponse)
async def analyze_video(
    file: UploadFile = File(...),
    bar_seed_x: Optional[float] = Form(default=None),
    bar_seed_y: Optional[float] = Form(default=None),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No video filename provided.")

    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported video format '{ext}'. Supported formats: {', '.join(sorted(ALLOWED_EXTENSIONS))}.",
        )

    job_id = uuid.uuid4().hex[:12]
    tmp_dir = Path(tempfile.mkdtemp(prefix=f"squat_{job_id}_"))
    video_path = tmp_dir / f"upload{ext}"

    try:
        size_bytes = 0
        max_bytes = MAX_UPLOAD_MB * 1024 * 1024
        with video_path.open("wb") as out_f:
            while chunk := await file.read(1024 * 1024):
                size_bytes += len(chunk)
                if size_bytes > max_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail=f"File exceeds {MAX_UPLOAD_MB} MB limit.",
                    )
                out_f.write(chunk)

        if size_bytes == 0:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")

        bar_seed = (
            (bar_seed_x, bar_seed_y)
            if bar_seed_x is not None and bar_seed_y is not None
            else None
        )

        evidence = analyze_squat_video(
            str(video_path),
            original_filename=file.filename,
            max_duration_sec=MAX_VIDEO_SECONDS,
            bar_seed=bar_seed,
        )
        assessment = assess_squat_with_skill(
            evidence, provider_override=ACTIVE_LLM_PROVIDER
        )

        return AnalysisResponse(
            job_id=job_id,
            status="completed",
            evidence=evidence,
            assessment=assessment,
        )
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {exc}")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
