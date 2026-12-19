"""Message service tests, including tenant isolation."""

import uuid

import pytest

from app.schemas.conversation import ConversationCreate
from app.schemas.message import MessageCreate, MessageUpdate, SenderType
from app.services import conversation as conversation_service
from app.services import message as service
from app.services.errors import NotFoundError


def _conversation(session, company, user):
    return conversation_service.create_conversation(
        session,
        company.id,
        ConversationCreate(user_id=user.id, title="Thread"),
    )


def test_create_and_get_message(session, make_company, make_user) -> None:
    company = make_company()
    user = make_user(company)
    conversation = _conversation(session, company, user)

    message = service.create_message(
        session,
        company.id,
        MessageCreate(
            conversation_id=conversation.id,
            sender_type=SenderType.AGENT,
            sender_user_id=user.id,
            content="  Hello there  ",
        ),
    )

    assert message.company_id == company.id
    assert message.conversation_id == conversation.id
    assert message.sender_user_id == user.id
    assert message.content == "Hello there"
    assert service.get_message(session, company.id, message.id) is message


def test_list_messages_is_conversation_and_company_scoped(
    session, make_company, make_user
) -> None:
    company_a = make_company("acme")
    company_b = make_company("globex")
    user_a = make_user(company_a)
    user_b = make_user(company_b, email="b@globex.test")
    conversation_a = _conversation(session, company_a, user_a)
    conversation_b = _conversation(session, company_b, user_b)
    first = service.create_message(
        session,
        company_a.id,
        MessageCreate(
            conversation_id=conversation_a.id,
            sender_type=SenderType.USER,
            content="First",
        ),
    )
    service.create_message(
        session,
        company_b.id,
        MessageCreate(
            conversation_id=conversation_b.id,
            sender_type=SenderType.USER,
            content="Other tenant",
        ),
    )

    messages = service.list_messages(session, company_a.id, conversation_a.id)

    assert [message.id for message in messages] == [first.id]


def test_update_and_delete_message(session, make_company, make_user) -> None:
    company = make_company()
    user = make_user(company)
    conversation = _conversation(session, company, user)
    message = service.create_message(
        session,
        company.id,
        MessageCreate(
            conversation_id=conversation.id,
            sender_type=SenderType.USER,
            content="Old text",
        ),
    )

    updated = service.update_message(
        session, company.id, message.id, MessageUpdate(content="New text")
    )
    assert updated.content == "New text"

    service.delete_message(session, company.id, message.id)

    with pytest.raises(NotFoundError):
        service.get_message(session, company.id, message.id)


def test_message_cannot_use_conversation_from_another_company(
    session, make_company, make_user
) -> None:
    company_a = make_company("acme")
    company_b = make_company("globex")
    user_b = make_user(company_b, email="b@globex.test")
    conversation_b = _conversation(session, company_b, user_b)

    with pytest.raises(NotFoundError):
        service.create_message(
            session,
            company_a.id,
            MessageCreate(
                conversation_id=conversation_b.id,
                sender_type=SenderType.USER,
                content="Cross tenant",
            ),
        )


def test_message_cannot_use_sender_from_another_company(
    session, make_company, make_user
) -> None:
    company_a = make_company("acme")
    company_b = make_company("globex")
    user_a = make_user(company_a)
    user_b = make_user(company_b, email="b@globex.test")
    conversation_a = _conversation(session, company_a, user_a)

    with pytest.raises(NotFoundError):
        service.create_message(
            session,
            company_a.id,
            MessageCreate(
                conversation_id=conversation_a.id,
                sender_type=SenderType.AGENT,
                sender_user_id=user_b.id,
                content="Wrong sender",
            ),
        )


def test_cross_tenant_message_access_is_denied(
    session, make_company, make_user
) -> None:
    company_a = make_company("acme")
    company_b = make_company("globex")
    user_b = make_user(company_b, email="b@globex.test")
    conversation_b = _conversation(session, company_b, user_b)
    message_b = service.create_message(
        session,
        company_b.id,
        MessageCreate(
            conversation_id=conversation_b.id,
            sender_type=SenderType.USER,
            content="Tenant B message",
        ),
    )

    with pytest.raises(NotFoundError):
        service.get_message(session, company_a.id, message_b.id)

    with pytest.raises(NotFoundError):
        service.update_message(
            session, company_a.id, message_b.id, MessageUpdate(content="Hijacked")
        )

    with pytest.raises(NotFoundError):
        service.delete_message(session, company_a.id, message_b.id)

    with pytest.raises(NotFoundError):
        service.list_messages(session, company_a.id, conversation_b.id)


def test_missing_message_raises(session, make_company) -> None:
    company = make_company()

    with pytest.raises(NotFoundError):
        service.get_message(session, company.id, uuid.uuid4())
