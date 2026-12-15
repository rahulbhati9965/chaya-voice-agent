from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from google.genai import types
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, ConflictError, NotFoundError
from app.models.follow_up import FollowUpStatus
from app.models.job_application import ApplicationStatus, SalaryPeriod
from app.models.user import User
from app.schemas.application import ApplicationCreateRequest, ApplicationUpdateRequest
from app.schemas.follow_up import FollowUpCreateRequest
from app.services import analytics_service, application_service, follow_up_service


def get_gemini_tool_declarations() -> list[types.Tool]:
    """Return Gemini Live function declarations for ApplyMate's 6 core tools."""
    return [
        types.Tool(
            function_declarations=[
                types.FunctionDeclaration(
                    name="search_applications",
                    description=(
                        "Search the authenticated user's job applications by company name, "
                        "role title, status, or date range. Use for lookups and duplicate checks."
                    ),
                    parameters=types.Schema(
                        type=types.Type.OBJECT,
                        properties={
                            "company_name": types.Schema(type=types.Type.STRING),
                            "role_title": types.Schema(type=types.Type.STRING),
                            "status": types.Schema(
                                type=types.Type.STRING,
                                enum=[s.value for s in ApplicationStatus],
                            ),
                            "from_date": types.Schema(
                                type=types.Type.STRING,
                                description="Start date YYYY-MM-DD",
                            ),
                            "to_date": types.Schema(
                                type=types.Type.STRING,
                                description="End date YYYY-MM-DD",
                            ),
                            "limit": types.Schema(type=types.Type.INTEGER),
                        },
                    ),
                ),
                types.FunctionDeclaration(
                    name="get_application_summary",
                    description=(
                        "Retrieve database-calculated counts of the user's job applications "
                        "across all statuses and upcoming/overdue follow-up tasks."
                    ),
                    parameters=types.Schema(type=types.Type.OBJECT, properties={}),
                ),
                types.FunctionDeclaration(
                    name="create_application",
                    description=(
                        "Save a new job application to PostgreSQL. Call ONLY after checking "
                        "for duplicates and receiving explicit user confirmation."
                    ),
                    parameters=types.Schema(
                        type=types.Type.OBJECT,
                        properties={
                            "company_name": types.Schema(type=types.Type.STRING),
                            "role_title": types.Schema(type=types.Type.STRING),
                            "application_date": types.Schema(
                                type=types.Type.STRING,
                                description="Date in YYYY-MM-DD format",
                            ),
                            "status": types.Schema(
                                type=types.Type.STRING,
                                enum=[s.value for s in ApplicationStatus],
                            ),
                            "source": types.Schema(type=types.Type.STRING),
                            "salary_amount": types.Schema(type=types.Type.NUMBER),
                            "salary_currency": types.Schema(type=types.Type.STRING),
                            "salary_period": types.Schema(
                                type=types.Type.STRING,
                                enum=[p.value for p in SalaryPeriod],
                            ),
                            "location": types.Schema(type=types.Type.STRING),
                            "job_url": types.Schema(type=types.Type.STRING),
                            "notes": types.Schema(type=types.Type.STRING),
                            "allow_duplicate": types.Schema(type=types.Type.BOOLEAN),
                        },
                        required=["company_name", "role_title", "application_date"],
                    ),
                ),
                types.FunctionDeclaration(
                    name="update_application_status",
                    description=(
                        "Update the status of an existing job application and log an audit "
                        "history entry. Call ONLY after finding the application ID and getting "
                        "explicit user confirmation."
                    ),
                    parameters=types.Schema(
                        type=types.Type.OBJECT,
                        properties={
                            "application_id": types.Schema(
                                type=types.Type.STRING,
                                description="UUID of the application to update",
                            ),
                            "new_status": types.Schema(
                                type=types.Type.STRING,
                                enum=[s.value for s in ApplicationStatus],
                            ),
                            "status_note": types.Schema(type=types.Type.STRING),
                        },
                        required=["application_id", "new_status"],
                    ),
                ),
                types.FunctionDeclaration(
                    name="create_follow_up",
                    description=(
                        "Create a persistent follow-up task linked to an existing job application. "
                        "Call ONLY after verifying the application ID and getting explicit user confirmation."
                    ),
                    parameters=types.Schema(
                        type=types.Type.OBJECT,
                        properties={
                            "application_id": types.Schema(
                                type=types.Type.STRING,
                                description="UUID of the related application",
                            ),
                            "title": types.Schema(type=types.Type.STRING),
                            "due_date": types.Schema(
                                type=types.Type.STRING,
                                description="Due date in YYYY-MM-DD format",
                            ),
                            "notes": types.Schema(type=types.Type.STRING),
                        },
                        required=["application_id", "title", "due_date"],
                    ),
                ),
                types.FunctionDeclaration(
                    name="list_follow_ups",
                    description="Retrieve upcoming, overdue, or completed follow-up tasks.",
                    parameters=types.Schema(
                        type=types.Type.OBJECT,
                        properties={
                            "status": types.Schema(
                                type=types.Type.STRING,
                                enum=[s.value for s in FollowUpStatus],
                            ),
                            "due_before": types.Schema(
                                type=types.Type.STRING,
                                description="Optional YYYY-MM-DD upper bound",
                            ),
                            "limit": types.Schema(type=types.Type.INTEGER),
                        },
                    ),
                ),
            ]
        )
    ]


def _parse_optional_date(value: Any) -> date | None:
    if value in (None, ""):
        return None
    return date.fromisoformat(str(value))


