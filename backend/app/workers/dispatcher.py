"""Job dispatcher supporting Celery+Redis worker mode and local in-process background mode."""

from fastapi import BackgroundTasks
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.database.session import SessionLocal
from app.models.models import ProcessingJob
from app.services.pipeline import execute_meeting_pipeline

logger = get_logger(__name__)


def _run_local_pipeline(meeting_id: str, job_id: str) -> None:
    db = SessionLocal()
    try:
        execute_meeting_pipeline(meeting_id=meeting_id, job_id=job_id, db=db)
    except Exception as exc:
        logger.error("Local background pipeline failed for job=%s: %s", job_id, exc)
    finally:
        db.close()


def dispatch_processing_job(
    meeting_id: str,
    job_id: str,
    mode: str,
    background_tasks: BackgroundTasks,
    db: Session,
) -> None:
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()

    if mode == "celery":
        try:
            from app.workers.tasks import process_meeting_task

            async_res = process_meeting_task.delay(meeting_id, job_id)
            if job:
                job.celery_task_id = str(async_res.id)
                db.commit()
            logger.info("Dispatched meeting=%s to Celery task=%s", meeting_id, async_res.id)
            return
        except Exception as exc:
            logger.warning(
                "Celery/Redis dispatch unavailable (%s); falling back to FastAPI background task.",
                exc,
            )

    if job:
        job.celery_task_id = f"local-{job_id[:8]}"
        db.commit()
    background_tasks.add_task(_run_local_pipeline, meeting_id, job_id)
    logger.info("Dispatched meeting=%s to local background worker", meeting_id)
