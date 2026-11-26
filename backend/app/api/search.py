"""Conversational semantic search endpoint."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_meeting
from app.database.session import get_db
from app.models.models import User
from app.schemas.search import SearchRequest, SearchResponse
from app.services.search.qa_service import answer_meeting_question

router = APIRouter(prefix="/search", tags=["Semantic Search"])


@router.post("", response_model=SearchResponse)
def semantic_search(
    payload: SearchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SearchResponse:
    if payload.meeting_id:
        get_owned_meeting(payload.meeting_id, current_user, db)

    return answer_meeting_question(
        query=payload.query,
        user_id=current_user.id,
        db=db,
        meeting_id=payload.meeting_id,
        top_k=payload.top_k,
    )
