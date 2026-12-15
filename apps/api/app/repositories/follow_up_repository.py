from datetime import date
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.follow_up import FollowUpStatus, FollowUpTask


def get_follow_up_by_id_for_user(
    db: Session,
    follow_up_id: UUID,
    user_id: UUID,
) -> FollowUpTask | None:
    """Fetch a follow-up task owned by the user with its parent application."""
    stmt = (
        select(FollowUpTask)
        .options(joinedload(FollowUpTask.application))
        .where(
            FollowUpTask.id == follow_up_id,
            FollowUpTask.user_id == user_id,
        )
    )
    return db.scalar(stmt)


def find_duplicate_pending_follow_up(
    db: Session,
    *,
    user_id: UUID,
    application_id: UUID,
    title: str,
    due_date: date,
) -> FollowUpTask | None:
    """Check if an identical pending follow-up task already exists."""
    normalized_title = " ".join(title.strip().lower().split())
    stmt = select(FollowUpTask).where(
        FollowUpTask.user_id == user_id,
        FollowUpTask.application_id == application_id,
        FollowUpTask.status == FollowUpStatus.PENDING.value,
        FollowUpTask.due_date == due_date,
        func.lower(FollowUpTask.title) == normalized_title,
    )
    return db.scalar(stmt)


def create_follow_up(
    db: Session,
    *,
    user_id: UUID,
    application_id: UUID,
    title: str,
    due_date: date,
    notes: str | None = None,
) -> FollowUpTask:
    """Create a pending follow-up task inside the current transaction."""
    task = FollowUpTask(
        user_id=user_id,
        application_id=application_id,
        title=title,
        due_date=due_date,
        status=FollowUpStatus.PENDING.value,
        notes=notes,
    )
    db.add(task)
    db.flush()
    db.refresh(task)
    return task


def list_follow_ups(
    db: Session,
    *,
    user_id: UUID,
    status: str | None = None,
    due_before: date | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[FollowUpTask], int]:
    """List user follow-up tasks ordered by due date with total count."""
    filters = [FollowUpTask.user_id == user_id]
    if status is not None:
        filters.append(FollowUpTask.status == status)
    if due_before is not None:
        filters.append(FollowUpTask.due_date <= due_before)

    count_stmt = select(func.count()).select_from(FollowUpTask).where(*filters)
    total = db.scalar(count_stmt) or 0

    items_stmt = (
        select(FollowUpTask)
        .options(joinedload(FollowUpTask.application))
        .where(*filters)
        .order_by(FollowUpTask.due_date.asc(), FollowUpTask.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    items = list(db.scalars(items_stmt).all())
    return items, total
