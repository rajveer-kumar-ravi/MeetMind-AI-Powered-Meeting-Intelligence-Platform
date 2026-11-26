"""Meeting background processing trigger and job status endpoints."""

from fastapi import APIRouter, BackgroundTasks, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_meeting
from app.core.config import get_settings
from app.core.exceptions import DuplicateJobError, ResourceNotFoundError
from app.database.session import get_db
from app.models.models import ProcessingJob, User
from app.schemas.meeting import ProcessingJobResponse
from app.workers.dispatcher import dispatch_processing_job

router = APIRouter(prefix="/meetings", tags=["Processing"])


@router.post(
    "/{meeting_id}/process",
    response_model=ProcessingJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def start_processing(
    meeting_id: str,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProcessingJobResponse:
    meeting = get_owned_meeting(meeting_id, current_user, db)

    active_job = (
        db.query(ProcessingJob)
        .filter(
            ProcessingJob.meeting_id == meeting.id,
            ProcessingJob.status.in_(["queued", "running"]),
        )
        .first()
    )
    if active_job:
        raise DuplicateJobError()

    previous_failed = (
        db.query(ProcessingJob)
        .filter(ProcessingJob.meeting_id == meeting.id, ProcessingJob.status == "failed")
        .count()
    )

    job = ProcessingJob(
        meeting_id=meeting.id,
        status="queued",
        current_stage="queued",
        progress_percent=0,
        retry_count=previous_failed,
        stage_details={
            "audio_preprocessing": {"status": "pending"},
            "transcription": {"status": "pending"},
            "diarization": {"status": "pending"},
            "nlp_processing": {"status": "pending"},
            "indexing": {"status": "pending"},
        },
    )
    meeting.status = "queued"
    meeting.error_message = None
    db.add(job)
    db.commit()
    db.refresh(job)

    settings = get_settings()
    dispatch_processing_job(
        meeting_id=meeting.id,
        job_id=job.id,
        mode=settings.PROCESSING_MODE,
        background_tasks=background_tasks,
        db=db,
    )
    db.refresh(job)
    return ProcessingJobResponse.model_validate(job)


@router.get("/{meeting_id}/status", response_model=ProcessingJobResponse)
def get_processing_status(
    meeting_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProcessingJobResponse:
    meeting = get_owned_meeting(meeting_id, current_user, db)
    job = (
        db.query(ProcessingJob)
        .filter(ProcessingJob.meeting_id == meeting.id)
        .order_by(ProcessingJob.created_at.desc())
        .first()
    )
    if not job:
        raise ResourceNotFoundError("ProcessingJob", meeting_id)
    return ProcessingJobResponse.model_validate(job)
