from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.follow_up import FollowUpStatus, FollowUpTask
from app.models.job_application import ApplicationStatus, JobApplication
from app.models.user import User
from app.schemas.dashboard import DashboardSummaryResponse


def get_dashboard_summary(db: Session, *, user: User) -> DashboardSummaryResponse:
    """Calculate user application and follow-up counts directly in PostgreSQL."""
    status_rows = db.execute(
        select(JobApplication.status, func.count(JobApplication.id))
        .where(JobApplication.user_id == user.id)
        .group_by(JobApplication.status)
    ).all()

    counts = {status.value: 0 for status in ApplicationStatus}
    for status_name, count in status_rows:
        if status_name in counts:
            counts[status_name] = int(count)

    total_applications = sum(counts.values())

    user_today = datetime.now(ZoneInfo(user.timezone)).date()

    upcoming_follow_ups = (
        db.scalar(
            select(func.count(FollowUpTask.id)).where(
                FollowUpTask.user_id == user.id,
                FollowUpTask.status == FollowUpStatus.PENDING.value,
                FollowUpTask.due_date >= user_today,
            )
        )
        or 0
    )

    overdue_follow_ups = (
        db.scalar(
            select(func.count(FollowUpTask.id)).where(
                FollowUpTask.user_id == user.id,
                FollowUpTask.status == FollowUpStatus.PENDING.value,
                FollowUpTask.due_date < user_today,
            )
        )
        or 0
    )

    completed_follow_ups = (
        db.scalar(
            select(func.count(FollowUpTask.id)).where(
                FollowUpTask.user_id == user.id,
                FollowUpTask.status == FollowUpStatus.COMPLETED.value,
            )
        )
        or 0
    )

    return DashboardSummaryResponse(
        total_applications=total_applications,
        interested=counts[ApplicationStatus.INTERESTED.value],
        applied=counts[ApplicationStatus.APPLIED.value],
        assessment=counts[ApplicationStatus.ASSESSMENT.value],
        interview=counts[ApplicationStatus.INTERVIEW.value],
        offer=counts[ApplicationStatus.OFFER.value],
        rejected=counts[ApplicationStatus.REJECTED.value],
        withdrawn=counts[ApplicationStatus.WITHDRAWN.value],
        upcoming_follow_ups=int(upcoming_follow_ups),
        overdue_follow_ups=int(overdue_follow_ups),
        completed_follow_ups=int(completed_follow_ups),
    )
