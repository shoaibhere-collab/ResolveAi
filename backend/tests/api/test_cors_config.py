"""Tests for CORS configuration parsing and production safety."""

import os

import pytest


def _clear_cors_env():
    """Remove the CORS_ORIGINS env var if set, so defaults apply."""
    os.environ.pop("CORS_ORIGINS", None)


def test_cors_multiple_origins(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "http://a.com, https://b.com")
    from app.core.config import get_settings

    get_settings.cache_clear()
    settings = get_settings()
    assert settings.cors_origins == ["http://a.com", "https://b.com"]


def test_cors_local_default() -> None:
    _clear_cors_env()
    from app.core.config import get_settings

    get_settings.cache_clear()
    settings = get_settings()
    assert settings.cors_origins == ["http://localhost:3000"]


def test_cors_empty_rejected_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("CORS_ORIGINS", "")
    monkeypatch.setenv("JWT_SECRET", "a" * 32)
    from app.core.config import get_settings

    get_settings.cache_clear()
    with pytest.raises(ValueError):
        get_settings()


def test_cors_wildcard_rejected_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("CORS_ORIGINS", "*")
    monkeypatch.setenv("JWT_SECRET", "a" * 32)
    from app.core.config import get_settings

    get_settings.cache_clear()
    with pytest.raises(ValueError):
        get_settings()


def test_cors_localhost_rejected_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:3000")
    monkeypatch.setenv("JWT_SECRET", "a" * 32)
    from app.core.config import get_settings

    get_settings.cache_clear()
    with pytest.raises(ValueError):
        get_settings()