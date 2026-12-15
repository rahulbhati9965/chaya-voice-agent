from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ApplicationEventResponse(BaseModel):
    """Audit event entry for a job application."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    application_id: UUID
    event_type: str
    old_value: str | None
    new_value: str | None
    description: str | None
    created_at: datetime
