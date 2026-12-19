"""Ticket service tests, including tenant isolation."""

import uuid

import pytest

from app.schemas.conversation import ConversationCreate
from app.schemas.ticket import (
    TicketCreate,
    TicketPriority,
    TicketStatus,
    TicketUpdate,
)
from app.services import conversation as conversation_service
from app.services import ticket as service
from app.services.errors import NotFoundError


def test_create_and_get_ticket(session, make_company, make_user) -> None:
    company = make_company()
    user = make_user(company)
    conversation = conversation_service.create_conversation(
        session, company.id, ConversationCreate(user_id=user.id, title="Refund")
    )

    ticket = service.create_ticket(
        session,
        company.id,
        TicketCreate(
            conversation_id=conversation.id,
            created_by_user_id=user.id,
            assigned_to_user_id=user.id,
            subject="  Refund missing  ",
            description="Customer waited two weeks.",
        ),
    )

    assert ticket.company_id == company.id
    assert ticket.subject == "Refund missing"
    assert ticket.status == "open"
    assert ticket.priority == "normal"
    assert service.get_ticket(session, company.id, ticket.id) is ticket


def test_list_tickets_filters(session, make_company, make_user) -> None:
    company = make_company()
    user = make_user(company)
    urgent = service.create_ticket(
        session,
        company.id,
        TicketCreate(
            subject="Urgent",
            description="Text",
            priority=TicketPriority.URGENT,
            assigned_to_user_id=user.id,
        ),
    )
    service.create_ticket(
        session,
        company.id,
        TicketCreate(subject="Low", description="Text", priority=TicketPriority.LOW),
    )

    tickets = service.list_tickets(
        session, company.id, priority=TicketPriority.URGENT
    )
    assigned = service.list_tickets(
        session, company.id, assigned_to_user_id=user.id
    )

    assert [ticket.id for ticket in tickets] == [urgent.id]
    assert [ticket.id for ticket in assigned] == [urgent.id]


def test_update_and_delete_ticket(session, make_company, make_user) -> None:
    company = make_company()
    user = make_user(company)
    ticket = service.create_ticket(
        session,
        company.id,
        TicketCreate(subject="Subject", description="Body"),
    )

    updated = service.update_ticket(
        session,
        company.id,
        ticket.id,
        TicketUpdate(
            status=TicketStatus.RESOLVED,
            priority=TicketPriority.HIGH,
            assigned_to_user_id=user.id,
        ),
    )

    assert updated.status == "resolved"
    assert updated.priority == "high"
    assert updated.assigned_to_user_id == user.id

    unassigned = service.update_ticket(
        session, company.id, ticket.id, TicketUpdate(assigned_to_user_id=None)
    )
    assert unassigned.assigned_to_user_id is None

    service.delete_ticket(session, company.id, ticket.id)

    with pytest.raises(NotFoundError):
        service.get_ticket(session, company.id, ticket.id)


def test_ticket_cannot_link_records_from_another_company(
    session, make_company, make_user
) -> None:
    company_a = make_company("acme")
    company_b = make_company("globex")
    user_b = make_user(company_b, email="b@globex.test")
    conversation_b = conversation_service.create_conversation(
        session, company_b.id, ConversationCreate(user_id=user_b.id, title="B")
    )

    with pytest.raises(NotFoundError):
        service.create_ticket(
            session,
            company_a.id,
            TicketCreate(
                conversation_id=conversation_b.id,
                subject="Cross tenant",
                description="Text",
            ),
        )

    with pytest.raises(NotFoundError):
        service.create_ticket(
            session,
            company_a.id,
            TicketCreate(
                subject="Cross tenant",
                description="Text",
                assigned_to_user_id=user_b.id,
            ),
        )

    ticket_a = service.create_ticket(
        session, company_a.id, TicketCreate(subject="A", description="Text")
    )

    with pytest.raises(NotFoundError):
        service.update_ticket(
            session,
            company_a.id,
            ticket_a.id,
            TicketUpdate(assigned_to_user_id=user_b.id),
        )

    with pytest.raises(NotFoundError):
        service.update_ticket(
            session,
            company_a.id,
            ticket_a.id,
            TicketUpdate(conversation_id=conversation_b.id),
        )


def test_cross_tenant_access_is_denied(session, make_company) -> None:
    company_a = make_company("acme")
    company_b = make_company("globex")
    ticket_b = service.create_ticket(
        session, company_b.id, TicketCreate(subject="B", description="Text")
    )

    with pytest.raises(NotFoundError):
        service.get_ticket(session, company_a.id, ticket_b.id)

    with pytest.raises(NotFoundError):
        service.update_ticket(
            session,
            company_a.id,
            ticket_b.id,
            TicketUpdate(status=TicketStatus.CLOSED),
        )

    with pytest.raises(NotFoundError):
        service.delete_ticket(session, company_a.id, ticket_b.id)

    assert service.list_tickets(session, company_a.id) == []


def test_missing_ticket_raises(session, make_company) -> None:
    company = make_company()

    with pytest.raises(NotFoundError):
        service.get_ticket(session, company.id, uuid.uuid4())
