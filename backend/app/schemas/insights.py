"""NLP insights, summary, decisions, topics, entities, and analytics schemas."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class MeetingSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    meeting_id: str
    concise_summary: str
    detailed_summary: str
    key_points: List[str]
    keywords: List[Dict[str, Any]]
    overall_sentiment: str
    sentiment_breakdown: Dict[str, Any]
    model_used: str
    created_at: datetime


class DecisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    meeting_id: str
    decision_text: str
    context: Optional[str] = None
    timestamp_seconds: Optional[float] = None
    speaker_label: Optional[str] = None
    confidence: Optional[float] = None
    created_at: datetime


class TopicResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    meeting_id: str
    topic_index: int
    name: str
    keywords: List[str]
    relevance_score: float
    segment_count: int
    start_time: Optional[float] = None
    end_time: Optional[float] = None


class EntityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    meeting_id: str
    text: str
    label: str
    mention_count: int
    first_timestamp: Optional[float] = None


class SpeakerAnalyticsItem(BaseModel):
    speaker_label: str
    display_name: Optional[str] = None
    color: str
    total_speaking_time: float
    speaking_percentage: float
    segment_count: int
    word_count: int
    avg_segment_duration: float


class TimelinePoint(BaseModel):
    bucket_start: float
    bucket_end: float
    label: str
    speakers: Dict[str, float]


class AnalyticsResponse(BaseModel):
    meeting_id: str
    duration_seconds: float
    total_segments: int
    total_words: int
    speaker_count: int
    speakers: List[SpeakerAnalyticsItem]
    timeline: List[TimelinePoint]
    sentiment_distribution: Dict[str, int]
    entities: List[EntityResponse] = Field(default_factory=list)
