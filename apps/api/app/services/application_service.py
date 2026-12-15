from datetime import date
from uuid import UUID

from fastapi import status
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.application_event import ApplicationEvent
from app.models.job_application import ApplicationStatus, JobApplication
from app.models.user import User
from app.repositories import application_repository
from app.schemas.application import (
    ApplicationCreateRequest,
    ApplicationResponse,
    ApplicationUpdateRequest,
)
from app.services import idempotency_service


def create_application(
    db: Session,
    *,
    user: User,
    payload: ApplicationCreateRequest,
    idempotency_key: str | None = None,
) -> ApplicationResponse:
    """Create a job application with duplicate detection, audit event, and idempotency."""
    endpoint = "POST:/api/v1/applications"
    request_hash = idempotency_service.compute_request_hash(payload.model_dump(mode="json"))

    cached = idempotency_service.lookup_idempotent_response(
        db,
        user_id=user.id,
        key=idempotency_key,
        endpoint=endpoint,
        request_hash=request_hash,
    )
    if cached is not None:
        return ApplicationResponse.model_validate(cached[1])

    if not payload.allow_duplicate:
        duplicates = application_repository.find_potential_duplicates(
            db,
            user_id=user.id,
            company_name=payload.company_name,
            role_title=payload.role_title,
            application_date=payload.application_date,
        )
        if duplicates:
            raise ConflictError(
                "A similar job application already exists.",
                details={
                    "duplicates": [
                        {
                            "id": str(item.id),
                            "company_name": item.company_name,
                            "role_title": item.role_title,
                            "status": item.status,
                            "application_date": item.application_date.isoformat(),
                        }
                        for item in duplicates
                    ]
                },
            )

    application = application_repository.create_application(
        db,
        user_id=user.id,
        company_name=payload.company_name,
        role_title=payload.role_title,
        status=payload.status.value,
        application_date=payload.application_date,
        source=payload.source,
        salary_amount=payload.salary_amount,
        salary_currency=payload.salary_currency,
        salary_period=payload.salary_period.value if payload.salary_period else None,
        job_url=payload.job_url,
        location=payload.location,
        notes=payload.notes,
    )

    application_repository.create_application_event(
        db,
        application_id=application.id,
        event_type="created",
        old_value=None,
        new_value=application.status,
        description=f"Application created for {application.company_name} ({application.role_title}).",
    )

    response = ApplicationResponse.model_validate(application)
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


def list_applications(
    db: Session,
    *,
    user: User,
    status_filter: ApplicationStatus | None = None,
    company_name: str | None = None,
    role_title: str | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[JobApplication], int]:
    """List or search applications belonging to the authenticated user."""
    return application_repository.search_applications(
        db,
        user_id=user.id,
        status=status_filter.value if status_filter else None,
        company_name=company_name,
        role_title=role_title,
        from_date=from_date,
        to_date=to_date,
        limit=limit,
        offset=offset,
    )


def get_application(db: Session, *, user: User, application_id: UUID) -> JobApplication:
    """Retrieve a single application owned by the user."""
    application = application_repository.get_application_by_id_for_user(
        db, application_id=application_id, user_id=user.id
    )
    if application is None:
        raise NotFoundError("Job application not found.")
    return application


def update_application(
    db: Session,
    *,
    user: User,
    application_id: UUID,
    payload: ApplicationUpdateRequest,
    idempotency_key: str | None = None,
) -> ApplicationResponse:
    """Update an owned application and append an audit event inside one transaction."""
    endpoint = f"PATCH:/api/v1/applications/{application_id}"
    request_hash = idempotency_service.compute_request_hash(payload.model_dump(mode="json"))

    cached = idempotency_service.lookup_idempotent_response(
        db,
        user_id=user.id,
        key=idempotency_key,
        endpoint=endpoint,
        request_hash=request_hash,
    )
    if cached is not None:
        return ApplicationResponse.model_validate(cached[1])

    application = get_application(db, user=user, application_id=application_id)

    updates = payload.model_dump(exclude_unset=True)
    status_note = updates.pop("status_note", None)
    old_status = application.status
    changed_fields: list[str] = []

    for field, value in updates.items():
        if field == "status" and value is not None:
            new_status = value.value if isinstance(value, ApplicationStatus) else str(value)
            if new_status != application.status:
                application.status = new_status
                changed_fields.append("status")
        elif field == "salary_period" and value is not None:
            normalized_period = value.value if hasattr(value, "value") else str(value)
            if normalized_period != application.salary_period:
                application.salary_period = normalized_period
                changed_fields.append("salary_period")
        elif field == "company_name" and value is not None:
            cleaned = " ".join(str(value).split())
            if cleaned != application.company_name:
                application.company_name = cleaned
                application.company_name_normalized = application_repository.normalize_company_name(
                    cleaned
                )
                changed_fields.append("company_name")
        elif field == "salary_currency" and value is not None:
            cleaned_currency = str(value).strip().upper() or None
            if cleaned_currency != application.salary_currency:
                application.salary_currency = cleaned_currency
                changed_fields.append("salary_currency")
        else:
            if getattr(application, field) != value:
                setattr(application, field, value)
                changed_fields.append(field)

    if "status" in changed_fields:
        application_repository.create_application_event(
            db,
            application_id=application.id,
            event_type="status_changed",
            old_value=old_status,
            new_value=application.status,
            description=status_note or f"Status updated from {old_status} to {application.status}.",
        )
    elif changed_fields:
        application_repository.create_application_event(
            db,
            application_id=application.id,
            event_type="updated",
            old_value=None,
            new_value=",".join(changed_fields),
            description=status_note or f"Updated fields: {', '.join(changed_fields)}.",
        )

    db.flush()
    db.refresh(application)

    response = ApplicationResponse.model_validate(application)
    idempotency_service.store_idempotent_response(
        db,
        user_id=user.id,
        key=idempotency_key,
        endpoint=endpoint,
        request_hash=request_hash,
        response_status=status.HTTP_200_OK,
        response_body=response.model_dump(mode="json"),
    )

    db.commit()
    return response


def get_application_events(
    db: Session, *, user: User, application_id: UUID
) -> list[ApplicationEvent]:
    """Return audit history events for an application owned by the user."""
    get_application(db, user=user, application_id=application_id)
    return application_repository.list_events_for_application(
        db, application_id=application_id
    )
