from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy.orm import Session

from app.dependencies.auth import get_current_user
from app.dependencies.database import get_db
from app.models.job_application import ApplicationStatus
from app.models.user import User
from app.schemas.application import (
    ApplicationCreateRequest,
    ApplicationListResponse,
    ApplicationResponse,
    ApplicationUpdateRequest,
)
from app.schemas.application_event import ApplicationEventResponse
from app.services import application_service

router = APIRouter(prefix="/applications", tags=["applications"])


@router.post(
    "",
    response_model=ApplicationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new job application",
)
def create_application(
    payload: ApplicationCreateRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApplicationResponse:
    """Create a job application for the authenticated user."""
    return application_service.create_application(
        db,
        user=current_user,
        payload=payload,
        idempotency_key=idempotency_key,
    )


@router.get(
    "",
    response_model=ApplicationListResponse,
    summary="Search and list user job applications",
)
def list_applications(
    status_filter: ApplicationStatus | None = Query(default=None, alias="status"),
    company_name: str | None = Query(default=None),
    role_title: str | None = Query(default=None),
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApplicationListResponse:
    """Search and filter the authenticated user's job applications."""
    items, total = application_service.list_applications(
        db,
        user=current_user,
        status_filter=status_filter,
        company_name=company_name,
        role_title=role_title,
        from_date=from_date,
        to_date=to_date,
        limit=limit,
        offset=offset,
    )
    return ApplicationListResponse(
        total=total,
        applications=[ApplicationResponse.model_validate(item) for item in items],
    )


@router.get(
    "/{application_id}",
    response_model=ApplicationResponse,
    summary="Get a single job application",
)
def get_application(
    application_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApplicationResponse:
    """Fetch an owned job application by UUID."""
    application = application_service.get_application(
        db, user=current_user, application_id=application_id
    )
    return ApplicationResponse.model_validate(application)


@router.patch(
    "/{application_id}",
    response_model=ApplicationResponse,
    summary="Update a job application or its status",
)
def update_application(
    application_id: UUID,
    payload: ApplicationUpdateRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApplicationResponse:
    """Update an owned job application and record an audit event."""
    return application_service.update_application(
        db,
        user=current_user,
        application_id=application_id,
        payload=payload,
        idempotency_key=idempotency_key,
    )


@router.get(
    "/{application_id}/events",
    response_model=list[ApplicationEventResponse],
    summary="Get status and edit history for an application",
)
def get_application_events(
    application_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ApplicationEventResponse]:
    """Retrieve the chronological audit history of an owned application."""
    events = application_service.get_application_events(
        db, user=current_user, application_id=application_id
    )
    return [ApplicationEventResponse.model_validate(event) for event in events]
