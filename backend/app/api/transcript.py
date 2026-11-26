"""Transcript retrieval and manual segment editing endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_meeting
from app.core.exceptions import PermissionDeniedError, ResourceNotFoundError
from app.database.session import get_db
from app.models.models import Speaker, TranscriptSegment, User
from app.schemas.transcript import (
    TranscriptResponse,
    TranscriptSegmentResponse,
    TranscriptSegmentUpdate,
)

router = APIRouter(tags=["Transcript"])


def _segment_to_schema(seg: TranscriptSegment, speaker_map: dict[str, Speaker]) -> TranscriptSegmentResponse:
    sp = speaker_map.get(seg.speaker_id or "")
    display_name = sp.display_name if sp else None
    return TranscriptSegmentResponse(
        id=seg.id,
        meeting_id=seg.meeting_id,
        speaker_id=seg.speaker_id,
        speaker_label=seg.speaker_label,
        speaker_display_name=display_name,
        segment_index=seg.segment_index,
        start_time=seg.start_time,
        end_time=seg.end_time,
        text=seg.text,
        original_text=seg.original_text,
        is_edited=seg.is_edited,
        confidence=seg.confidence,
        sentiment_label=seg.sentiment_label,
        sentiment_score=seg.sentiment_score,
        word_timestamps=seg.word_timestamps,
        created_at=seg.created_at,
    )


@router.get("/meetings/{meeting_id}/transcript", response_model=TranscriptResponse)
def get_transcript(
    meeting_id: str,
    q: str | None = Query(None),
    speaker: str | None = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TranscriptResponse:
    meeting = get_owned_meeting(meeting_id, current_user, db)
    speakers = db.query(Speaker).filter(Speaker.meeting_id == meeting.id).all()
    speaker_map = {s.id: s for s in speakers}

    query = db.query(TranscriptSegment).filter(TranscriptSegment.meeting_id == meeting.id)
    if speaker:
        query = query.filter(TranscriptSegment.speaker_label == speaker)
    if q:
        query = query.filter(TranscriptSegment.text.ilike(f"%{q.strip()}%"))

    segments = query.order_by(TranscriptSegment.segment_index.asc()).all()
    return TranscriptResponse(
        meeting_id=meeting.id,
        language=meeting.language,
        duration_seconds=meeting.duration_seconds,
        segments=[_segment_to_schema(seg, speaker_map) for seg in segments],
    )


@router.put("/transcript/{segment_id}", response_model=TranscriptSegmentResponse)
def update_transcript_segment(
    segment_id: str,
    payload: TranscriptSegmentUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TranscriptSegmentResponse:
    segment = db.query(TranscriptSegment).filter(TranscriptSegment.id == segment_id).first()
    if not segment:
        raise ResourceNotFoundError("TranscriptSegment", segment_id)

    meeting = get_owned_meeting(segment.meeting_id, current_user, db)
    if meeting.user_id != current_user.id and current_user.role != "admin":
        raise PermissionDeniedError()

    if payload.text is not None:
        cleaned = payload.text.strip()
        if cleaned != segment.text:
            segment.text = cleaned
            segment.is_edited = True

    if payload.speaker_label is not None:
        label = payload.speaker_label.strip()
        speaker = (
            db.query(Speaker)
            .filter(Speaker.meeting_id == meeting.id, Speaker.speaker_label == label)
            .first()
        )
        segment.speaker_label = label
        if speaker:
            segment.speaker_id = speaker.id

    db.commit()
    db.refresh(segment)
    speakers = db.query(Speaker).filter(Speaker.meeting_id == meeting.id).all()
    speaker_map = {s.id: s for s in speakers}
    return _segment_to_schema(segment, speaker_map)
