"""Regression tests for credential leakage in QA scripts and production code."""

from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[2]
QA_SCRIPTS = sorted(BACKEND_ROOT.glob("qa_*.py"))

HARDCODED_QA_CREDENTIALS = [
    "CloudDeskDemo!2026",
    "demo.owner@clouddesk.test",
    "demo.admin@clouddesk.test",
    "demo.agent@clouddesk.test",
]


def test_qa_scripts_do_not_contain_hardcoded_credentials() -> None:
    assert QA_SCRIPTS, "No QA scripts found to audit."

    for path in QA_SCRIPTS:
        text = path.read_text(encoding="utf-8")
        for credential in HARDCODED_QA_CREDENTIALS:
            assert credential not in text, (
                f"{path.name} still contains a hardcoded QA credential: {credential}"
            )
        assert "qa_config" in text or "os.environ" in text, (
            f"{path.name} does not use environment-based configuration"
        )


def test_production_code_does_not_contain_qa_credentials() -> None:
    production_files = list((BACKEND_ROOT / "app").rglob("*.py"))
    for path in production_files:
        text = path.read_text(encoding="utf-8")
        for credential in HARDCODED_QA_CREDENTIALS:
            assert credential not in text, (
                f"Production code {path} contains a QA credential: {credential}"
            )


def test_health_response_does_not_include_database_name() -> None:
    # Imported lazily so the security test module stays importable in minimal
    # environments.
    from fastapi.testclient import TestClient

    from app.core.config import get_settings
    from app.main import create_app

    client = TestClient(create_app(get_settings()))
    response = client.get("/health/db")
    assert "database" not in response.json()
    assert get_settings().database_name not in response.text