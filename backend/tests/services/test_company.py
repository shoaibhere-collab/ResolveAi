"""Company service tests."""

import uuid

import pytest
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.schemas.company import CompanyCreate, CompanyUpdate
from app.services import company as service
from app.services.errors import ConflictError, DatabaseError, NotFoundError


def test_create_and_get_company(session, make_company) -> None:
    company = make_company("acme")

    assert company.slug == "acme"
    assert service.get_company(session, company.id) is company
    assert service.get_company(session, company.id).is_active is True


def test_list_companies(session, make_company) -> None:
    make_company("acme")
    make_company("globex")

    companies = service.list_companies(session)

    assert {company.slug for company in companies} == {"acme", "globex"}


def test_update_company(session, make_company) -> None:
    company = make_company("acme")

    updated = service.update_company(
        session, company.id, CompanyUpdate(name="Acme Support", is_active=False)
    )

    assert updated.name == "Acme Support"
    assert updated.slug == "acme"
    assert updated.is_active is False


def test_duplicate_slug_is_rejected(session, make_company) -> None:
    make_company("acme")

    with pytest.raises(ConflictError):
        service.create_company(session, CompanyCreate(name="Other", slug="acme"))


def test_update_to_duplicate_slug_is_rejected(session, make_company) -> None:
    make_company("acme")
    other = make_company("globex")

    with pytest.raises(ConflictError):
        service.update_company(session, other.id, CompanyUpdate(slug="acme"))


def test_missing_company_raises(session) -> None:
    with pytest.raises(NotFoundError):
        service.get_company(session, uuid.uuid4())

    with pytest.raises(NotFoundError):
        service.update_company(session, uuid.uuid4(), CompanyUpdate(name="X"))

    with pytest.raises(NotFoundError):
        service.delete_company(session, uuid.uuid4())


def test_delete_company_cascades(session, make_company, make_user) -> None:
    company = make_company("acme")
    user = make_user(company)
    user_id = user.id

    service.delete_company(session, company.id)

    with pytest.raises(NotFoundError):
        service.get_company(session, company.id)
    from app.services import user as user_service

    with pytest.raises(NotFoundError):
        user_service.get_user(session, company.id, user_id)


def test_database_error_is_wrapped(session, make_company, monkeypatch) -> None:
    def fail() -> None:
        raise SQLAlchemyError("connection lost")

    monkeypatch.setattr(session, "commit", fail)

    with pytest.raises(DatabaseError):
        service.create_company(session, CompanyCreate(name="Acme", slug="acme"))


def test_integrity_error_becomes_conflict(session, monkeypatch) -> None:
    def fail() -> None:
        raise IntegrityError("INSERT", {}, Exception("duplicate key"))

    monkeypatch.setattr(session, "commit", fail)

    with pytest.raises(ConflictError):
        service.create_company(session, CompanyCreate(name="Acme", slug="acme"))
