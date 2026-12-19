"""User service tests, including tenant isolation."""

import uuid

import pytest

from app.schemas.user import UserCreate, UserRole, UserUpdate
from app.services import user as service
from app.services.errors import ConflictError, NotFoundError


def test_create_and_get_user(session, make_company) -> None:
    company = make_company()
    user = service.create_user(
        session,
        company.id,
        UserCreate(
            email="Agent@Acme.test",
            full_name="Agent Smith",
            hashed_password="hashed",
            role=UserRole.AGENT,
        ),
    )

    assert user.company_id == company.id
    assert user.email == "agent@acme.test"
    assert user.role == "agent"
    assert service.get_user(session, company.id, user.id) is user


def test_list_users_is_company_scoped(session, make_company, make_user) -> None:
    company_a = make_company("acme")
    company_b = make_company("globex")
    make_user(company_a, email="a@acme.test")
    make_user(company_b, email="b@globex.test")

    users = service.list_users(session, company_a.id)

    assert [user.email for user in users] == ["a@acme.test"]


def test_same_email_allowed_in_different_companies(
    session, make_company, make_user
) -> None:
    company_a = make_company("acme")
    company_b = make_company("globex")

    first = make_user(company_a, email="owner@same.test")
    second = make_user(company_b, email="owner@same.test")

    assert first.email == second.email
    assert first.company_id != second.company_id


def test_duplicate_email_rejected_in_same_company(
    session, make_company, make_user
) -> None:
    company = make_company()
    make_user(company, email="owner@acme.test")

    with pytest.raises(ConflictError):
        make_user(company, email="OWNER@ACME.TEST")


def test_update_and_delete_user(session, make_company, make_user) -> None:
    company = make_company()
    user = make_user(company)

    updated = service.update_user(
        session,
        company.id,
        user.id,
        UserUpdate(full_name="New Name", role=UserRole.ADMIN, is_active=False),
    )

    assert updated.full_name == "New Name"
    assert updated.role == "admin"
    assert updated.is_active is False

    service.delete_user(session, company.id, user.id)

    with pytest.raises(NotFoundError):
        service.get_user(session, company.id, user.id)


def test_update_email_conflict(session, make_company, make_user) -> None:
    company = make_company()
    make_user(company, email="first@acme.test")
    second = make_user(company, email="second@acme.test")

    with pytest.raises(ConflictError):
        service.update_user(
            session, company.id, second.id, UserUpdate(email="first@acme.test")
        )


def test_cross_tenant_access_is_denied(session, make_company, make_user) -> None:
    company_a = make_company("acme")
    company_b = make_company("globex")
    user_b = make_user(company_b, email="b@globex.test")

    with pytest.raises(NotFoundError):
        service.get_user(session, company_a.id, user_b.id)

    with pytest.raises(NotFoundError):
        service.update_user(
            session, company_a.id, user_b.id, UserUpdate(full_name="Hijacked")
        )

    with pytest.raises(NotFoundError):
        service.delete_user(session, company_a.id, user_b.id)


def test_missing_user_raises(session, make_company) -> None:
    company = make_company()

    with pytest.raises(NotFoundError):
        service.get_user(session, company.id, uuid.uuid4())

    with pytest.raises(NotFoundError):
        service.create_user(
            session,
            uuid.uuid4(),
            UserCreate(
                email="user@acme.test",
                full_name="Name",
                hashed_password="hashed",
            ),
        )
