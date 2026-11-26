"""Core application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings validated via Pydantic."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    APP_NAME: str = "MeetMind"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api"
    SECRET_KEY: str = "dev-only-secret-key-change-in-production-64-chars-minimum-length"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"
    CORS_ORIGIN_REGEX: str = r"^https://.*\.vercel\.app$"

    # Database
    DATABASE_URL: str = "sqlite:///./meetmind.db"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def _normalize_postgres_url(cls, value: str) -> str:
        """Convert Render/Heroku 'postgres://' or bare 'postgresql://' URLs for SQLAlchemy psycopg2."""
        if isinstance(value, str):
            if value.startswith("postgres://"):
                return "postgresql+psycopg2://" + value[len("postgres://") :]
            if value.startswith("postgresql://"):
                return "postgresql+psycopg2://" + value[len("postgresql://") :]
        return value

    # Redis & Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"
    PROCESSING_MODE: str = "local"  # 'celery' or 'local'

    # Storage
    UPLOAD_DIR: str = "./uploads"
    FAISS_INDEX_DIR: str = "./faiss_indices"
    MAX_UPLOAD_SIZE_MB: int = 500

    # Audio processing
    TARGET_SAMPLE_RATE: int = 16000
    AUDIO_SEGMENT_DURATION_SEC: int = 600
    ENABLE_NOISE_REDUCTION: bool = True

    # Speech-to-Text & Diarization
    WHISPER_MODEL_SIZE: str = "base"
    WHISPER_DEVICE: str = "cpu"
    WHISPER_COMPUTE_TYPE: str = "int8"
    HF_TOKEN: str = ""
    PYANNOTE_MODEL: str = "pyannote/speaker-diarization-3.1"

    # NLP Models
    SUMMARIZER_MODEL: str = "philschmid/flan-t5-base-samsum"
    SENTIMENT_MODEL: str = "cardiffnlp/twitter-roberta-base-sentiment-latest"
    SPACY_MODEL: str = "en_core_web_sm"
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    TOPIC_MIN_DOC_SIZE: int = 5

    # Optional LLM answer synthesis
    ENABLE_LLM_ANSWER_SYNTHESIS: bool = False
    OPENAI_API_KEY: str = ""
    LLM_MODEL: str = "gpt-4o-mini"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def max_upload_size_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def upload_path(self) -> Path:
        path = Path(self.UPLOAD_DIR).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def faiss_path(self) -> Path:
        path = Path(self.FAISS_INDEX_DIR).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache()
def get_settings() -> Settings:
    return Settings()
