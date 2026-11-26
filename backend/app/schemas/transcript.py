"""Transcript segment schemas."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class TranscriptSegmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    meeting_id: str
    speaker_id: Optional[str] = None
    speaker_label: str
    speaker_display_name: Optional[str] = None
    segment_index: int
    start_time: float
    end_time: float
    text: str
    original_text: str
    is_edited: bool
    confidence: Optional[float] = None
    sentiment_label: Optional[str] = None
    sentiment_score: Optional[float] = None
    word_timestamps: Optional[List[Dict[str, Any]]] = None
    created_at: datetime


class TranscriptSegmentUpdate(BaseModel):
    text: Optional[str] = Field(None, min_length=1)
    speaker_label: Optional[str] = Field(None, min_length=1, max_length=64)


class TranscriptResponse(BaseModel):
    meeting_id: str
    language: Optional[str] = None
    duration_seconds: float
    segments: List[TranscriptSegmentResponse]
