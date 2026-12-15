from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.application_event import ApplicationEvent
from app.models.job_application import JobApplication


def normalize_company_name(company_name: str) -> str:
    """Normalize company name for consistent duplicate detection and search."""
    return " ".join(company_name.strip().lower().split())


def get_application_by_id_for_user(
    db: Session,
    application_id: UUID,
    user_id: UUID,
) -> JobApplication | None:
    """Fetch a job application only if it belongs to the specified user."""
    stmt = select(JobApplication).where(
        JobApplication.id == application_id,
        JobApplication.user_id == user_id,
    )
    return db.scalar(stmt)


def find_potential_duplicates(
    db: Session,
    *,
    user_id: UUID,
    company_name: str,
    role_title: str,
    application_date: date,
) -> list[JobApplication]:
    """Find existing user applications matching company + (role or date)."""
    normalized_company = normalize_company_name(company_name)
    normalized_role = " ".join(role_title.strip().lower().split())

    stmt = (
        select(JobApplication)
        .where(
            JobApplication.user_id == user_id,
            JobApplication.company_name_normalized == normalized_company,
            or_(
                func.lower(JobApplication.role_title) == normalized_role,
                JobApplication.application_date == application_date,
            ),
        )
        .order_by(JobApplication.application_date.desc())
        .limit(5)
    )
    return list(db.scalars(stmt).all())


def create_application(
    db: Session,
    *,
    user_id: UUID,
    company_name: str,
    role_title: str,
    status: str,
    application_date: date,
    source: str | None = None,
    salary_amount: Decimal | None = None,
    salary_currency: str | None = None,
    salary_period: str | None = None,
    job_url: str | None = None,
    location: str | None = None,
    notes: str | None = None,
) -> JobApplication:
    """Create a job application row inside the current transaction."""
    application = JobApplication(
        user_id=user_id,
        company_name=company_name,
        company_name_normalized=normalize_company_name(company_name),
        role_title=role_title,
        status=status,
        application_date=application_date,
        source=source,
        salary_amount=salary_amount,
        salary_currency=salary_currency,
        salary_period=salary_period,
        job_url=job_url,
        location=location,
        notes=notes,
    )
    db.add(application)
    db.flush()
    db.refresh(application)
    return application


def create_application_event(
    db: Session,
    *,
    application_id: UUID,
    event_type: str,
    old_value: str | None = None,
    new_value: str | None = None,
    description: str | None = None,
) -> ApplicationEvent:
    """Append an immutable audit event to an application."""
    event = ApplicationEvent(
        application_id=application_id,
        event_type=event_type,
        old_value=old_value,
        new_value=new_value,
        description=description,
    )
    db.add(event)
    db.flush()
    db.refresh(event)
    return event


def search_applications(
    db: Session,
    *,
    user_id: UUID,
    status: str | None = None,
    company_name: str | None = None,
    role_title: str | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[JobApplication], int]:
    """Query user-owned applications with filters and total count."""
    filters = [JobApplication.user_id == user_id]

    if status is not None:
        filters.append(JobApplication.status == status)
    if company_name:
        normalized = normalize_company_name(company_name)
        filters.append(JobApplication.company_name_normalized.contains(normalized))
    if role_title:
        filters.append(func.lower(JobApplication.role_title).contains(role_title.strip().lower()))
    if from_date is not None:
        filters.append(JobApplication.application_date >= from_date)
    if to_date is not None:
        filters.append(JobApplication.application_date <= to_date)

    count_stmt = select(func.count()).select_from(JobApplication).where(*filters)
    total = db.scalar(count_stmt) or 0

    items_stmt = (
        select(JobApplication)
        .where(*filters)
        .order_by(JobApplication.application_date.desc(), JobApplication.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    items = list(db.scalars(items_stmt).all())
    return items, total


def list_events_for_application(
    db: Session,
    *,
    application_id: UUID,
) -> list[ApplicationEvent]:
    """Return audit trail events for an application ordered newest-first."""
    stmt = (
        select(ApplicationEvent)
        .where(ApplicationEvent.application_id == application_id)
        .order_by(ApplicationEvent.created_at.desc())
    )
    return list(db.scalars(stmt).all())
