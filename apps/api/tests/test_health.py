from fastapi.testclient import TestClient

from app.dependencies.database import get_db
from app.main import app


class _HealthySession:
    def execute(self, _statement):
        return 1


def _override_get_db():
    yield _HealthySession()


def test_health_endpoint_returns_ok() -> None:
    """Verify /api/v1/health returns ok when database check succeeds."""
    app.dependency_overrides[get_db] = _override_get_db
    try:
        client = TestClient(app)
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "ok"
        assert payload["database"] == "connected"
    finally:
        app.dependency_overrides.clear()
