"""FastAPI entrypoint for MeetMind – Intelligent Meeting Understanding System."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    action_items,
    auth,
    insights,
    meetings,
    processing,
    search,
    system,
    transcript,
)
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import setup_logging
from app.database.base import Base
from app.database.session import engine
import app.models  # noqa: F401


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    setup_logging(debug=settings.DEBUG)
    settings.upload_path.mkdir(parents=True, exist_ok=True)
    settings.faiss_path.mkdir(parents=True, exist_ok=True)
    # Create tables if running standalone without pre-run Alembic migration
    Base.metadata.create_all(bind=engine)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="MeetMind API",
        description="AI-Powered Meeting Intelligence Platform: ASR, Diarization, NLP, and FAISS Semantic Search.",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_origin_regex=settings.CORS_ORIGIN_REGEX or None,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    prefix = settings.API_V1_PREFIX
    app.include_router(system.router, prefix=prefix)
    app.include_router(auth.router, prefix=prefix)
    app.include_router(meetings.router, prefix=prefix)
    app.include_router(processing.router, prefix=prefix)
    app.include_router(transcript.router, prefix=prefix)
    app.include_router(insights.router, prefix=prefix)
    app.include_router(action_items.router, prefix=prefix)
    app.include_router(search.router, prefix=prefix)

    return app


app = create_app()
