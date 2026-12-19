"""Model creation, relationship, and tenant isolation tests."""

import uuid

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Company,
    Conversation,
    KnowledgeDocument,
    Message,
    Ticket,
    User,
)


def make_tenant(
    session: Session, slug: str = "acme", email: str = "owner@acme.test"
) -> tuple[Company, User]:
    """Create a company with an owner and flush it."""
    company = Company(name=slug.title(), slug=slug)
    user = User(
        email=email,
        full_name=f"{slug.title()} Owner",
        hashed_password="hashed",
        role="owner",
        company=company,
    )
    session.add(user)
    session.flush()
    return company, user


def test_company_and_user_creation(session: Session) -> None:
    company, user = make_tenant(session)

    assert isinstance(company.id, uuid.UUID)
    assert isinstance(user.id, uuid.UUID)
    assert company.created_at is not None
    assert company.updated_at is not None
    assert user.company_id == company.id
    assert user.company is company
    assert company.users == [user]
    assert user.role == "owner"
    assert user.is_active is True


def test_conversation_and_messages_relationships(session: Session) -> None:
    company, user = make_tenant(session)
    conversation = Conversation(title="Login help", user=user)
    session.add(conversation)
    session.flush()

    first = Message(content="I cannot log in", sender_type="user", conversation=conversation)
    second = Message(
        content="Try resetting the password",
        sender_type="agent",
        conversation=conversation,
        sender=user,
    )
    session.add_all([first, second])
    session.flush()

    assert conversation.company_id == company.id
    assert conversation.user is user
    assert conversation.company is company
    assert company.conversations == [conversation]
    assert user.conversations == [conversation]
    assert len(conversation.messages) == 2
    assert first.sender is None
    assert second.sender is user
    assert first.company_id == company.id
    assert user.messages == [second]


def test_document_and_ticket_creation(session: Session) -> None:
    company, user = make_tenant(session)
    document = KnowledgeDocument(
        title="Refund policy", content="Refunds within 30 days.", company=company
    )
    conversation = Conversation(title="Refund request", user=user)
    ticket = Ticket(
        subject="Refund not processed",
        description="Customer has waited two weeks.",
        conversation=conversation,
        created_by=user,
        assigned_to=user,
        company=company,
    )
    session.add_all([document, ticket])
    session.flush()

    assert document.company is company
    assert document.status == "pending"
    assert company.knowledge_documents == [document]
    assert ticket.company is company
    assert ticket.conversation is conversation
    assert ticket.created_by is user
    assert ticket.assigned_to is user
    assert ticket.status == "open"
    assert ticket.priority == "normal"
    assert company.tickets == [ticket]
    assert conversation.tickets == [ticket]


def test_same_email_allowed_in_different_tenants(session: Session) -> None:
    _, first = make_tenant(session, slug="acme")
    _, second = make_tenant(session, slug="globex")

    assert first.email == second.email
    assert first.company_id != second.company_id


def test_duplicate_email_rejected_in_same_tenant(session: Session) -> None:
    company, user = make_tenant(session)
    duplicate = User(
        email=user.email,
        full_name="Duplicate",
        hashed_password="hashed",
        company=company,
    )
    session.add(duplicate)

    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


def test_conversation_cannot_link_user_from_another_tenant(session: Session) -> None:
    company_a, _ = make_tenant(session, slug="acme")
    _, user_b = make_tenant(session, slug="globex")

    session.add(
        Conversation(
            title="Cross tenant", company_id=company_a.id, user_id=user_b.id
        )
    )

    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


def test_message_cannot_link_conversation_from_another_tenant(
    session: Session,
) -> None:
    company_a, user_a = make_tenant(session, slug="acme")
    conversation_a = Conversation(title="Tenant A thread", user=user_a)
    session.add(conversation_a)
    session.flush()
    _, user_b = make_tenant(session, slug="globex")

    session.add(
        Message(
            content="Wrong tenant",
            sender_type="agent",
            company_id=user_b.company_id,
            conversation_id=conversation_a.id,
            sender_user_id=user_b.id,
        )
    )

    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


def test_message_sender_must_belong_to_same_tenant(session: Session) -> None:
    company_a, user_a = make_tenant(session, slug="acme")
    conversation_a = Conversation(title="Tenant A thread", user=user_a)
    session.add(conversation_a)
    session.flush()
    _, user_b = make_tenant(session, slug="globex")

    session.add(
        Message(
            content="Wrong sender",
            sender_type="agent",
            company_id=company_a.id,
            conversation_id=conversation_a.id,
            sender_user_id=user_b.id,
        )
    )

    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


def test_ticket_cannot_assign_user_from_another_tenant(session: Session) -> None:
    company_a, _ = make_tenant(session, slug="acme")
    _, user_b = make_tenant(session, slug="globex")

    session.add(
        Ticket(
            subject="Cross tenant",
            description="Assignee belongs to another company.",
            company_id=company_a.id,
            created_by_user_id=user_b.id,
        )
    )

    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


def test_invalid_enum_values_rejected(session: Session) -> None:
    company, _ = make_tenant(session)

    session.add(
        User(
            email="other@acme.test",
            full_name="Invalid role",
            hashed_password="hashed",
            role="superuser",
            company=company,
        )
    )

    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


def test_deleting_company_cascades_to_tenant_data(session: Session) -> None:
    company, user = make_tenant(session)
    conversation = Conversation(title="Thread", user=user)
    ticket = Ticket(
        subject="Subject",
        description="Body",
        conversation=conversation,
        created_by=user,
        company=company,
    )
    document = KnowledgeDocument(title="Doc", content="Body", company=company)
    session.add_all([conversation, ticket, document])
    session.flush()
    session.add(Message(content="Hi", sender_type="user", conversation=conversation))
    session.flush()

    session.delete(company)
    session.flush()

    assert session.query(User).count() == 0
    assert session.query(Conversation).count() == 0
    assert session.query(Message).count() == 0
    assert session.query(Ticket).count() == 0
    assert session.query(KnowledgeDocument).count() == 0
