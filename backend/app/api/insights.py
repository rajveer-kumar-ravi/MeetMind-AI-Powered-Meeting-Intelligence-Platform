"""NLP insights endpoints: summary, decisions, topics, entities, and analytics."""

from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_meeting
from app.core.exceptions import ResourceNotFoundError
from app.database.session import get_db
from app.models.models import (
    Decision,
    Entity,
    MeetingSummary,
    Speaker,
    Topic,
    TranscriptSegment,
    User,
)
from app.schemas.insights import (
    AnalyticsResponse,
    DecisionResponse,
    EntityResponse,
    MeetingSummaryResponse,
    SpeakerAnalyticsItem,
    TimelinePoint,
    TopicResponse,
)

router = APIRouter(prefix="/meetings", tags=["Insights & Analytics"])


@router.get("/{meeting_id}/summary", response_model=MeetingSummaryResponse)
def get_meeting_summary(
    meeting_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeetingSummaryResponse:
    meeting = get_owned_meeting(meeting_id, current_user, db)
    summary = db.query(MeetingSummary).filter(MeetingSummary.meeting_id == meeting.id).first()
    if not summary:
        raise ResourceNotFoundError("MeetingSummary", meeting_id)
    return MeetingSummaryResponse.model_validate(summary)


@router.get("/{meeting_id}/decisions", response_model=List[DecisionResponse])
def get_meeting_decisions(
    meeting_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[DecisionResponse]:
    meeting = get_owned_meeting(meeting_id, current_user, db)
    decisions = (
        db.query(Decision)
        .filter(Decision.meeting_id == meeting.id)
        .order_by(Decision.timestamp_seconds.asc())
        .all()
    )
    return [DecisionResponse.model_validate(d) for d in decisions]


@router.get("/{meeting_id}/topics", response_model=List[TopicResponse])
def get_meeting_topics(
    meeting_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[TopicResponse]:
    meeting = get_owned_meeting(meeting_id, current_user, db)
    topics = (
        db.query(Topic)
        .filter(Topic.meeting_id == meeting.id)
        .order_by(Topic.topic_index.asc())
        .all()
    )
    return [TopicResponse.model_validate(t) for t in topics]


@router.get("/{meeting_id}/entities", response_model=List[EntityResponse])
def get_meeting_entities(
    meeting_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[EntityResponse]:
    meeting = get_owned_meeting(meeting_id, current_user, db)
    entities = (
        db.query(Entity)
        .filter(Entity.meeting_id == meeting.id)
        .order_by(Entity.mention_count.desc())
        .all()
    )
    return [EntityResponse.model_validate(e) for e in entities]


@router.get("/{meeting_id}/analytics", response_model=AnalyticsResponse)
def get_meeting_analytics(
    meeting_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalyticsResponse:
    meeting = get_owned_meeting(meeting_id, current_user, db)
    speakers = (
        db.query(Speaker)
        .filter(Speaker.meeting_id == meeting.id)
        .order_by(Speaker.total_speaking_time.desc())
        .all()
    )
    segments = (
        db.query(TranscriptSegment)
        .filter(TranscriptSegment.meeting_id == meeting.id)
        .order_by(TranscriptSegment.start_time.asc())
        .all()
    )
    entities = (
        db.query(Entity)
        .filter(Entity.meeting_id == meeting.id)
        .order_by(Entity.mention_count.desc())
        .all()
    )

    speaker_items = [
        SpeakerAnalyticsItem(
            speaker_label=sp.speaker_label,
            display_name=sp.display_name,
            color=sp.color,
            total_speaking_time=round(sp.total_speaking_time, 2),
            speaking_percentage=round(sp.speaking_percentage, 1),
            segment_count=sp.segment_count,
            word_count=sp.word_count,
            avg_segment_duration=(
                round(sp.total_speaking_time / sp.segment_count, 2)
                if sp.segment_count > 0
                else 0.0
            ),
        )
        for sp in speakers
    ]

    # Build participation timeline from actual segment timestamps
    total_duration = meeting.duration_seconds or (
        max((s.end_time for s in segments), default=0.0)
    )
    timeline: List[TimelinePoint] = []
    if total_duration > 0 and segments:
        num_buckets = min(12, max(4, int(total_duration // 30) + 1))
        bucket_size = total_duration / num_buckets
        speaker_name_map = {
            sp.speaker_label: (sp.display_name or sp.speaker_label) for sp in speakers
        }

        for i in range(num_buckets):
            b_start = i * bucket_size
            b_end = (i + 1) * bucket_size
            bucket_speakers: dict[str, float] = {
                (sp.display_name or sp.speaker_label): 0.0 for sp in speakers
            }
            for seg in segments:
                overlap_start = max(b_start, seg.start_time)
                overlap_end = min(b_end, seg.end_time)
                if overlap_end > overlap_start:
                    name = speaker_name_map.get(seg.speaker_label, seg.speaker_label)
                    bucket_speakers[name] = round(
                        bucket_speakers.get(name, 0.0) + (overlap_end - overlap_start),
                        2,
                    )
            mins = int(b_start // 60)
            secs = int(b_start % 60)
            timeline.append(
                TimelinePoint(
                    bucket_start=round(b_start, 2),
                    bucket_end=round(b_end, 2),
                    label=f"{mins:02d}:{secs:02d}",
                    speakers=bucket_speakers,
                )
            )

    sentiment_dist = {"positive": 0, "neutral": 0, "negative": 0}
    total_words = 0
    for seg in segments:
        total_words += len(seg.text.split())
        if seg.sentiment_label in sentiment_dist:
            sentiment_dist[seg.sentiment_label] += 1

    return AnalyticsResponse(
        meeting_id=meeting.id,
        duration_seconds=round(total_duration, 2),
        total_segments=len(segments),
        total_words=total_words,
        speaker_count=len(speakers),
        speakers=speaker_items,
        timeline=timeline,
        sentiment_distribution=sentiment_dist,
        entities=[EntityResponse.model_validate(e) for e in entities],
    )
