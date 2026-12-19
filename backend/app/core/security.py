"""Password hashing and JWT access tokens.

Passwords use scrypt from the standard library, which needs no native
dependency. Each hash carries its own random salt and cost parameters, so the
stored format is self-describing:

    scrypt$<n>$<r>$<p>$<base64 salt>$<base64 hash>

Access tokens are signed with HMAC-SHA256 using ``JWT_SECRET`` from the
environment. Decoding checks the signature, expiry, issue time, issuer,
token type and password-policy version before returning any claim.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import jwt

from app.core.config import Settings, get_settings

_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_MAXMEM = 64 * 1024 * 1024
_SALT_BYTES = 16
_KEY_BYTES = 32

# Upper bounds keep a malformed stored hash from forcing huge memory use.
_MAX_N = 2**15
_MAX_R = 16
_MAX_P = 4

# Tokens issued before the mandatory password-update rollout do not carry the
# current policy version. Rejecting them forces a fresh login, where legacy
# short passwords are detected and flagged.
PASSWORD_POLICY_TOKEN_VERSION = 2


class TokenValidationError(Exception):
    """The access token is missing, malformed, expired, or not authentic."""


@dataclass(frozen=True)
class TokenPayload:
    """Verified claims of an access token."""

    user_id: UUID
    company_id: UUID
    role: str
    token_id: str
    issued_at: datetime
    expires_at: datetime
    password_policy_version: int
    token_version: int


def hash_password(password: str) -> str:
    """Hash a plain-text password with a fresh random salt."""
    if not isinstance(password, str) or not password:
        raise ValueError("password must be a non-empty string")
    salt = secrets.token_bytes(_SALT_BYTES)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        maxmem=_SCRYPT_MAXMEM,
        dklen=_KEY_BYTES,
    )
    return "$".join(
        (
            "scrypt",
            str(_SCRYPT_N),
            str(_SCRYPT_R),
            str(_SCRYPT_P),
            base64.b64encode(salt).decode("ascii"),
            base64.b64encode(digest).decode("ascii"),
        )
    )


def verify_password(password: str, encoded: str) -> bool:
    """Check a password against a stored hash in constant time.

    A malformed or unknown hash is a failed check, never an error, so a bad
    database value cannot crash login.
    """
    if not isinstance(password, str) or not password:
        return False
    try:
        scheme, n_raw, r_raw, p_raw, salt_raw, digest_raw = encoded.split("$")
        if scheme != "scrypt":
            return False
        n, r, p = int(n_raw), int(r_raw), int(p_raw)
        if not (2 <= n <= _MAX_N and 1 <= r <= _MAX_R and 1 <= p <= _MAX_P):
            return False
        salt = base64.b64decode(salt_raw)
        expected = base64.b64decode(digest_raw)
        if not salt or not expected:
            return False
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=n,
            r=r,
            p=p,
            maxmem=_SCRYPT_MAXMEM,
            dklen=len(expected),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


def create_access_token(
    *,
    user_id: UUID,
    company_id: UUID,
    role: str,
    settings: Settings | None = None,
    now: datetime | None = None,
    password_policy_version: int | None = PASSWORD_POLICY_TOKEN_VERSION,
    token_version: int = 0,
) -> tuple[str, int]:
    """Sign an access token for one user of one company.

    Returns the encoded token and its lifetime in seconds.
    """
    settings = settings or get_settings()
    issued_at = now or datetime.now(timezone.utc)
    expires_at = issued_at + timedelta(
        minutes=settings.jwt_access_token_expire_minutes
    )
    claims = {
        "sub": str(user_id),
        "company_id": str(company_id),
        "role": role,
        "type": "access",
        "iss": settings.jwt_issuer,
        "iat": int(issued_at.timestamp()),
        "exp": int(expires_at.timestamp()),
        "jti": uuid4().hex,
        "tv": token_version,
    }
    if password_policy_version is not None:
        claims["pwdv"] = password_policy_version
    token = jwt.encode(
        claims, settings.jwt_secret, algorithm=settings.jwt_algorithm
    )
    return token, settings.jwt_access_token_expire_minutes * 60


def decode_access_token(
    token: str, settings: Settings | None = None
) -> TokenPayload:
    """Verify a token and return its claims.

    Raises :class:`TokenValidationError` for any problem. Callers must never
    trust the IDs in a token that did not pass this check.
    """
    settings = settings or get_settings()
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            options={
                "require": [
                    "exp",
                    "iat",
                    "iss",
                    "sub",
                    "company_id",
                    "jti",
                    "pwdv",
                    "tv",
                ]
            },
        )
    except jwt.PyJWTError as exc:
        raise TokenValidationError("Invalid or expired access token.") from exc

    try:
        if claims.get("type") != "access":
            raise TokenValidationError("Not an access token.")
        version = claims["pwdv"]
        if not isinstance(version, int) or isinstance(version, bool):
            raise TokenValidationError("Invalid access token claims.")
        if version < PASSWORD_POLICY_TOKEN_VERSION:
            raise TokenValidationError("Access token predates the password policy.")
        token_version = claims["tv"]
        if (
            not isinstance(token_version, int)
            or isinstance(token_version, bool)
            or token_version < 0
        ):
            raise TokenValidationError("Invalid access token claims.")
        return TokenPayload(
            user_id=UUID(str(claims["sub"])),
            company_id=UUID(str(claims["company_id"])),
            role=str(claims["role"]),
            token_id=str(claims["jti"]),
            issued_at=datetime.fromtimestamp(int(claims["iat"]), tz=timezone.utc),
            expires_at=datetime.fromtimestamp(int(claims["exp"]), tz=timezone.utc),
            password_policy_version=version,
            token_version=token_version,
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise TokenValidationError("Invalid access token claims.") from exc
