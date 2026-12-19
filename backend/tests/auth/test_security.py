"""Password hashing, token signing and configuration checks."""

import time
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
import pytest
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.security import (
    TokenValidationError,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

SECRET = "a-test-secret-that-is-long-enough-for-hmac"


def test_password_hash_is_salted_and_verifies() -> None:
    first = hash_password("correct horse battery")
    second = hash_password("correct horse battery")

    assert first != second
    assert "correct horse battery" not in first
    assert first.startswith("scrypt$")
    assert verify_password("correct horse battery", first) is True
    assert verify_password("wrong password", first) is False


@pytest.mark.parametrize(
    "encoded",
    ["", "not-a-hash", "scrypt$bad", "bcrypt$1$2$3$abc$def", "scrypt$0$8$1$YQ==$YQ=="],
)
def test_malformed_hash_fails_closed(encoded: str) -> None:
    assert verify_password("anything", encoded) is False


def test_hash_rejects_empty_password() -> None:
    with pytest.raises(ValueError):
        hash_password("")


def test_access_token_round_trip() -> None:
    settings = get_settings()
    user_id = uuid4()
    company_id = uuid4()

    token, expires_in = create_access_token(
        user_id=user_id,
        company_id=company_id,
        role="admin",
        settings=settings,
    )
    payload = decode_access_token(token, settings)

    assert payload.user_id == user_id
    assert payload.company_id == company_id
    assert payload.role == "admin"
    assert payload.token_id
    assert expires_in == settings.jwt_access_token_expire_minutes * 60
    assert payload.expires_at > datetime.now(timezone.utc)


def _token(settings: Settings, *, secret: str | None = None, **overrides) -> str:
    now = int(time.time())
    claims = {
        "sub": str(uuid4()),
        "company_id": str(uuid4()),
        "role": "owner",
        "type": "access",
        "iss": settings.jwt_issuer,
        "iat": now,
        "exp": now + 300,
        "jti": uuid4().hex,
    }
    claims.update(overrides)
    return jwt.encode(
        claims, secret or settings.jwt_secret, algorithm=settings.jwt_algorithm
    )


def test_token_without_password_policy_version_is_rejected() -> None:
    settings = get_settings()
    token = _token(settings)

    with pytest.raises(TokenValidationError):
        decode_access_token(token, settings)


def test_token_without_token_version_is_rejected() -> None:
    settings = get_settings()
    token = _token(settings, pwdv=2)

    with pytest.raises(TokenValidationError):
        decode_access_token(token, settings)


def test_token_with_old_password_policy_version_is_rejected() -> None:
    settings = get_settings()
    token = _token(settings, pwdv=1)

    with pytest.raises(TokenValidationError):
        decode_access_token(token, settings)


def test_expired_token_is_rejected() -> None:
    settings = get_settings()
    now = int(time.time())
    token = _token(settings, iat=now - 600, exp=now - 1)

    with pytest.raises(TokenValidationError):
        decode_access_token(token, settings)


def test_token_with_wrong_secret_is_rejected() -> None:
    settings = get_settings()
    token = _token(settings, secret=SECRET)

    with pytest.raises(TokenValidationError):
        decode_access_token(token, settings)


def test_token_with_wrong_issuer_is_rejected() -> None:
    settings = get_settings()
    token = _token(settings, iss="someone-else")

    with pytest.raises(TokenValidationError):
        decode_access_token(token, settings)


def test_non_access_token_type_is_rejected() -> None:
    settings = get_settings()
    token = _token(settings, type="refresh")

    with pytest.raises(TokenValidationError):
        decode_access_token(token, settings)


def test_token_missing_required_claim_is_rejected() -> None:
    settings = get_settings()
    token = _token(settings)
    # Remove company_id by re-encoding without it.
    claims = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    claims.pop("company_id")
    broken = jwt.encode(claims, settings.jwt_secret, algorithm=settings.jwt_algorithm)

    with pytest.raises(TokenValidationError):
        decode_access_token(broken, settings)


def test_short_secret_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, jwt_secret="too-short")


def test_production_rejects_placeholder_secret() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="production",
            jwt_secret="development-only-secret-change-me-before-production",
        )
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="production",
            jwt_secret="replace-with-generated-32-byte-hex",
        )


def test_production_accepts_real_secret() -> None:
    settings = Settings(_env_file=None, app_env="production", jwt_secret=SECRET)

    assert settings.jwt_access_token_expire_minutes == 30
    assert settings.jwt_algorithm == "HS256"


def test_expiry_is_configurable() -> None:
    settings = Settings(
        _env_file=None, jwt_secret=SECRET, jwt_access_token_expire_minutes=5
    )
    token, expires_in = create_access_token(
        user_id=uuid4(),
        company_id=uuid4(),
        role="owner",
        settings=settings,
        now=datetime.now(timezone.utc) - timedelta(seconds=1),
    )

    assert expires_in == 300
    assert decode_access_token(token, settings).role == "owner"
