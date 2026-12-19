"""Conversation service tests, including tenant isolation."""

import uuid

import pytest

from app.schemas.conversation import (
    ConversationCreate,
    ConversationStatus,
    ConversationUpdate,
)
from app.schemas.user import UserUpdate
from app.services import conversation as service
from app.services import user as user_service
from app.services.errors import NotFoundError, ValidationError


def test_create_and_get_conversation(
    session, make_company, make_user
) -> None:
    company = make_company()
    user = make_user(company)

    conversation = service.create_conversation(
        session, company.id, ConversationCreate(user_id=user.id, title="Login help")
    )

    assert conversation.company_id == company.id
    assert conversation.user_id == user.id
    assert conversation.status == "open"
    assert service.get_conversation(session, company.id, conversation.id) is conversation


def test_list_conversations_is_company_scoped(
    session, make_company, make_user
) -> None:
    company_a = make_company("acme")
    company_b = make_company("globex")
    user_a = make_user(company_a)
    user_b = make_user(company_b, email="b@globex.test")
    first = service.create_conversation(
        session, company_a.id, ConversationCreate(user_id=user_a.id, title="A")
    )
    service.create_conversation(
        session, company_b.id, ConversationCreate(user_id=user_b.id, title="B")
    )

    conversations = service.list_conversations(session, company_a.id)

    assert [conversation.id for conversation in conversations] == [first.id]


def test_update_and_delete_conversation(
    session, make_company, make_user
) -> None:
    company = make_company()
    user = make_user(company)
    conversation = service.create_conversation(
        session, company.id, ConversationCreate(user_id=user.id, title="Old")
    )

    updated = service.update_conversation(
        session,
        company.id,
        conversation.id,
        ConversationUpdate(title="New", status=ConversationStatus.CLOSED),
    )

    assert updated.title == "New"
    assert updated.status == "closed"

    service.delete_conversation(session, company.id, conversation.id)

    with pytest.raises(NotFoundError):
        service.get_conversation(session, company.id, conversation.id)


def test_create_with_user_from_another_company_is_denied(
    session, make_company, make_user
) -> None:
    company_a = make_company("acme")
    company_b = make_company("globex")
    user_b = make_user(company_b, email="b@globex.test")

    with pytest.raises(NotFoundError):
        service.create_conversation(
            session,
            company_a.id,
            ConversationCreate(user_id=user_b.id, title="Cross tenant"),
        )


def test_reassign_to_user_from_another_company_is_denied(
    session, make_company, make_user
) -> None:
    company_a = make_company("acme")
    company_b = make_company("globex")
    user_a = make_user(company_a)
    user_b = make_user(company_b, email="b@globex.test")
    conversation = service.create_conversation(
        session, company_a.id, ConversationCreate(user_id=user_a.id, title="Thread")
    )

    with pytest.raises(NotFoundError):
        service.update_conversation(
            session,
            company_a.id,
            conversation.id,
            ConversationUpdate(user_id=user_b.id),
        )


def test_cross_tenant_access_is_denied(session, make_company, make_user) -> None:
    company_a = make_company("acme")
    company_b = make_company("globex")
    user_b = make_user(company_b, email="b@globex.test")
    conversation_b = service.create_conversation(
        session, company_b.id, ConversationCreate(user_id=user_b.id, title="B")
    )

    with pytest.raises(NotFoundError):
        service.get_conversation(session, company_a.id, conversation_b.id)

    with pytest.raises(NotFoundError):
        service.update_conversation(
            session,
            company_a.id,
            conversation_b.id,
            ConversationUpdate(title="Hijacked"),
        )

    with pytest.raises(NotFoundError):
        service.delete_conversation(session, company_a.id, conversation_b.id)


def test_missing_conversation_raises(session, make_company) -> None:
    company = make_company()

    with pytest.raises(NotFoundError):
        service.get_conversation(session, company.id, uuid.uuid4())


def test_assign_active_agent_succeeds(session, make_company, make_user) -> None:
    company = make_company()
    owner = make_user(company)
    agent = make_user(company, email="agent@acme.test", role="agent")
    conversation = service.create_conversation(
        session, company.id, ConversationCreate(user_id=owner.id, title="Thread")
    )

    updated = service.update_conversation(
        session,
        company.id,
        conversation.id,
        ConversationUpdate(assigned_to_user_id=agent.id),
    )

    assert updated.assigned_to_user_id == agent.id


def test_assign_viewer_is_rejected(session, make_company, make_user) -> None:
    company = make_company()
    owner = make_user(company)
    viewer = make_user(company, email="viewer@acme.test", role="viewer")
    conversation = service.create_conversation(
        session, company.id, ConversationCreate(user_id=owner.id, title="Thread")
    )

    with pytest.raises(ValidationError):
        service.update_conversation(
            session,
            company.id,
            conversation.id,
            ConversationUpdate(assigned_to_user_id=viewer.id),
        )

    assert service.get_conversation(
        session, company.id, conversation.id
    ).assigned_to_user_id is None


def test_assign_inactive_user_is_rejected(
    session, make_company, make_user
) -> None:
    company = make_company()
    owner = make_user(company)
    inactive = make_user(company, email="gone@acme.test", role="agent")
    user_service.update_user(
        session, company.id, inactive.id, UserUpdate(is_active=False)
    )
    conversation = service.create_conversation(
        session, company.id, ConversationCreate(user_id=owner.id, title="Thread")
    )

    with pytest.raises(ValidationError):
        service.update_conversation(
            session,
            company.id,
            conversation.id,
            ConversationUpdate(assigned_to_user_id=inactive.id),
        )


def test_unassign_does_not_require_active_user(
    session, make_company, make_user
) -> None:
    company = make_company()
    owner = make_user(company)
    agent = make_user(company, email="agent@acme.test", role="agent")
    conversation = service.create_conversation(
        session, company.id, ConversationCreate(user_id=owner.id, title="Thread")
    )
    service.update_conversation(
        session,
        company.id,
        conversation.id,
        ConversationUpdate(assigned_to_user_id=agent.id),
    )
    user_service.update_user(
        session, company.id, agent.id, UserUpdate(is_active=False)
    )

    updated = service.update_conversation(
        session,
        company.id,
        conversation.id,
        ConversationUpdate(assigned_to_user_id=None),
    )

    assert updated.assigned_to_user_id is None
