"""Tests for AI-assisted ticket classification."""

import pytest

from app.models import Ticket
from app.schemas.conversation import ConversationCreate
from app.schemas.message import MessageCreate, SenderType
from app.schemas.ticket import TicketCreate, TicketPriority, TicketStatus
from app.services import conversation as conversation_service
from app.services import message as message_service
from app.services import ticket as ticket_service
from app.services import ticket_classification as classifier
from app.services.errors import NotFoundError


def _make_ticket(session, company, user, **kwargs):
    payload = {
        "subject": "Customer request",
        "description": "Please check this request.",
    }
    payload.update(kwargs)
    return ticket_service.create_ticket(
        session, company.id, TicketCreate(**payload)
    )


def test_classifies_english_refund_with_priority_and_reasoning() -> None:
    result = classifier.classify_text(
        "Our card was charged twice for INV-20418. Please refund the duplicate charge."
    )

    assert result.category == "refund"
    assert result.intent == "refund"
    assert result.priority in {"high", "urgent"}
    assert result.confidence >= classifier.CONFIDENCE_THRESHOLD
    assert result.needs_human_review is False
    assert result.assigned_to_user_id is None
    assert "refund" in result.reasoning.lower()
    assert result.language == "en"
    assert result.language_variant == "english"


def test_classifies_urgent_technical_issue() -> None:
    result = classifier.classify_text(
        "Urgent: production email is down and customers cannot access the inbox."
    )

    assert result.category in {"technical_issue", "account_access"}
    assert result.priority == "urgent"
    assert result.confidence >= classifier.CONFIDENCE_THRESHOLD


def test_classifies_urdu_script_input() -> None:
    result = classifier.classify_text("مجھے ریفنڈ چاہیے")

    assert result.category == "refund"
    assert result.intent == "refund"
    assert result.language == "ur"
    assert result.language_variant == "urdu"
    assert result.confidence >= classifier.CONFIDENCE_THRESHOLD


def test_classifies_roman_urdu_input() -> None:
    result = classifier.classify_text("Mujhe paisa wapas chahiye, refund do please")

    assert result.category == "refund"
    assert result.language == "ur"
    assert result.language_variant == "roman_urdu"
    assert result.confidence >= classifier.CONFIDENCE_THRESHOLD


def test_low_confidence_fallback_is_unassigned_for_review() -> None:
    result = classifier.classify_text("maybe something")

    assert result.category == "general_inquiry"
    assert result.intent == "general_inquiry"
    assert result.confidence < classifier.CONFIDENCE_THRESHOLD
    assert result.needs_human_review is True
    assert result.requires_human_review is True
    assert result.assigned_to_user_id is None
    assert "review" in result.reasoning.lower()


def test_empty_text_is_low_confidence_and_unassigned() -> None:
    result = classifier.classify_text("   ")

    assert result.needs_human_review is True
    assert result.assigned_to_user_id is None
    assert result.confidence < classifier.CONFIDENCE_THRESHOLD


def test_classify_ticket_does_not_change_status_priority_or_assignee(
    session, make_company, make_user
) -> None:
    company = make_company("acme")
    agent = make_user(company, email="agent@acme.test", role="agent")
    ticket = _make_ticket(
        session,
        company,
        agent,
        subject="Refund for duplicate charge",
        description="The customer was charged twice and wants a refund.",
        status=TicketStatus.PENDING,
        priority=TicketPriority.NORMAL,
        assigned_to_user_id=agent.id,
    )
    before = (
        ticket.status,
        ticket.priority,
        ticket.assigned_to_user_id,
    )

    result = classifier.classify_ticket(session, company.id, ticket.id)
    session.refresh(ticket)

    assert result.ticket_id == ticket.id
    assert result.category == "refund"
    assert result.assigned_to_user_id is None
    assert (
        ticket.status,
        ticket.priority,
        ticket.assigned_to_user_id,
    ) == before


