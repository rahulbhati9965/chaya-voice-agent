from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.follow_up import FollowUpStatus


class FollowUpCreateRequest(BaseModel):
    """Payload to create a follow-up task linked to an application."""

    application_id: UUID
    title: str = Field(min_length=1, max_length=255)
    due_date: date
    notes: str | None = None

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Follow-up title cannot be blank.")
        return cleaned


class FollowUpUpdateRequest(BaseModel):
    """Payload to update or complete a follow-up task."""

    title: str | None = Field(default=None, min_length=1, max_length=255)
    due_date: date | None = None
    status: FollowUpStatus | None = None
    notes: str | None = None


class FollowUpResponse(BaseModel):
    """Serialized follow-up task with parent application context."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    application_id: UUID
    company_name: str | None = None
    role_title: str | None = None
    title: str
    due_date: date
    status: str
    notes: str | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class FollowUpListResponse(BaseModel):
    """List response for follow-up tasks."""

    total: int
    follow_ups: list[FollowUpResponse]
