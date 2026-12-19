from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.rate_limit import (
    check_login_allowed,
    record_login_attempt,
    reset_rate_limits,
)
from app.models import LoginRateLimit


def test_login_rate_limit_returns_429(client, session, make_company, make_user):
    reset_rate_limits(session)
    company = make_company("acme")
    make_user(company, email="owner@acme.test", role="owner")

    for _ in range(5):
        client.post(
            "/api/v1/auth/login",
            json={
                "company_slug": "acme",
                "email": "owner@acme.test",
                "password": "wrong-password",
            },
        )

    response = client.post(
        "/api/v1/auth/login",
        json={
            "company_slug": "acme",
            "email": "owner@acme.test",
            "password": "wrong-password",
        },
    )
    assert response.status_code == 429
    assert "Retry-After" in response.headers


def test_rate_limit_is_shared_across_sessions(engine):
    with Session(engine) as first, Session(engine) as second:
        first.execute(delete(LoginRateLimit))
        first.commit()
        try:
            for _ in range(5):
                record_login_attempt(first, "10.0.0.1", "user@acme.test", False)

            allowed, retry_after = check_login_allowed(
                second, "10.0.0.1", "USER@acme.test"
            )
            assert allowed is False
            assert retry_after > 0
        finally:
            second.execute(delete(LoginRateLimit))
            second.commit()


def test_global_account_limit_blocks_distributed_ips(session):
    reset_rate_limits(session)
    for index in range(10):
        record_login_attempt(
            session,
            f"198.51.100.{index}",
            "victim@acme.test",
            False,
            company_slug="acme",
        )

    allowed, retry_after = check_login_allowed(
        session,
        "203.0.113.50",
        "victim@acme.test",
        company_slug="acme",
    )
    assert allowed is False
    assert retry_after > 0
    reset_rate_limits(session)


def test_ip_limit_is_retained_for_different_accounts(session):
    reset_rate_limits(session)
    for index in range(20):
        record_login_attempt(
            session,
            "198.51.100.10",
            f"user{index}@acme.test",
            False,
            company_slug="acme",
        )

    allowed, retry_after = check_login_allowed(
        session,
        "198.51.100.10",
        "new@acme.test",
        company_slug="acme",
    )
    assert allowed is False
    assert retry_after > 0
    reset_rate_limits(session)


def test_concurrent_distributed_failures_are_atomic(engine):
    key = "global-account:acme:race@acme.test"
    with Session(engine) as setup:
        setup.execute(delete(LoginRateLimit))
        setup.commit()

    def fail(index: int) -> None:
        with Session(engine) as worker:
            record_login_attempt(
                worker,
                f"192.0.2.{index}",
                "race@acme.test",
                False,
                company_slug="acme",
            )

    try:
        with ThreadPoolExecutor(max_workers=10) as pool:
            list(pool.map(fail, range(12)))

        with Session(engine) as check:
            row = check.scalar(
                select(LoginRateLimit).where(LoginRateLimit.key == key)
            )
            assert row is not None
            assert row.attempts == 12
            allowed, retry_after = check_login_allowed(
                check,
                "203.0.113.99",
                "race@acme.test",
                company_slug="acme",
            )
            assert allowed is False
            assert retry_after > 0
    finally:
        with Session(engine) as cleanup:
            cleanup.execute(delete(LoginRateLimit))
            cleanup.commit()


def test_csrf_origin_rejected(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"company_slug": "acme", "email": "a@b.test", "password": "x"},
        headers={"Origin": "http://evil.example"},
    )
    assert response.status_code == 403
