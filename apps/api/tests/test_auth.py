from fastapi.testclient import TestClient


def test_register_login_and_me(client: TestClient) -> None:
    """User can register, login, and inspect /auth/me."""
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "Asha@Example.com",
            "password": "SecurePassword123",
            "timezone": "Asia/Kolkata",
        },
    )
    assert reg.status_code == 201
    reg_data = reg.json()
    assert reg_data["user"]["email"] == "asha@example.com"
    assert reg_data["user"]["timezone"] == "Asia/Kolkata"

    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {reg_data['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["email"] == "asha@example.com"

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "asha@example.com", "password": "SecurePassword123"},
    )
    assert login.status_code == 200
    assert login.json()["access_token"]


def test_duplicate_email_and_bad_credentials(client: TestClient) -> None:
    """Duplicate registration returns 409 and invalid credentials return 401."""
    payload = {"email": "dev@example.com", "password": "Password123!"}
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201
    assert client.post("/api/v1/auth/register", json=payload).status_code == 409

    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "dev@example.com", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401

    unauth = client.get("/api/v1/auth/me")
    assert unauth.status_code == 401


def test_invalid_timezone_rejected(client: TestClient) -> None:
    """Invalid IANA timezone is rejected by Pydantic validation."""
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": "tz@example.com",
            "password": "Password123!",
            "timezone": "Mars/Olympus",
        },
    )
    assert res.status_code == 422
