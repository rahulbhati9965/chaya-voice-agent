from fastapi.testclient import TestClient

from tests.conftest import register_and_get_headers


def test_follow_up_lifecycle_and_isolation(client: TestClient) -> None:
    """Follow-ups can be created, listed with company info, completed, and isolated per user."""
    headers_a = register_and_get_headers(client, email="fu_a@example.com")
    headers_b = register_and_get_headers(client, email="fu_b@example.com")

    app_res = client.post(
        "/api/v1/applications",
        headers=headers_a,
        json={
            "company_name": "Monkware",
            "role_title": "Python Developer",
            "application_date": "2026-12-14",
        },
    )
    app_id = app_res.json()["id"]

    # User B cannot attach follow-up to User A's application
    cross_user = client.post(
        "/api/v1/follow-ups",
        headers=headers_b,
        json={
            "application_id": app_id,
            "title": "Follow up with recruiter",
            "due_date": "2026-12-18",
        },
    )
    assert cross_user.status_code == 404

    created = client.post(
        "/api/v1/follow-ups",
        headers={**headers_a, "Idempotency-Key": "fu-001"},
        json={
            "application_id": app_id,
            "title": "Follow up with recruiter",
            "due_date": "2026-12-18",
            "notes": "Ask for round 1 update.",
        },
    )
    assert created.status_code == 201
    fu_data = created.json()
    fu_id = fu_data["id"]
    assert fu_data["company_name"] == "Monkware"
    assert fu_data["status"] == "pending"
    assert fu_data["completed_at"] is None

    # Duplicate pending task with different key rejected
    dup_fu = client.post(
        "/api/v1/follow-ups",
        headers={**headers_a, "Idempotency-Key": "fu-002"},
        json={
            "application_id": app_id,
            "title": "Follow up with recruiter",
            "due_date": "2026-12-18",
        },
    )
    assert dup_fu.status_code == 409

    listed = client.get("/api/v1/follow-ups", headers=headers_a, params={"status": "pending"})
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    completed = client.patch(
        f"/api/v1/follow-ups/{fu_id}",
        headers=headers_a,
        json={"status": "completed"},
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"
    assert completed.json()["completed_at"] is not None

    # User B cannot complete User A's follow-up
    assert (
        client.patch(
            f"/api/v1/follow-ups/{fu_id}",
            headers=headers_b,
            json={"status": "cancelled"},
        ).status_code
        == 404
    )
