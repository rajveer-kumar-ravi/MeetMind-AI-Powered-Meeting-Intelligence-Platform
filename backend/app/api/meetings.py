"""Meeting CRUD, audio/video upload, audio streaming, and dashboard stats endpoints."""

from datetime import datetime
from pathlib import Path
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, get_owned_meeting
from app.core.exceptions import ResourceNotFoundError, ValidationError
from app.core.storage import delete_meeting_files, save_upload_file_securely
from app.database.session import get_db
from app.models.models import ActionItem, AudioFile, Meeting, Speaker, User
from app.schemas.meeting import (
    DashboardStatsResponse,
    MeetingListResponse,
    MeetingResponse,
    ProcessingJobResponse,
    SpeakerResponse,
    SpeakerUpdate,
)

router = APIRouter(prefix="/meetings", tags=["Meetings"])


def _serialize_meeting(meeting: Meeting) -> MeetingResponse:
    latest_job = meeting.processing_jobs[0] if meeting.processing_jobs else None
    return MeetingResponse(
        id=meeting.id,
        user_id=meeting.user_id,
        title=meeting.title,
        description=meeting.description,
        meeting_date=meeting.meeting_date,
        status=meeting.status,
        language=meeting.language,
        duration_seconds=meeting.duration_seconds,
        speaker_count=meeting.speaker_count,
        error_message=meeting.error_message,
        created_at=meeting.created_at,
        updated_at=meeting.updated_at,
        audio_file=meeting.audio_file,
        speakers=[SpeakerResponse.model_validate(s) for s in meeting.speakers],
        latest_job=ProcessingJobResponse.model_validate(latest_job) if latest_job else None,
    )


@router.get("/dashboard/stats", response_model=DashboardStatsResponse)
def get_dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DashboardStatsResponse:
    meetings = (
        db.query(Meeting)
        .options(
            joinedload(Meeting.audio_file),
            joinedload(Meeting.speakers),
            joinedload(Meeting.processing_jobs),
        )
        .filter(Meeting.user_id == current_user.id)
        .order_by(Meeting.created_at.desc())
        .all()
    )

    total_meetings = len(meetings)
    completed_meetings = sum(1 for m in meetings if m.status == "completed")
    processing_meetings = sum(1 for m in meetings if m.status in {"queued", "processing"})
    failed_meetings = sum(1 for m in meetings if m.status == "failed")
    total_seconds = sum(m.duration_seconds or 0.0 for m in meetings)

    action_items = db.query(ActionItem).filter(ActionItem.user_id == current_user.id).all()
    total_action_items = len(action_items)
    pending_action_items = sum(1 for a in action_items if a.status != "completed")
    completed_action_items = sum(1 for a in action_items if a.status == "completed")

    # Aggregate speaker participation across user's completed meetings
    speaker_totals: dict[str, dict] = {}
    for m in meetings:
        for sp in m.speakers:
            label = sp.display_name or sp.speaker_label
            if label not in speaker_totals:
                speaker_totals[label] = {
                    "speaker": label,
                    "total_speaking_time": 0.0,
                    "segments": 0,
                    "color": sp.color,
                }
            speaker_totals[label]["total_speaking_time"] += sp.total_speaking_time
            speaker_totals[label]["segments"] += sp.segment_count

    speaker_participation = sorted(
        speaker_totals.values(),
        key=lambda x: x["total_speaking_time"],
        reverse=True,
    )[:8]

    return DashboardStatsResponse(
        total_meetings=total_meetings,
        completed_meetings=completed_meetings,
        processing_meetings=processing_meetings,
        failed_meetings=failed_meetings,
        total_recorded_hours=round(total_seconds / 3600.0, 2),
        total_action_items=total_action_items,
        pending_action_items=pending_action_items,
        completed_action_items=completed_action_items,
        recent_meetings=[_serialize_meeting(m) for m in meetings[:6]],
        speaker_participation=speaker_participation,
    )


