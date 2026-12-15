from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy.orm import Session

from app.dependencies.auth import get_current_user
from app.dependencies.database import get_db
from app.models.follow_up import FollowUpStatus
from app.models.user import User
from app.schemas.follow_up import (
    FollowUpCreateRequest,
    FollowUpListResponse,
    FollowUpResponse,
    FollowUpUpdateRequest,
)
from app.services import follow_up_service

router = APIRouter(prefix="/follow-ups", tags=["follow-ups"])


@router.post(
    "",
    response_model=FollowUpResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a follow-up task",
)
def create_follow_up(
    payload: FollowUpCreateRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FollowUpResponse:
    """Create a follow-up task linked to one of the user's applications."""
    return follow_up_service.create_follow_up(
        db,
        user=current_user,
        payload=payload,
        idempotency_key=idempotency_key,
    )


@router.get(
    "",
    response_model=FollowUpListResponse,
    summary="List follow-up tasks",
)
def list_follow_ups(
    status_filter: FollowUpStatus | None = Query(default=None, alias="status"),
    due_before: date | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FollowUpListResponse:
    """List upcoming, overdue, or completed follow-up tasks for the user."""
    items, total = follow_up_service.list_follow_ups(
        db,
        user=current_user,
        status_filter=status_filter,
        due_before=due_before,
        limit=limit,
        offset=offset,
    )
    return FollowUpListResponse(total=total, follow_ups=items)


@router.get(
    "/{follow_up_id}",
    response_model=FollowUpResponse,
    summary="Get a single follow-up task",
)
def get_follow_up(
    follow_up_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FollowUpResponse:
    """Retrieve an owned follow-up task by UUID."""
    return follow_up_service.get_follow_up(
        db, user=current_user, follow_up_id=follow_up_id
    )


@router.patch(
    "/{follow_up_id}",
    response_model=FollowUpResponse,
    summary="Update or complete a follow-up task",
)
def update_follow_up(
    follow_up_id: UUID,
    payload: FollowUpUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FollowUpResponse:
    """Update or mark complete an owned follow-up task."""
    return follow_up_service.update_follow_up(
        db,
        user=current_user,
        follow_up_id=follow_up_id,
        payload=payload,
    )
