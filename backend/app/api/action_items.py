"""Action item CRUD and filtering endpoints."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, get_owned_meeting
from app.core.exceptions import PermissionDeniedError, ResourceNotFoundError
from app.database.session import get_db
from app.models.models import ActionItem, User
from app.schemas.action_item import ActionItemCreate, ActionItemResponse, ActionItemUpdate

router = APIRouter(prefix="/action-items", tags=["Action Items"])


def _to_response(item: ActionItem) -> ActionItemResponse:
    return ActionItemResponse(
        id=item.id,
        meeting_id=item.meeting_id,
        meeting_title=item.meeting.title if item.meeting else None,
        user_id=item.user_id,
        title=item.title,
        description=item.description,
        assigned_to=item.assigned_to,
        deadline=item.deadline,
        priority=item.priority,
        status=item.status,
        related_discussion=item.related_discussion,
        timestamp_seconds=item.timestamp_seconds,
        source_segment_id=item.source_segment_id,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


@router.get("", response_model=List[ActionItemResponse])
def list_action_items(
    meeting_id: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    priority: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[ActionItemResponse]:
    query = (
        db.query(ActionItem)
        .options(joinedload(ActionItem.meeting))
        .filter(ActionItem.user_id == current_user.id)
    )
    if meeting_id:
        query = query.filter(ActionItem.meeting_id == meeting_id)
    if status_filter:
        query = query.filter(ActionItem.status == status_filter)
    if priority:
        query = query.filter(ActionItem.priority == priority)
    if q:
        term = f"%{q.strip()}%"
        query = query.filter(
            (ActionItem.title.ilike(term))
            | (ActionItem.description.ilike(term))
            | (ActionItem.assigned_to.ilike(term))
        )

    items = query.order_by(ActionItem.created_at.desc()).all()
    return [_to_response(i) for i in items]


@router.post("", response_model=ActionItemResponse, status_code=status.HTTP_201_CREATED)
def create_action_item(
    payload: ActionItemCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ActionItemResponse:
    meeting = get_owned_meeting(payload.meeting_id, current_user, db)
    item = ActionItem(
        meeting_id=meeting.id,
        user_id=current_user.id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        assigned_to=payload.assigned_to.strip() if payload.assigned_to else None,
        deadline=payload.deadline.strip() if payload.deadline else None,
        priority=payload.priority,
        status=payload.status,
        related_discussion=payload.related_discussion,
        timestamp_seconds=payload.timestamp_seconds,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    item.meeting = meeting
    return _to_response(item)


@router.put("/{task_id}", response_model=ActionItemResponse)
def update_action_item(
    task_id: str,
    payload: ActionItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ActionItemResponse:
    item = (
        db.query(ActionItem)
        .options(joinedload(ActionItem.meeting))
        .filter(ActionItem.id == task_id)
        .first()
    )
    if not item:
        raise ResourceNotFoundError("ActionItem", task_id)
    if item.user_id != current_user.id and current_user.role != "admin":
        raise PermissionDeniedError()

    if payload.title is not None:
        item.title = payload.title.strip()
    if payload.description is not None:
        item.description = payload.description.strip()
    if payload.assigned_to is not None:
        item.assigned_to = payload.assigned_to.strip() or None
    if payload.deadline is not None:
        item.deadline = payload.deadline.strip() or None
    if payload.priority is not None:
        item.priority = payload.priority
    if payload.status is not None:
        item.status = payload.status

    db.commit()
    db.refresh(item)
    return _to_response(item)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_action_item(
    task_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    item = db.query(ActionItem).filter(ActionItem.id == task_id).first()
    if not item:
        raise ResourceNotFoundError("ActionItem", task_id)
    if item.user_id != current_user.id and current_user.role != "admin":
        raise PermissionDeniedError()

    db.delete(item)
    db.commit()