@router.post("/upload", response_model=MeetingResponse, status_code=status.HTTP_201_CREATED)
async def upload_meeting(
    file: UploadFile = File(...),
    title: str = Form(..., min_length=2, max_length=255),
    description: Optional[str] = Form(None),
    meeting_date: Optional[str] = Form(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeetingResponse:
    meeting_id = str(uuid4())
    parsed_date: Optional[datetime] = None
    if meeting_date:
        try:
            parsed_date = datetime.fromisoformat(meeting_date.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValidationError("Invalid meeting_date format. Use ISO 8601 format.") from exc

    saved_path, stored_filename, size_bytes, sha256_hex = await save_upload_file_securely(
        file, meeting_id
    )
    ext = Path(stored_filename).suffix.lstrip(".").lower()

    meeting = Meeting(
        id=meeting_id,
        user_id=current_user.id,
        title=title.strip(),
        description=description.strip() if description else None,
        meeting_date=parsed_date,
        status="uploaded",
    )
    db.add(meeting)
    db.flush()

    audio_record = AudioFile(
        meeting_id=meeting.id,
        original_filename=file.filename or stored_filename,
        stored_filename=stored_filename,
        file_path=str(saved_path),
        file_format=ext,
        mime_type=file.content_type or f"audio/{ext}",
        file_size_bytes=size_bytes,
        checksum_sha256=sha256_hex,
    )
    db.add(audio_record)
    db.commit()

    db.refresh(meeting)
    return _serialize_meeting(meeting)


@router.get("", response_model=MeetingListResponse)
def list_meetings(
    status_filter: Optional[str] = Query(None, alias="status"),
    q: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeetingListResponse:
    query = (
        db.query(Meeting)
        .options(
            joinedload(Meeting.audio_file),
            joinedload(Meeting.speakers),
            joinedload(Meeting.processing_jobs),
        )
        .filter(Meeting.user_id == current_user.id)
    )
    if status_filter:
        query = query.filter(Meeting.status == status_filter)
    if q:
        like_term = f"%{q.strip()}%"
        query = query.filter(Meeting.title.ilike(like_term))

    total = query.with_entities(func.count(Meeting.id)).scalar() or 0
    items = (
        query.order_by(Meeting.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return MeetingListResponse(items=[_serialize_meeting(m) for m in items], total=total)


@router.get("/{meeting_id}", response_model=MeetingResponse)
def get_meeting(
    meeting_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeetingResponse:
    meeting = get_owned_meeting(meeting_id, current_user, db)
    return _serialize_meeting(meeting)


@router.get("/{meeting_id}/audio")
def stream_meeting_audio(
    meeting_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    meeting = get_owned_meeting(meeting_id, current_user, db)
    if not meeting.audio_file:
        raise ResourceNotFoundError("AudioFile", meeting_id)

    # Prefer normalized WAV if processed, else original uploaded file
    candidate = meeting.audio_file.processed_audio_path or meeting.audio_file.file_path
    audio_path = Path(candidate)
    if not audio_path.exists():
        audio_path = Path(meeting.audio_file.file_path)
    if not audio_path.exists():
        raise ResourceNotFoundError("AudioFile on disk", meeting_id)

    media_type = (
        "audio/wav" if audio_path.suffix.lower() == ".wav" else meeting.audio_file.mime_type
    )
    return FileResponse(path=str(audio_path), media_type=media_type, filename=audio_path.name)


@router.put("/{meeting_id}/speakers/{speaker_id}", response_model=SpeakerResponse)
def rename_speaker(
    meeting_id: str,
    speaker_id: str,
    payload: SpeakerUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SpeakerResponse:
    get_owned_meeting(meeting_id, current_user, db)
    speaker = (
        db.query(Speaker)
        .filter(Speaker.id == speaker_id, Speaker.meeting_id == meeting_id)
        .first()
    )
    if not speaker:
        raise ResourceNotFoundError("Speaker", speaker_id)

    speaker.display_name = payload.display_name.strip() if payload.display_name else None
    db.commit()
    db.refresh(speaker)
    return SpeakerResponse.model_validate(speaker)


@router.delete("/{meeting_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_meeting(
    meeting_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    meeting = get_owned_meeting(meeting_id, current_user, db)
    # Remove FAISS vectors for this meeting if index exists
    try:
        from app.services.search.vector_store import get_vector_store
        get_vector_store().remove_meeting(meeting.id)
    except Exception:
        pass
    db.delete(meeting)
    db.commit()
    delete_meeting_files(meeting_id)
