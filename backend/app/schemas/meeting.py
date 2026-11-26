"""Meeting, audio file, speaker, processing job, and dashboard schemas."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class AudioFileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    original_filename: str
    file_format: str
    mime_type: str
    file_size_bytes: int
    sample_rate: int
    channels: int
    duration_seconds: float
    created_at: datetime


class SpeakerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    meeting_id: str
    speaker_label: str
    display_name: Optional[str] = None
    color: str
    total_speaking_time: float
    speaking_percentage: float
    segment_count: int
    word_count: int


class SpeakerUpdate(BaseModel):
    display_name: Optional[str] = Field(None, max_length=128)


class ProcessingJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    meeting_id: str
    celery_task_id: Optional[str] = None
    status: str
    current_stage: str
    progress_percent: int
    stage_details: Dict[str, Any] = Field(default_factory=dict)
    retry_count: int
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class MeetingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    title: str
    description: Optional[str] = None
    meeting_date: Optional[datetime] = None
    status: str
    language: Optional[str] = None
    duration_seconds: float
    speaker_count: int
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    audio_file: Optional[AudioFileResponse] = None
    speakers: List[SpeakerResponse] = Field(default_factory=list)
    latest_job: Optional[ProcessingJobResponse] = None


class MeetingListResponse(BaseModel):
    items: List[MeetingResponse]
    total: int


class DashboardStatsResponse(BaseModel):
    total_meetings: int
    completed_meetings: int
    processing_meetings: int
    failed_meetings: int
    total_recorded_hours: float
    total_action_items: int
    pending_action_items: int
    completed_action_items: int
    recent_meetings: List[MeetingResponse]
    speaker_participation: List[Dict[str, Any]]
