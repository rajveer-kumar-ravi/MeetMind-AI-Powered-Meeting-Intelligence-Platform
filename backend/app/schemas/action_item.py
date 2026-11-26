"""Action item CRUD schemas."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

ActionPriority = Literal["low", "medium", "high"]
ActionStatus = Literal["pending", "in_progress", "completed"]


class ActionItemCreate(BaseModel):
    meeting_id: str
    title: str = Field(..., min_length=2, max_length=255)
    description: str = Field(..., min_length=2)
    assigned_to: Optional[str] = Field(None, max_length=128)
    deadline: Optional[str] = Field(None, max_length=128)
    priority: ActionPriority = "medium"
    status: ActionStatus = "pending"
    related_discussion: Optional[str] = None
    timestamp_seconds: Optional[float] = None


class ActionItemUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=2, max_length=255)
    description: Optional[str] = Field(None, min_length=2)
    assigned_to: Optional[str] = Field(None, max_length=128)
    deadline: Optional[str] = Field(None, max_length=128)
    priority: Optional[ActionPriority] = None
    status: Optional[ActionStatus] = None


class ActionItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    meeting_id: str
    meeting_title: Optional[str] = None
    user_id: str
    title: str
    description: str
    assigned_to: Optional[str] = None
    deadline: Optional[str] = None
    priority: str
    status: str
    related_discussion: Optional[str] = None
    timestamp_seconds: Optional[float] = None
    source_segment_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime
