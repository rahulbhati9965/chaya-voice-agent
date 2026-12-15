from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.job_application import ApplicationStatus, SalaryPeriod


class ApplicationCreateRequest(BaseModel):
    """Payload to create a new job application."""

    company_name: str = Field(min_length=1, max_length=200)
    role_title: str = Field(min_length=1, max_length=200)
    application_date: date
    status: ApplicationStatus = ApplicationStatus.APPLIED
    source: str | None = Field(default=None, max_length=120)
    salary_amount: Decimal | None = Field(default=None, ge=0)
    salary_currency: str | None = Field(default=None, max_length=10)
    salary_period: SalaryPeriod | None = None
    job_url: str | None = Field(default=None, max_length=1000)
    location: str | None = Field(default=None, max_length=200)
    notes: str | None = None
    allow_duplicate: bool = False

    @field_validator("company_name", "role_title")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned

    @field_validator("salary_currency")
    @classmethod
    def normalize_currency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().upper()
        return cleaned or None


class ApplicationUpdateRequest(BaseModel):
    """Payload to update fields or status of an existing job application."""

    company_name: str | None = Field(default=None, min_length=1, max_length=200)
    role_title: str | None = Field(default=None, min_length=1, max_length=200)
    application_date: date | None = None
    status: ApplicationStatus | None = None
    source: str | None = Field(default=None, max_length=120)
    salary_amount: Decimal | None = Field(default=None, ge=0)
    salary_currency: str | None = Field(default=None, max_length=10)
    salary_period: SalaryPeriod | None = None
    job_url: str | None = Field(default=None, max_length=1000)
    location: str | None = Field(default=None, max_length=200)
    notes: str | None = None
    status_note: str | None = Field(default=None, max_length=500)


class ApplicationResponse(BaseModel):
    """Serialized job application returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    company_name: str
    role_title: str
    status: str
    application_date: date
    source: str | None
    salary_amount: Decimal | None
    salary_currency: str | None
    salary_period: str | None
    job_url: str | None
    location: str | None
    notes: str | None
    created_at: datetime
    updated_at: datetime


class ApplicationListResponse(BaseModel):
    """Paginated/filtered list of job applications."""

    total: int
    applications: list[ApplicationResponse]
