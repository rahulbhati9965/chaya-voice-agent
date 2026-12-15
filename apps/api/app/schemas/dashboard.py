from pydantic import BaseModel


class DashboardSummaryResponse(BaseModel):
    """Database-aggregated summary metrics for the user's job search."""

    total_applications: int
    interested: int
    applied: int
    assessment: int
    interview: int
    offer: int
    rejected: int
    withdrawn: int
    upcoming_follow_ups: int
    overdue_follow_ups: int
    completed_follow_ups: int
