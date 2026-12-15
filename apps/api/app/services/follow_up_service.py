from datetime import date
from uuid import UUID

from fastapi import status
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.follow_up import FollowUpStatus, FollowUpTask
from app.models.user import User, utc_now
from app.repositories import application_repository, follow_up_repository
from app.schemas.follow_up import (
    FollowUpCreateRequest,
    FollowUpResponse,
    FollowUpUpdateRequest,
)
from app.services import idempotency_service


def _serialize_follow_up(task: FollowUpTask, company_name: str | None = None, role_title: str | None = None) -> FollowUpResponse:
    """Serialize a FollowUpTask alongside parent application context."""
    parent = getattr(task, "application", None)
    return FollowUpResponse(
        id=task.id,
        user_id=task.user_id,
        application_id=task.application_id,
        company_name=company_name if company_name is not None else (parent.company_name if parent else None),
        role_title=role_title if role_title is not None else (parent.role_title if parent else None),
        title=task.title,
        due_date=task.due_date,
        status=task.status,
        notes=task.notes,
        completed_at=task.completed_at,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


def create_follow_up(
    db: Session,
    *,
    user: User,
    payload: FollowUpCreateRequest,
    idempotency_key: str | None = None,
) -> FollowUpResponse:
    """Create a follow-up task linked to an owned application."""
    endpoint = "POST:/api/v1/follow-ups"
    request_hash = idempotency_service.compute_request_hash(payload.model_dump(mode="json"))

    cached = idempotency_service.lookup_idempotent_response(
        db,
        user_id=user.id,
        key=idempotency_key,
        endpoint=endpoint,
        request_hash=request_hash,
    )
    if cached is not None:
        return FollowUpResponse.model_validate(cached[1])

    application = application_repository.get_application_by_id_for_user(
        db, application_id=payload.application_id, user_id=user.id
    )
    if application is None:
        raise NotFoundError("Job application not found.")

    duplicate = follow_up_repository.find_duplicate_pending_follow_up(
        db,
        user_id=user.id,
        application_id=payload.application_id,
        title=payload.title,
        due_date=payload.due_date,
    )
    if duplicate is not None:
        raise ConflictError("An identical pending follow-up task already exists for this date.")

    task = follow_up_repository.create_follow_up(
        db,
        user_id=user.id,
        application_id=payload.application_id,
        title=payload.title,
        due_date=payload.due_date,
        notes=payload.notes,
    )

    application_repository.create_application_event(
        db,
        application_id=application.id,
        event_type="follow_up_created",
        old_value=None,
        new_value=payload.due_date.isoformat(),
        description=f"Follow-up scheduled: {task.title} (due {payload.due_date.isoformat()}).",
    )

    response = _serialize_follow_up(
        task, company_name=application.company_name, role_title=application.role_title
    )
    idempotency_service.store_idempotent_response(
        db,
        user_id=user.id,
        key=idempotency_key,
        endpoint=endpoint,
        request_hash=request_hash,
        response_status=status.HTTP_201_CREATED,
        response_body=response.model_dump(mode="json"),
    )

    db.commit()
    return response


def list_follow_ups(
    db: Session,
    *,
    user: User,
    status_filter: FollowUpStatus | None = None,
    due_before: date | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[FollowUpResponse], int]:
    """List follow-up tasks owned by the user."""
    items, total = follow_up_repository.list_follow_ups(
        db,
        user_id=user.id,
        status=status_filter.value if status_filter else None,
        due_before=due_before,
        limit=limit,
        offset=offset,
    )
    return [_serialize_follow_up(item) for item in items], total


def get_follow_up(db: Session, *, user: User, follow_up_id: UUID) -> FollowUpResponse:
    """Retrieve a single follow-up task owned by the user."""
    task = follow_up_repository.get_follow_up_by_id_for_user(
        db, follow_up_id=follow_up_id, user_id=user.id
    )
    if task is None:
        raise NotFoundError("Follow-up task not found.")
    return _serialize_follow_up(task)


def update_follow_up(
    db: Session,
    *,
    user: User,
    follow_up_id: UUID,
    payload: FollowUpUpdateRequest,
) -> FollowUpResponse:
    """Update or complete an owned follow-up task."""
    task = follow_up_repository.get_follow_up_by_id_for_user(
        db, follow_up_id=follow_up_id, user_id=user.id
    )
    if task is None:
        raise NotFoundError("Follow-up task not found.")

    updates = payload.model_dump(exclude_unset=True)
    previous_status = task.status

    if "title" in updates and updates["title"] is not None:
        task.title = " ".join(updates["title"].split())
    if "due_date" in updates and updates["due_date"] is not None:
        task.due_date = updates["due_date"]
    if "notes" in updates:
        task.notes = updates["notes"]
    if "status" in updates and updates["status"] is not None:
        new_status = updates["status"].value
        task.status = new_status
        if new_status == FollowUpStatus.COMPLETED.value and previous_status != FollowUpStatus.COMPLETED.value:
            task.completed_at = utc_now()
            application_repository.create_application_event(
                db,
                application_id=task.application_id,
                event_type="follow_up_completed",
                old_value=previous_status,
                new_value=new_status,
                description=f"Completed follow-up: {task.title}.",
            )
        elif new_status == FollowUpStatus.PENDING.value:
            task.completed_at = None

    db.commit()
    db.refresh(task)
    return _serialize_follow_up(task)
