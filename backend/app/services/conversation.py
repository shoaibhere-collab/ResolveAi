"""Conversation service. Every function is scoped to one company."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import ColumnElement, select
from sqlalchemy.orm import Session

from app.models import Conversation
from app.schemas.conversation import (
    ConversationCreate,
    ConversationStatus,
    ConversationUpdate,
)
from app.schemas.user import UserRole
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
from app.services.errors import ValidationError
from app.services.user import get_user

# Only these roles can own a conversation. Viewers may read but not act on it.
ASSIGNABLE_ROLES = frozenset(
    {UserRole.OWNER, UserRole.ADMIN, UserRole.AGENT}
)


def _escape_like(term: str) -> str:
    """Escape wildcards so a search term matches literally."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _filters(
    company_id: UUID,
    *,
    status: ConversationStatus | None = None,
    user_id: UUID | None = None,
    assigned_to_user_id: UUID | None = None,
    search: str | None = None,
) -> list[ColumnElement[bool]]:
    """Build the tenant scope and optional filters for a list query."""
    conditions: list[ColumnElement[bool]] = [
        Conversation.company_id == company_id
    ]
    if status is not None:
        conditions.append(Conversation.status == status)
    if user_id is not None:
        conditions.append(Conversation.user_id == user_id)
    if assigned_to_user_id is not None:
        conditions.append(Conversation.assigned_to_user_id == assigned_to_user_id)
    term = (search or "").strip()
    if term:
        pattern = f"%{_escape_like(term)}%"
        conditions.append(Conversation.title.ilike(pattern, escape="\\"))
    return conditions


def create_conversation(
    session: Session, company_id: UUID, payload: ConversationCreate
) -> Conversation:
    """Create a conversation for a user of the same company."""
    get_user(session, company_id, payload.user_id)
    conversation = Conversation(company_id=company_id, **payload.model_dump())
    return add_and_commit(session, conversation)


def get_conversation(
    session: Session, company_id: UUID, conversation_id: UUID
) -> Conversation:
    """Return one conversation of this company."""
    return get_scoped(
        session, Conversation, conversation_id, "Conversation", company_id=company_id
    )


def list_conversations(
    session: Session,
    company_id: UUID,
    *,
    status: ConversationStatus | None = None,
    user_id: UUID | None = None,
    assigned_to_user_id: UUID | None = None,
    search: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> Sequence[Conversation]:
    """List conversations of one company, newest first."""
    limit, offset = pagination(limit, offset)
    statement = (
        select(Conversation)
        .where(
            *_filters(
                company_id,
                status=status,
                user_id=user_id,
                assigned_to_user_id=assigned_to_user_id,
                search=search,
            )
        )
        .order_by(Conversation.created_at.desc(), Conversation.id)
    )
    return fetch_all(session, statement.limit(limit).offset(offset))


def count_conversations(
    session: Session,
    company_id: UUID,
    *,
    status: ConversationStatus | None = None,
    user_id: UUID | None = None,
    assigned_to_user_id: UUID | None = None,
    search: str | None = None,
) -> int:
    """Count the conversations of one company that match the filters."""
    statement = select(Conversation.id).where(
        *_filters(
            company_id,
            status=status,
            user_id=user_id,
            assigned_to_user_id=assigned_to_user_id,
            search=search,
        )
    )
    return count_rows(session, statement)


def update_conversation(
    session: Session,
    company_id: UUID,
    conversation_id: UUID,
    payload: ConversationUpdate,
) -> Conversation:
    """Change a conversation. New references must belong to the same company.

    An explicit ``assigned_to_user_id: null`` unassigns the conversation.
    """
    conversation = get_conversation(session, company_id, conversation_id)
    values = payload.model_dump(exclude_unset=True)
    new_user_id = values.get("user_id")
    if new_user_id is not None:
        get_user(session, company_id, new_user_id)
    new_assignee_id = values.get("assigned_to_user_id")
    if new_assignee_id is not None:
        assignee = get_user(session, company_id, new_assignee_id)
        if not assignee.is_active:
            raise ValidationError(
                "An inactive user cannot be assigned to a conversation."
            )
        if assignee.role not in ASSIGNABLE_ROLES:
            raise ValidationError(
                "Only owners, admins and agents can be assigned to a conversation."
            )
    apply_update(conversation, values, nullable=frozenset({"assigned_to_user_id"}))
    commit(session)
    session.refresh(conversation)
    return conversation


def delete_conversation(
    session: Session, company_id: UUID, conversation_id: UUID
) -> None:
    """Delete a conversation and, by cascade, its messages."""
    delete_and_commit(
        session, get_conversation(session, company_id, conversation_id)
    )
