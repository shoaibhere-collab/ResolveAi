"""Validation tests for the request and response schemas."""

import uuid

import pytest
from pydantic import ValidationError

from app.schemas import (
    CompanyCreate,
    CompanyRead,
    CompanyUpdate,
    ConversationCreate,
    ConversationStatus,
    KnowledgeDocumentCreate,
    MessageCreate,
    TicketUpdate,
    UserCreate,
    UserRead,
    UserRole,
)


def test_company_create_trims_and_defaults() -> None:
    payload = CompanyCreate(name="  Acme  ", slug="acme")

    assert payload.name == "Acme"
    assert payload.slug == "acme"
    assert payload.is_active is True


@pytest.mark.parametrize("name", ["", "   "])
def test_company_create_rejects_blank_name(name: str) -> None:
    with pytest.raises(ValidationError):
        CompanyCreate(name=name, slug="acme")


@pytest.mark.parametrize("slug", ["", "Acme", "with space", "-bad", "bad-"])
def test_company_create_rejects_invalid_slug(slug: str) -> None:
    with pytest.raises(ValidationError):
        CompanyCreate(name="Acme", slug=slug)


def test_company_update_is_partial() -> None:
    assert CompanyUpdate().model_dump(exclude_unset=True) == {}

    changed = CompanyUpdate(is_active=False)
    assert changed.model_dump(exclude_unset=True) == {"is_active": False}


def test_user_create_normalizes_email_and_validates_role() -> None:
    payload = UserCreate(
        email="  OWNER@ACME.TEST ",
        full_name=" Acme Owner ",
        hashed_password="hashed",
        role=UserRole.ADMIN,
    )

    assert payload.email == "owner@acme.test"
    assert payload.full_name == "Acme Owner"
    assert payload.role is UserRole.ADMIN


@pytest.mark.parametrize(
    "email", ["", "not-an-email", "missing@domain", "two words@acme.test"]
)
def test_user_create_rejects_bad_email(email: str) -> None:
    with pytest.raises(ValidationError):
        UserCreate(email=email, full_name="Name", hashed_password="hashed")


def test_user_create_rejects_unknown_role() -> None:
    with pytest.raises(ValidationError):
        UserCreate(
            email="user@acme.test",
            full_name="Name",
            hashed_password="hashed",
            role="superuser",
        )


def test_conversation_create_rejects_unknown_status() -> None:
    with pytest.raises(ValidationError):
        ConversationCreate(
            user_id=uuid.uuid4(), title="Help", status="archived"
        )


def test_message_create_rejects_blank_content_and_bad_sender() -> None:
    with pytest.raises(ValidationError):
        MessageCreate(
            conversation_id=uuid.uuid4(), sender_type="user", content="   "
        )

    with pytest.raises(ValidationError):
        MessageCreate(
            conversation_id=uuid.uuid4(), sender_type="robot", content="Hello"
        )


def test_document_create_validates_source_url() -> None:
    with pytest.raises(ValidationError):
        KnowledgeDocumentCreate(
            title="Policy", content="Text", source_url="not-a-url"
        )

    with pytest.raises(ValidationError):
        KnowledgeDocumentCreate(
            title="Policy", content="Text", source_url="ftp://example.com/doc"
        )

    payload = KnowledgeDocumentCreate(
        title="Policy", content="Text", source_url="https://example.com/doc"
    )
    assert payload.source_url == "https://example.com/doc"


@pytest.mark.parametrize(
    ("field", "value"),
    [("status", "done"), ("priority", "critical")],
)
def test_ticket_update_rejects_unknown_enum(field: str, value: str) -> None:
    with pytest.raises(ValidationError):
        TicketUpdate(**{field: value})


def test_response_schemas_read_orm_objects(session, make_company, make_user) -> None:
    company = make_company()
    user = make_user(company)

    company_read = CompanyRead.model_validate(company)
    user_read = UserRead.model_validate(user)

    assert company_read.name == "Acme"
    assert str(company_read.id) == str(company.id)
    assert user_read.company_id == company.id
    assert ConversationStatus.OPEN.value == "open"
    assert "hashed_password" not in user_read.model_dump()
