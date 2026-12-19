"""Ticket service. Every function is scoped to one company."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Ticket
from app.schemas.ticket import TicketCreate, TicketPriority, TicketStatus, TicketUpdate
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
from app.services.errors import ConflictError
from app.services.company import get_company
from app.services.conversation import get_conversation
from app.services.user import get_user


def _check_references(
    session: Session,
    company_id: UUID,
    *,
    conversation_id: UUID | None,
    created_by_user_id: UUID | None = None,
    assigned_to_user_id: UUID | None = None,
) -> None:
    """Reject references to records in another company."""
    if conversation_id is not None:
        get_conversation(session, company_id, conversation_id)
    if created_by_user_id is not None:
        get_user(session, company_id, created_by_user_id)
    if assigned_to_user_id is not None:
        get_user(session, company_id, assigned_to_user_id)


def create_ticket(
    session: Session, company_id: UUID, payload: TicketCreate
) -> Ticket:
    """Create a ticket for one company."""
    get_company(session, company_id)
    _check_references(
        session,
        company_id,
        conversation_id=payload.conversation_id,
        created_by_user_id=payload.created_by_user_id,
        assigned_to_user_id=payload.assigned_to_user_id,
    )
    ticket = Ticket(company_id=company_id, **payload.model_dump())
    return add_and_commit(session, ticket)


def get_ticket(session: Session, company_id: UUID, ticket_id: UUID) -> Ticket:
    """Return one ticket of this company."""
    return get_scoped(session, Ticket, ticket_id, "Ticket", company_id=company_id)


def list_tickets(
    session: Session,
    company_id: UUID,
    *,
    status: TicketStatus | None = None,
    priority: TicketPriority | None = None,
    assigned_to_user_id: UUID | None = None,
    conversation_id: UUID | None = None,
    limit: int = 100,
    offset: int = 0,
) -> Sequence[Ticket]:
    """List tickets of one company, newest first."""
    limit, offset = pagination(limit, offset)
    statement = (
        select(Ticket)
        .where(Ticket.company_id == company_id)
        .order_by(Ticket.created_at.desc(), Ticket.id)
    )
    if status is not None:
        statement = statement.where(Ticket.status == status)
    if priority is not None:
        statement = statement.where(Ticket.priority == priority)
    if assigned_to_user_id is not None:
        statement = statement.where(
            Ticket.assigned_to_user_id == assigned_to_user_id
        )
    if conversation_id is not None:
        statement = statement.where(Ticket.conversation_id == conversation_id)
    return fetch_all(session, statement.limit(limit).offset(offset))


def count_tickets(
    session: Session,
    company_id: UUID,
    *,
    status: TicketStatus | None = None,
    priority: TicketPriority | None = None,
    assigned_to_user_id: UUID | None = None,
    conversation_id: UUID | None = None,
) -> int:
    """Count tickets of one company that match the filters."""
    statement = select(Ticket).where(Ticket.company_id == company_id)
    if status is not None:
        statement = statement.where(Ticket.status == status)
    if priority is not None:
        statement = statement.where(Ticket.priority == priority)
    if assigned_to_user_id is not None:
        statement = statement.where(
            Ticket.assigned_to_user_id == assigned_to_user_id
        )
    if conversation_id is not None:
        statement = statement.where(Ticket.conversation_id == conversation_id)
    return count_rows(session, statement)


EXPECTED_PRIORITY_ALIASES = (
    "expected_priority",
    "base_priority",
    "current_priority",
    "ticket_priority",
    "classified_priority",
    "from_priority",
    "source_priority",
    "original_priority",
)


def update_ticket(
    session: Session,
    company_id: UUID,
    ticket_id: UUID,
    payload: TicketUpdate,
    *,
    expected_priority: str | None = None,
) -> Ticket:
    """Change a ticket. New references must belong to the same company."""
    ticket = get_ticket(session, company_id, ticket_id)
    values = payload.model_dump(exclude_unset=True)

    resolved_expected = expected_priority
    for alias in EXPECTED_PRIORITY_ALIASES:
        if alias in values:
            alias_value = values.pop(alias)
            if alias_value is not None:
                resolved_expected = alias_value

    # Reject stale AI priority approvals. A repeated approval that sends the
    # priority the ticket already has stays successful (idempotent).
    if (
        "priority" in values
        and resolved_expected is not None
        and values["priority"] != ticket.priority
        and resolved_expected != ticket.priority
    ):
        raise ConflictError(
            "This ticket changed since the AI suggestion was created. "
            "Classify again before approving."
        )

    _check_references(
        session,
        company_id,
        conversation_id=values.get("conversation_id"),
        assigned_to_user_id=values.get("assigned_to_user_id"),
    )
    apply_update(
        ticket,
        values,
        nullable=frozenset({"conversation_id", "assigned_to_user_id"}),
    )
    commit(session)
    session.refresh(ticket)
    return ticket


def delete_ticket(session: Session, company_id: UUID, ticket_id: UUID) -> None:
    """Delete a ticket of this company."""
    delete_and_commit(session, get_ticket(session, company_id, ticket_id))


def classify_ticket(*args, **kwargs):
    """Classify a company ticket without changing status or assignment."""
    from app.services.ticket_classification import classify_ticket as _classify

    return _classify(*args, **kwargs)


def classify_ticket_content(ticket: Ticket):
    """Classify a ticket object's subject and description without writes."""
    from app.services.ticket_classification import classify_ticket_content as _classify

    return _classify(ticket)


def classify_conversation(*args, **kwargs):
    """Classify a company conversation without changing ticket state."""
    from app.services.ticket_classification import classify_conversation as _classify

    return _classify(*args, **kwargs)


def classify_text(*args, **kwargs):
    """Classify text into a ticket category, priority and intent."""
    from app.services.ticket_classification import classify_text as _classify

    return _classify(*args, **kwargs)


def classify_for_company(*args, **kwargs):
    """Classify a ticket, conversation or text inside one company."""
    from app.services.ticket_classification import classify_for_company as _classify

    return _classify(*args, **kwargs)
