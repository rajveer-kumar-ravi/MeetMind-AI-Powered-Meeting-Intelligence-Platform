"""Conversational semantic search schemas."""

from typing import List, Optional

from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=1000)
    meeting_id: Optional[str] = None
    top_k: int = Field(5, ge=1, le=20)


class SearchHit(BaseModel):
    chunk_id: str
    meeting_id: str
    meeting_title: str
    source_type: str  # "transcript_segment" or "summary"
    speaker_label: Optional[str] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    text: str
    similarity_score: float


class SearchResponse(BaseModel):
    query: str
    answer: str
    evidence_found: bool
    answer_mode: str  # "extractive" or "llm_synthesized"
    hits: List[SearchHit]
