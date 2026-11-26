"""Celery tasks for asynchronous meeting processing with automatic retries on transient errors."""

from app.core.logging import get_logger
from app.database.session import SessionLocal
from app.services.pipeline import execute_meeting_pipeline
from app.workers.celery_app import celery_app

logger = get_logger(__name__)


@celery_app.task(
    bind=True,
    name="meetmind.process_meeting",
    autoretry_for=(ConnectionError, TimeoutError, OSError),
    retry_backoff=True,
    retry_backoff_max=120,
    max_retries=2,
)
def process_meeting_task(self, meeting_id: str, job_id: str) -> dict:
    """Execute the full audio-to-insights pipeline inside a Celery worker."""
    logger.info("Celery task %s processing meeting=%s job=%s", self.request.id, meeting_id, job_id)
    db = SessionLocal()
    try:
        execute_meeting_pipeline(meeting_id=meeting_id, job_id=job_id, db=db)
        return {"meeting_id": meeting_id, "job_id": job_id, "status": "completed"}
    finally:
        db.close()
