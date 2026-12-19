"""Message service. Every function is scoped to one company."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Message
from app.schemas.message import MessageCreate, MessageUpdate
from app.services.base import (
    add_and_commit,
    apply_update,
    commit,
    count_rows,
    delete_and_commit,
    fetch_all,
    get_scoped,
    pagination,
)
from app.services.conversation import get_conversation
from app.services.user import get_user


def create_message(
    session: Session, company_id: UUID, payload: MessageCreate
) -> Message:
    """Create a message in a conversation of the same company."""
    get_conversation(session, company_id, payload.conversation_id)
    if payload.sender_user_id is not None:
        get_user(session, company_id, payload.sender_user_id)
    message = Message(company_id=company_id, **payload.model_dump())
    return add_and_commit(session, message)


def get_message(
    session: Session, company_id: UUID, message_id: UUID
) -> Message:
    """Return one message of this company."""
    return get_scoped(session, Message, message_id, "Message", company_id=company_id)


def list_messages(
    session: Session,
    company_id: UUID,
    conversation_id: UUID,
    *,
    limit: int = 100,
    offset: int = 0,
) -> Sequence[Message]:
    """List the messages of one conversation, oldest first.

    Ordering is :class:`Message.created_at` first and ``id`` second. The id is
    unique, so the order is total and deterministic even when two rows share a
    timestamp. New messages get a later timestamp and sort after existing
    rows, so offset pages do not shift, duplicate or skip as messages arrive.
    """
    get_conversation(session, company_id, conversation_id)
    limit, offset = pagination(limit, offset)
    statement = (
        select(Message)
        .where(
            Message.company_id == company_id,
            Message.conversation_id == conversation_id,
        )
        .order_by(Message.created_at, Message.id)
        .limit(limit)
        .offset(offset)
    )
    return fetch_all(session, statement)


def count_messages(
    session: Session, company_id: UUID, conversation_id: UUID
) -> int:
    """Count the messages in one conversation of this company."""
    get_conversation(session, company_id, conversation_id)
    return count_rows(
        session,
        select(Message.id).where(
            Message.company_id == company_id,
            Message.conversation_id == conversation_id,
        ),
    )


def update_message(
    session: Session, company_id: UUID, message_id: UUID, payload: MessageUpdate
) -> Message:
    """Change a message body."""
    message = get_message(session, company_id, message_id)
    apply_update(message, payload.model_dump(exclude_unset=True))
    commit(session)
    session.refresh(message)
    return message


def delete_message(session: Session, company_id: UUID, message_id: UUID) -> None:
    """Delete a message of this company."""
    delete_and_commit(session, get_message(session, company_id, message_id))