def test_classify_ticket_uses_linked_conversation_messages(
    session, make_company, make_user
) -> None:
    company = make_company("acme")
    customer = make_user(company, email="customer@acme.test", role="viewer")
    conversation = conversation_service.create_conversation(
        session,
        company.id,
        ConversationCreate(user_id=customer.id, title="Help"),
    )
    message_service.create_message(
        session,
        company.id,
        MessageCreate(
            conversation_id=conversation.id,
            sender_type=SenderType.USER,
            sender_user_id=customer.id,
            content="Mujhe refund chahiye, paisa wapas karo",
        ),
    )
    ticket = _make_ticket(
        session,
        company,
        customer,
        subject="Customer request",
        description="See conversation.",
        conversation_id=conversation.id,
    )

    result = classifier.classify_ticket(session, company.id, ticket.id)

    assert result.category == "refund"
    assert result.conversation_id == conversation.id
    assert result.language_variant == "roman_urdu"


def test_classify_ticket_object_content_without_writes(session, make_company) -> None:
    company = make_company("acme")
    ticket = _make_ticket(
        session,
        company,
        None,
        subject="Cannot log in",
        description="Password reset code never arrives.",
    )

    result = classifier.classify_ticket_content(ticket)

    assert result.category == "account_access"
    assert result.intent == "account_access"
    assert result.assigned_to_user_id is None
    assert ticket.status == "open"
    assert ticket.assigned_to_user_id is None


def test_classify_conversation_is_company_scoped(
    session, make_company, make_user
) -> None:
    company = make_company("acme")
    customer = make_user(company, email="customer@acme.test", role="viewer")
    conversation = conversation_service.create_conversation(
        session,
        company.id,
        ConversationCreate(user_id=customer.id, title="Refund request"),
    )
    message_service.create_message(
        session,
        company.id,
        MessageCreate(
            conversation_id=conversation.id,
            sender_type=SenderType.USER,
            sender_user_id=customer.id,
            content="I want my money back for this order",
        ),
    )

    result = classifier.classify_conversation(
        session, company.id, conversation.id
    )

    assert result.category == "refund"
    assert result.conversation_id == conversation.id


def test_cross_tenant_ticket_classification_is_denied(
    session, make_company, make_user
) -> None:
    acme = make_company("acme")
    globex = make_company("globex")
    owner = make_user(acme, email="owner@acme.test", role="owner")
    ticket = _make_ticket(
        session,
        acme,
        owner,
        subject="Refund needed",
        description="Please refund the duplicate charge.",
    )

    with pytest.raises(NotFoundError):
        classifier.classify_ticket(session, globex.id, ticket.id)


def test_cross_tenant_conversation_classification_is_denied(
    session, make_company, make_user
) -> None:
    acme = make_company("acme")
    globex = make_company("globex")
    customer = make_user(acme, email="customer@acme.test", role="viewer")
    conversation = conversation_service.create_conversation(
        session,
        acme.id,
        ConversationCreate(user_id=customer.id, title="Refund"),
    )

    with pytest.raises(NotFoundError):
        classifier.classify_conversation(session, globex.id, conversation.id)


def test_classify_for_company_supports_ticket_conversation_and_text(
    session, make_company, make_user
) -> None:
    company = make_company("acme")
    customer = make_user(company, email="customer@acme.test", role="viewer")
    ticket = _make_ticket(
        session,
        company,
        customer,
        subject="Refund",
        description="Duplicate charge on the invoice.",
    )
    conversation = conversation_service.create_conversation(
        session,
        company.id,
        ConversationCreate(user_id=customer.id, title="Billing question"),
    )

    by_ticket = classifier.classify_for_company(
        session, company.id, ticket_id=ticket.id
    )
    by_conversation = classifier.classify_for_company(
        session,
        company.id,
        conversation_id=conversation.id,
        text="I was charged twice, please refund",
    )
    by_text = classifier.classify_for_company(
        session, company.id, text="Cancel my subscription"
    )

    assert by_ticket.category == "refund"
    assert by_conversation.category == "refund"
    assert by_text.category == "cancellation"
