"""Signup, login and token-identity service tests."""

import uuid

import pytest
from pydantic import ValidationError

from app.schemas.auth import LoginRequest, SignupRequest
from app.schemas.user import UserRole, UserUpdate
from app.services import auth as service
from app.services import company as company_service
from app.services import user as user_service
from app.services.errors import AuthenticationError, ConflictError, NotFoundError


def _signup(slug: str = "acme", email: str = "owner@acme.test") -> SignupRequest:
    return SignupRequest(
        company_name=slug.title(),
        company_slug=slug,
        email=email,
        full_name=f"{slug.title()} Owner",
        password="correct horse battery",
    )


def _login(slug: str = "acme", email: str = "owner@acme.test") -> LoginRequest:
    return LoginRequest(
        company_slug=slug,
        email=email,
        password="correct horse battery",
    )


def test_signup_creates_company_and_hashed_owner(session) -> None:
    company, user = service.signup(session, _signup())

    assert company.slug == "acme"
    assert company.is_active is True
    assert user.company_id == company.id
    assert user.email == "owner@acme.test"
    assert user.role == UserRole.OWNER
    assert user.hashed_password != "correct horse battery"
    assert "correct horse battery" not in user.hashed_password


def test_signup_rejects_duplicate_slug(session) -> None:
    service.signup(session, _signup("acme", "first@acme.test"))

    with pytest.raises(ConflictError):
        service.signup(session, _signup("acme", "second@acme.test"))


def test_signup_ignores_claimed_company_or_role(session) -> None:
    payload = _signup()

    with pytest.raises(ValidationError):
        SignupRequest(**payload.model_dump(), company_id=str(uuid.uuid4()))
    with pytest.raises(ValidationError):
        SignupRequest(**payload.model_dump(), role="owner")


def test_login_succeeds_with_correct_credentials(session) -> None:
    company, user = service.signup(session, _signup())

    logged_in_company, logged_in_user = service.authenticate(session, _login())

    assert logged_in_company.id == company.id
    assert logged_in_user.id == user.id


def test_login_rejects_wrong_password(session) -> None:
    service.signup(session, _signup())

    with pytest.raises(AuthenticationError):
        service.authenticate(
            session,
            LoginRequest(
                company_slug="acme",
                email="owner@acme.test",
                password="wrong password",
            ),
        )


def test_login_rejects_unknown_email_and_company(session) -> None:
    service.signup(session, _signup())

    with pytest.raises(AuthenticationError):
        service.authenticate(session, _login(email="missing@acme.test"))

    with pytest.raises(AuthenticationError):
        service.authenticate(session, _login(slug="globex"))


def test_login_is_tenant_scoped_for_duplicate_emails(session) -> None:
    acme, acme_user = service.signup(session, _signup("acme", "owner@same.test"))
    globex, globex_user = service.signup(session, _signup("globex", "owner@same.test"))

    assert acme_user.email == globex_user.email
    assert acme.id != globex.id

    company, user = service.authenticate(
        session,
        LoginRequest(
            company_slug="globex",
            email="owner@same.test",
            password="correct horse battery",
        ),
    )

    assert company.id == globex.id
    assert user.id == globex_user.id


def test_login_rejects_inactive_user(session) -> None:
    _, user = service.signup(session, _signup())
    user_service.update_user(
        session, user.company_id, user.id, UserUpdate(is_active=False)
    )

    with pytest.raises(AuthenticationError):
        service.authenticate(session, _login())


def test_login_rejects_inactive_company(session) -> None:
    company, _ = service.signup(session, _signup())
    from app.schemas.company import CompanyUpdate

    company_service.update_company(session, company.id, CompanyUpdate(is_active=False))

    with pytest.raises(AuthenticationError):
        service.authenticate(session, _login())


def test_resolve_current_user(session) -> None:
    company, user = service.signup(session, _signup())

    resolved_company, resolved_user = service.resolve_current_user(
        session,
        user_id=user.id,
        company_id=company.id,
        role="owner",
        token_version=user.token_version,
    )

    assert resolved_company.id == company.id
    assert resolved_user.id == user.id


def test_resolve_current_user_denies_cross_tenant(session) -> None:
    acme, acme_user = service.signup(session, _signup("acme", "owner@acme.test"))
    globex, _ = service.signup(session, _signup("globex", "owner@globex.test"))

    with pytest.raises(AuthenticationError):
        service.resolve_current_user(
            session,
            user_id=acme_user.id,
            company_id=globex.id,
            role="owner",
            token_version=acme_user.token_version,
        )
    # Wrong company for a real user must not leak that the user exists.
    with pytest.raises(AuthenticationError):
        service.resolve_current_user(
            session,
            user_id=uuid.uuid4(),
            company_id=acme.id,
            role="owner",
            token_version=0,
        )
    assert acme.id != globex.id


def test_resolve_current_user_rejects_stale_role_and_inactive_user(session) -> None:
    company, user = service.signup(session, _signup())

    with pytest.raises(AuthenticationError):
        service.resolve_current_user(
            session,
            user_id=user.id,
            company_id=company.id,
            role="admin",
            token_version=user.token_version,
        )

    user_service.update_user(
        session, company.id, user.id, UserUpdate(is_active=False)
    )
    with pytest.raises(AuthenticationError):
        service.resolve_current_user(
            session,
            user_id=user.id,
            company_id=company.id,
            role="owner",
            token_version=user.token_version,
        )


def test_resolve_unknown_user_raises(session) -> None:
    company, _ = service.signup(session, _signup())

    with pytest.raises(AuthenticationError):
        service.resolve_current_user(
            session,
            user_id=uuid.uuid4(),
            company_id=company.id,
            role="owner",
            token_version=0,
        )
    with pytest.raises(NotFoundError):
        user_service.get_user(session, company.id, uuid.uuid4())
