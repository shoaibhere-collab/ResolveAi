"""Database health endpoint tests.

These exercise the response contract without requiring a live PostgreSQL
server; real connectivity is verified by the connectivity check.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app.api.v1.routes import health
from app.core.config import get_settings
from app.main import create_app


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(get_settings()))


def test_database_health_reports_ok(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(health, "check_database_connection", lambda: 1.234)

    response = client.get("/health/db")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "latency_ms": 1.23,
        "detail": None,
    }


def test_database_health_does_not_disclose_database_name(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(health, "check_database_connection", lambda: 1.234)

    response = client.get("/health/db")

    assert response.status_code == 200
    assert "database" not in response.json()
    assert get_settings().database_name not in response.text


def test_database_health_reports_unavailable(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail() -> float:
        raise SQLAlchemyError("connection refused")

    monkeypatch.setattr(health, "check_database_connection", fail)

    response = client.get("/health/db")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "error"
    assert body["detail"] == "Database unavailable."
    assert "database" not in body
    assert get_settings().database_name not in response.text
    assert "connection refused" not in response.text
