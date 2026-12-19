
"""Health endpoint tests."""

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app

def test_health_returns_ok() -> None:
    settings = get_settings()
    client = TestClient(create_app(settings))

    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == settings.app_name
    assert body["version"] == settings.version
    assert body["environment"] == settings.app_env


def test_cors_allows_configured_frontend_origin() -> None:
    settings = get_settings()
    client = TestClient(create_app(settings))
    origin = settings.cors_origins[0]

    response = client.get("/health", headers={"Origin": origin})

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin


def test_cors_rejects_unlisted_origin() -> None:
    settings = get_settings()
    client = TestClient(create_app(settings))

    response = client.get(
        "/health", headers={"Origin": "https://not-allowed.example.com"}
    )

    assert "access-control-allow-origin" not in response.headers