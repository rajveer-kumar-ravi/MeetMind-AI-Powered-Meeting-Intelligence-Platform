"""System health and model capability status endpoints."""

import shutil

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.database.session import get_db
from app.models.models import User

router = APIRouter(tags=["System"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict:
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    settings = get_settings()
    return {
        "status": "healthy" if db_ok else "degraded",
        "app": settings.APP_NAME,
        "database": "connected" if db_ok else "error",
        "processing_mode": settings.PROCESSING_MODE,
    }


@router.get("/system/models")
def get_model_status(current_user: User = Depends(get_current_user)) -> dict:
    settings = get_settings()
    ffmpeg_available = bool(shutil.which("ffmpeg"))
    if not ffmpeg_available:
        try:
            import imageio_ffmpeg
            ffmpeg_available = bool(imageio_ffmpeg.get_ffmpeg_exe())
        except Exception:
            ffmpeg_available = False

    return {
        "whisper_model": settings.WHISPER_MODEL_SIZE,
        "whisper_device": settings.WHISPER_DEVICE,
        "diarization_model": settings.PYANNOTE_MODEL,
        "hf_token_configured": bool(settings.HF_TOKEN),
        "diarization_mode": "pyannote.audio" if settings.HF_TOKEN else "local_acoustic_clustering",
        "summarizer_model": settings.SUMMARIZER_MODEL,
        "sentiment_model": settings.SENTIMENT_MODEL,
        "spacy_model": settings.SPACY_MODEL,
        "embedding_model": settings.EMBEDDING_MODEL,
        "ffmpeg_available": ffmpeg_available,
        "processing_mode": settings.PROCESSING_MODE,
        "llm_synthesis_enabled": settings.ENABLE_LLM_ANSWER_SYNTHESIS and bool(settings.OPENAI_API_KEY),
    }
