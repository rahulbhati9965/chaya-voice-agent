from fastapi.testclient import TestClient

from tests.conftest import register_and_get_headers


def test_create_search_update_and_events(client: TestClient) -> None:
    """Create application, verify initial event, search, and update status with history."""
    headers = register_and_get_headers(client, email="user1@example.com")

    created = client.post(
        "/api/v1/applications",
        headers=headers,
        json={
            "company_name": "Monkware",
            "role_title": "Python Developer",
            "application_date": "2026-12-14",
            "status": "applied",
            "source": "LinkedIn",
            "salary_amount": "25000.00",
            "salary_currency": "inr",
            "salary_period": "monthly",
        },
    )
    assert created.status_code == 201, created.text
    app_data = created.json()
    app_id = app_data["id"]
    assert app_data["salary_currency"] == "INR"
    assert app_data["salary_amount"] == "25000.00"

    search = client.get(
        "/api/v1/applications",
        headers=headers,
        params={"company_name": "monkware", "status": "applied"},
    )
    assert search.status_code == 200
    assert search.json()["total"] == 1
    assert search.json()["applications"][0]["id"] == app_id

    updated = client.patch(
        f"/api/v1/applications/{app_id}",
        headers=headers,
        json={
            "status": "interview",
            "status_note": "Cleared the first round.",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "interview"

    events = client.get(f"/api/v1/applications/{app_id}/events", headers=headers)
    assert events.status_code == 200
    event_types = [ev["event_type"] for ev in events.json()]
    assert "created" in event_types
    assert "status_changed" in event_types


def test_duplicate_detection_and_idempotency(client: TestClient) -> None:
    """Duplicate submissions return 409 unless allow_duplicate=True; idempotency replays cleanly."""
    headers = register_and_get_headers(client, email="dup@example.com")
    payload = {
        "company_name": "TechNova",
        "role_title": "Backend Developer",
        "application_date": "2026-12-14",
        "status": "applied",
    }

    first = client.post(
        "/api/v1/applications",
        headers={**headers, "Idempotency-Key": "req-001"},
        json=payload,
    )
    assert first.status_code == 201

    # Same idempotency key + same payload replays the original response without creating a 2nd row
    replay = client.post(
        "/api/v1/applications",
        headers={**headers, "Idempotency-Key": "req-001"},
        json=payload,
    )
    assert replay.status_code == 201
    assert replay.json()["id"] == first.json()["id"]

    # Same idempotency key with DIFFERENT payload returns 409
    mismatch = client.post(
        "/api/v1/applications",
        headers={**headers, "Idempotency-Key": "req-001"},
        json={**payload, "role_title": "ML Engineer"},
    )
    assert mismatch.status_code == 409

    # Different idempotency key for same company+role triggers duplicate detection
    dup = client.post(
        "/api/v1/applications",
        headers={**headers, "Idempotency-Key": "req-002"},
        json=payload,
    )
    assert dup.status_code == 409
    assert len(dup.json()["error"]["details"]["duplicates"]) == 1

    # Explicitly allowing duplicate creates a second record
    forced = client.post(
        "/api/v1/applications",
        headers={**headers, "Idempotency-Key": "req-003"},
        json={**payload, "allow_duplicate": True},
    )
    assert forced.status_code == 201
    assert forced.json()["id"] != first.json()["id"]


def test_user_isolation_and_validation(client: TestClient) -> None:
    """User B cannot access or mutate User A's applications; negative salary/invalid status rejected."""
    headers_a = register_and_get_headers(client, email="alice@example.com")
    headers_b = register_and_get_headers(client, email="bob@example.com")

    created = client.post(
        "/api/v1/applications",
        headers=headers_a,
        json={
            "company_name": "Acme Corp",
            "role_title": "SWE",
            "application_date": "2026-12-14",
        },
    )
    app_id = created.json()["id"]

    assert client.get(f"/api/v1/applications/{app_id}", headers=headers_b).status_code == 404
    assert (
        client.patch(
            f"/api/v1/applications/{app_id}",
            headers=headers_b,
            json={"status": "offer"},
        ).status_code
        == 404
    )
    assert (
        client.get(f"/api/v1/applications/{app_id}/events", headers=headers_b).status_code
        == 404
    )

    bad_salary = client.post(
        "/api/v1/applications",
        headers=headers_a,
        json={
            "company_name": "BadPay",
            "role_title": "Dev",
            "application_date": "2026-12-14",
            "salary_amount": -500,
        },
    )
    assert bad_salary.status_code == 422

    bad_status = client.patch(
        f"/api/v1/applications/{app_id}",
        headers=headers_a,
        json={"status": "hired_immediately"},
    )
    assert bad_status.status_code == 422
