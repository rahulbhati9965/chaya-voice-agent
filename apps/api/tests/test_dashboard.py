from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from tests.conftest import register_and_get_headers


def test_dashboard_summary_counts(client: TestClient) -> None:
    """Dashboard summary accurately aggregates statuses and upcoming/overdue follow-ups."""
    headers = register_and_get_headers(client, email="dash@example.com")
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()

    app1 = client.post(
        "/api/v1/applications",
        headers=headers,
        json={
            "company_name": "Alpha",
            "role_title": "Backend Engineer",
            "application_date": today.isoformat(),
            "status": "applied",
        },
    ).json()

    app2 = client.post(
        "/api/v1/applications",
        headers=headers,
        json={
            "company_name": "Beta",
            "role_title": "Python Engineer",
            "application_date": today.isoformat(),
            "status": "interview",
        },
    ).json()

    # Upcoming follow-up
    client.post(
        "/api/v1/follow-ups",
        headers=headers,
        json={
            "application_id": app1["id"],
            "title": "Upcoming check-in",
            "due_date": (today + timedelta(days=2)).isoformat(),
        },
    )

    # Overdue follow-up
    client.post(
        "/api/v1/follow-ups",
        headers=headers,
        json={
            "application_id": app2["id"],
            "title": "Overdue check-in",
            "due_date": (today - timedelta(days=1)).isoformat(),
        },
    )

    summary = client.get("/api/v1/dashboard/summary", headers=headers)
    assert summary.status_code == 200
    data = summary.json()
    assert data["total_applications"] == 2
    assert data["applied"] == 1
    assert data["interview"] == 1
    assert data["upcoming_follow_ups"] == 1
    assert data["overdue_follow_ups"] == 1
    assert data["completed_follow_ups"] == 0
