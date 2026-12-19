"""PostgreSQL-backed login rate limiting.

Counters live in the database so every worker process shares the same limits.
Updates use an atomic PostgreSQL upsert, and rows expire automatically.

Limits:
- 5 failed attempts per 15 minutes for each (IP, normalized email).
- 10 failed attempts per 15 minutes for each account across all IPs.
- 20 failed attempts per 15 minutes for each IP.
- After the limit, cooldowns grow progressively up to the window size.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import case, delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import LoginRateLimit

WINDOW_SECONDS = 15 * 60
KEY_LIMIT = 5
ACCOUNT_LIMIT = 10
IP_LIMIT = 20
_ACCOUNT_BASE_COOLDOWN = 15
_IP_BASE_COOLDOWN = 10


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _keys(
    client_ip: str, email: str, company_slug: str = ""
) -> tuple[str, str, str]:
    normalized = (email or "").strip().lower()
    slug = (company_slug or "").strip().lower() or "-"
    return (
        f"ip:{client_ip}",
        f"account:{client_ip}:{normalized}",
        f"global-account:{slug}:{normalized}",
    )


def _limit_for(key: str) -> int:
    if key.startswith("ip:"):
        return IP_LIMIT
    if key.startswith("global-account:"):
        return ACCOUNT_LIMIT
    return KEY_LIMIT


def _effective_expiry(row: LoginRateLimit) -> datetime:
    """Return when the current lockout (or window) ends for a row."""
    limit = _limit_for(row.key)
    if row.attempts < limit:
        return row.window_started_at + timedelta(seconds=WINDOW_SECONDS)
    base = _IP_BASE_COOLDOWN if row.key.startswith("ip:") else _ACCOUNT_BASE_COOLDOWN
    extra = row.attempts - limit
    cooldown = min(WINDOW_SECONDS, base * (2 ** min(extra, 6)))
    return row.window_started_at + timedelta(seconds=cooldown)


def check_login_allowed(
    session: Session,
    client_ip: str,
    email: str,
    *,
    company_slug: str = "",
) -> tuple[bool, int]:
    """Return ``(allowed, retry_after_seconds)`` for one login attempt."""
    now = _now()
    rows = session.scalars(
        select(LoginRateLimit).where(
            LoginRateLimit.key.in_(_keys(client_ip, email, company_slug))
        )
    ).all()
    for row in rows:
        if row.expires_at <= now:
            continue
        if row.attempts >= _limit_for(row.key):
            expires = _effective_expiry(row)
            if expires > now:
                retry = max(1, int((expires - now).total_seconds()))
                return False, retry
    return True, 0


def _record_failure(session: Session, key: str) -> None:
    now = _now()
    window_end = now + timedelta(seconds=WINDOW_SECONDS)
    statement: Any = insert(LoginRateLimit).values(
        key=key,
        attempts=1,
        window_started_at=now,
        expires_at=window_end,
    )
    statement = statement.on_conflict_do_update(
        index_elements=[LoginRateLimit.key],
        set_={
            "attempts": case(
                (LoginRateLimit.expires_at <= now, 1),
                else_=LoginRateLimit.attempts + 1,
            ),
            "window_started_at": case(
                (LoginRateLimit.expires_at <= now, now),
                else_=LoginRateLimit.window_started_at,
            ),
            "expires_at": case(
                (LoginRateLimit.expires_at <= now, window_end),
                else_=LoginRateLimit.expires_at,
            ),
        },
    )
    session.execute(statement)


def record_login_attempt(
    session: Session,
    client_ip: str,
    email: str,
    success: bool,
    *,
    company_slug: str = "",
) -> None:
    """Record a failed attempt, or clear account keys after a success."""
    ip_key, account_key, global_account_key = _keys(
        client_ip, email, company_slug
    )
    if success:
        session.execute(
            delete(LoginRateLimit).where(
                LoginRateLimit.key.in_([account_key, global_account_key])
            )
        )
    else:
        _record_failure(session, ip_key)
        _record_failure(session, account_key)
        _record_failure(session, global_account_key)
    session.commit()


def reset_rate_limits(session: Session) -> None:
    """Delete all rate-limit rows. Intended for tests."""
    session.execute(delete(LoginRateLimit))
    session.commit()
