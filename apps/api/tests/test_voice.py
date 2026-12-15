from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.services import voice_service
from tests.conftest import register_and_get_headers


def test_voice_session_requires_auth(client: TestClient) -> None:
    """Unauthenticated request to /voice/session is rejected with 401."""
    res = client.post("/api/v1/voice/session")
    assert res.status_code == 401


def test_voice_session_missing_openai_key_returns_503(
    client: TestClient, monkeypatch
) -> None:
    """Missing OPENAI_API_KEY returns honest 503 configuration error."""
    headers = register_and_get_headers(client, email="voice_nokey@example.com")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    get_settings.cache_clear()
    try:
        res = client.post("/api/v1/voice/session", headers=headers)
        assert res.status_code == 503
        assert res.json()["error"]["code"] == "voice_not_configured"
    finally:
        get_settings.cache_clear()


def test_voice_session_mints_ephemeral_secret(
    client: TestClient, monkeypatch
) -> None:
    """Configured server mints short-lived client secret and returns server time context."""
    headers = register_and_get_headers(client, email="voice_ok@example.com")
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
        assert data["client_secret"] == "ek_ephemeral_test_secret"
        assert data["model"] == "gpt-realtime-2.1-mini"
        assert data["timezone"] == "Asia/Kolkata"
        assert data["current_date"]
        assert data["weekday"]
    finally:
        get_settings.cache_clear()