def execute_voice_tool(
    db: Session,
    *,
    user: User,
    tool_name: str,
    args: dict[str, Any] | None,
    call_id: str | None = None,
) -> tuple[dict[str, Any], bool]:
    """Execute one ApplyMate backend tool safely on behalf of the authenticated user.

    Returns (result_payload, mutated_database).
    """
    params = args or {}
    idem_key = f"voice-{call_id}" if call_id else None

    try:
        if tool_name == "search_applications":
            raw_status = params.get("status")
            status_enum = ApplicationStatus(raw_status) if raw_status else None
            limit = max(1, min(int(params.get("limit") or 10), 20))
            items, total = application_service.list_applications(
                db,
                user=user,
                status_filter=status_enum,
                company_name=params.get("company_name"),
                role_title=params.get("role_title"),
                from_date=_parse_optional_date(params.get("from_date")),
                to_date=_parse_optional_date(params.get("to_date")),
                limit=limit,
            )
            return {
                "success": True,
                "total": total,
                "applications": [
                    {
                        "id": str(item.id),
                        "company_name": item.company_name,
                        "role_title": item.role_title,
                        "status": item.status,
                        "application_date": item.application_date.isoformat(),
                        "source": item.source,
                        "salary_amount": str(item.salary_amount)
                        if item.salary_amount is not None
                        else None,
                        "salary_currency": item.salary_currency,
                        "salary_period": item.salary_period,
                    }
                    for item in items
                ],
            }, False

        if tool_name == "get_application_summary":
            summary = analytics_service.get_dashboard_summary(db, user=user)
            return {"success": True, **summary.model_dump(mode="json")}, False

        if tool_name == "create_application":
            salary_val = params.get("salary_amount")
            req = ApplicationCreateRequest(
                company_name=str(params.get("company_name", "")),
                role_title=str(params.get("role_title", "")),
                application_date=date.fromisoformat(str(params.get("application_date"))),
                status=ApplicationStatus(params.get("status") or "applied"),
                source=params.get("source"),
                salary_amount=Decimal(str(salary_val)) if salary_val is not None else None,
                salary_currency=params.get("salary_currency"),
                salary_period=SalaryPeriod(params["salary_period"])
                if params.get("salary_period")
                else None,
                location=params.get("location"),
                job_url=params.get("job_url"),
                notes=params.get("notes"),
                allow_duplicate=bool(params.get("allow_duplicate", False)),
            )
            created = application_service.create_application(
                db, user=user, payload=req, idempotency_key=idem_key
            )
            return {
                "success": True,
                "application": {
                    "id": str(created.id),
                    "company_name": created.company_name,
                    "role_title": created.role_title,
                    "status": created.status,
                    "application_date": created.application_date.isoformat(),
                },
                "message": "Application created successfully.",
            }, True

        if tool_name == "update_application_status":
            app_id = UUID(str(params.get("application_id")))
            req = ApplicationUpdateRequest(
                status=ApplicationStatus(str(params.get("new_status"))),
                status_note=params.get("status_note"),
            )
            updated = application_service.update_application(
                db,
                user=user,
                application_id=app_id,
                payload=req,
                idempotency_key=idem_key,
            )
            return {
                "success": True,
                "application": {
                    "id": str(updated.id),
                    "company_name": updated.company_name,
                    "role_title": updated.role_title,
                    "status": updated.status,
                },
                "message": f"Application status updated to {updated.status}.",
            }, True

        if tool_name == "create_follow_up":
            req = FollowUpCreateRequest(
                application_id=UUID(str(params.get("application_id"))),
                title=str(params.get("title", "")),
                due_date=date.fromisoformat(str(params.get("due_date"))),
                notes=params.get("notes"),
            )
            created = follow_up_service.create_follow_up(
                db, user=user, payload=req, idempotency_key=idem_key
            )
            return {
                "success": True,
                "follow_up": {
                    "id": str(created.id),
                    "application_id": str(created.application_id),
                    "company_name": created.company_name,
                    "title": created.title,
                    "due_date": created.due_date.isoformat(),
                    "status": created.status,
                },
                "message": "Follow-up task created successfully.",
            }, True

        if tool_name == "list_follow_ups":
            raw_status = params.get("status")
            status_enum = FollowUpStatus(raw_status) if raw_status else None
            limit = max(1, min(int(params.get("limit") or 10), 20))
            items, total = follow_up_service.list_follow_ups(
                db,
                user=user,
                status_filter=status_enum,
                due_before=_parse_optional_date(params.get("due_before")),
                limit=limit,
            )
            return {
                "success": True,
                "total": total,
                "follow_ups": [
                    {
                        "id": str(item.id),
                        "application_id": str(item.application_id),
                        "company_name": item.company_name,
                        "role_title": item.role_title,
                        "title": item.title,
                        "due_date": item.due_date.isoformat(),
                        "status": item.status,
                    }
                    for item in items
                ],
            }, False

        return {"success": False, "message": f"Unknown tool: {tool_name}"}, False

    except ConflictError as exc:
        if exc.details and "duplicates" in exc.details:
            return {
                "success": False,
                "duplicate_detected": True,
                "duplicates": exc.details["duplicates"],
                "message": (
                    "A similar application already exists. Ask the user whether to "
                    "update the existing application or create another record."
                ),
            }, False
        return {"success": False, "message": exc.message}, False
    except (NotFoundError, AppError) as exc:
        return {"success": False, "message": exc.message}, False
    except (ValidationError, ValueError, TypeError) as exc:
        return {"success": False, "message": f"Invalid tool parameters: {exc}"}, False
    except Exception:
        db.rollback()
        return {
            "success": False,
            "message": "Database or server error occurred while executing this action.",
        }, False
