from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.repositories import user_repository
from app.services import voice_service
from app.services.voice_tools import execute_voice_tool
from tests.conftest import register_and_get_headers


def test_voice_session_requires_auth(client: TestClient) -> None:
    """Unauthenticated request to /voice/session is rejected with 401."""
    res = client.post("/api/v1/voice/session")
    assert res.status_code == 401


def test_voice_session_missing_gemini_key_returns_503(
    client: TestClient, monkeypatch
) -> None:
    """Missing GEMINI_API_KEY returns honest 503 configuration error."""
    headers = register_and_get_headers(client, email="voice_nokey@example.com")
    monkeypatch.setenv("VOICE_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()
    try:
        res = client.post("/api/v1/voice/session", headers=headers)
        assert res.status_code == 503
        assert res.json()["error"]["code"] == "voice_not_configured"
    finally:
        get_settings.cache_clear()


def test_voice_session_gemini_returns_ws_metadata(
    client: TestClient, monkeypatch
) -> None:
    """Configured Gemini server returns WS path and time context without leaking key."""
    headers = register_and_get_headers(client, email="voice_gemini@example.com")
    monkeypatch.setenv("VOICE_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "fake-gemini-key")
    monkeypatch.setenv("GEMINI_LIVE_MODEL", "gemini-4-live")
    get_settings.cache_clear()
    try:
        res = client.post("/api/v1/voice/session", headers=headers)
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["provider"] == "gemini"
        assert data["ws_path"] == "/api/v1/voice/ws"
        assert data["model"] == "gemini-4-live"
        assert data["timezone"] == "Asia/Kolkata"
        assert data["client_secret"] is None
    finally:
        get_settings.cache_clear()


def test_voice_session_openai_mints_ephemeral_secret(
    client: TestClient, monkeypatch
) -> None:
    """Configured OpenAI server mints short-lived client secret and returns time context."""
    headers = register_and_get_headers(client, email="voice_ok@example.com")
    monkeypatch.setenv("VOICE_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-fake-key")
    monkeypatch.setenv("OPENAI_REALTIME_MODEL", "gpt-realtime-2.1-mini")
    get_settings.cache_clear()

    class _MockResponse:
        status_code = 200

        def json(self):
            return {
                "value": "ek_ephemeral_test_secret",
                "expires_at": 1765800000,
            }

    class _MockAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, headers=None, json=None):
            assert url == voice_service.OPENAI_CLIENT_SECRETS_URL
            assert headers["Authorization"] == "Bearer sk-test-fake-key"
            assert json["session"]["model"] == "gpt-realtime-2.1-mini"
            return _MockResponse()

    monkeypatch.setattr(voice_service.httpx, "AsyncClient", _MockAsyncClient)

    try:
        res = client.post("/api/v1/voice/session", headers=headers)
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["provider"] == "openai"
        assert data["client_secret"] == "ek_ephemeral_test_secret"
        assert data["model"] == "gpt-realtime-2.1-mini"
        assert data["timezone"] == "Asia/Kolkata"
    finally:
        get_settings.cache_clear()


def test_execute_voice_tools_end_to_end(client: TestClient, db_session) -> None:
    """All 6 backend voice tools validate, enforce ownership, and persist data."""
    register_and_get_headers(client, email="tools@example.com")
    user = user_repository.get_user_by_email(db_session, "tools@example.com")
    assert user is not None

    # 1. Create application
    res, mutated = execute_voice_tool(
        db_session,
        user=user,
        tool_name="create_application",
        args={
            "company_name": "Monkware",
            "role_title": "Python Developer",
            "application_date": "2026-12-14",
            "source": "LinkedIn",
            "salary_amount": 25000,
            "salary_currency": "INR",
            "salary_period": "monthly",
        },
        call_id="call-1",
    )
    assert mutated is True
    assert res["success"] is True
    app_id = res["application"]["id"]

    # 2. Duplicate check with new call_id
    dup_res, dup_mutated = execute_voice_tool(
        db_session,
        user=user,
        tool_name="create_application",
        args={
            "company_name": "Monkware",
            "role_title": "Python Developer",
            "application_date": "2026-12-14",
        },
        call_id="call-2",
    )
    assert dup_mutated is False
    assert dup_res["success"] is False
    assert dup_res["duplicate_detected"] is True

    # 3. Search applications
    search_res, _ = execute_voice_tool(
        db_session,
        user=user,
        tool_name="search_applications",
        args={"company_name": "Monkware"},
    )
    assert search_res["success"] is True
    assert search_res["total"] == 1

    # 4. Update status
    upd_res, upd_mutated = execute_voice_tool(
        db_session,
        user=user,
        tool_name="update_application_status",
        args={"application_id": app_id, "new_status": "interview"},
        call_id="call-3",
    )
    assert upd_mutated is True
    assert upd_res["application"]["status"] == "interview"

    # 5. Create follow-up
    fu_res, fu_mutated = execute_voice_tool(
        db_session,
        user=user,
        tool_name="create_follow_up",
        args={
            "application_id": app_id,
            "title": "Follow up with HR",
            "due_date": "2026-12-18",
        },
        call_id="call-4",
    )
    assert fu_mutated is True
    assert fu_res["success"] is True

    # 6. List follow-ups & Summary
    list_fu, _ = execute_voice_tool(
        db_session, user=user, tool_name="list_follow_ups", args={"status": "pending"}
    )
    assert list_fu["total"] == 1

    summary, _ = execute_voice_tool(
        db_session, user=user, tool_name="get_application_summary", args={}
    )
    assert summary["interview"] == 1
    assert summary["upcoming_follow_ups"] == 1
