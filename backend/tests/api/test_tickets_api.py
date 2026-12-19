"""HTTP tests for the read-only ticket classification endpoint."""

from uuid import uuid4

from app.core.security import create_access_token
from app.models import Ticket
from app.schemas.ticket import TicketCreate, TicketPriority, TicketStatus
from app.services import ticket as ticket_service

TICKETS_URL = "/api/v1/tickets"


def _headers(user) -> dict[str, str]:
    token, _ = create_access_token(
        user_id=user.id, company_id=user.company_id, role=user.role
    )
    return {"Authorization": f"Bearer {token}"}


def _make_ticket(session, company, user, **kwargs):
    payload = {
        "subject": "Customer request",
        "description": "Please check this request.",
    }
    payload.update(kwargs)
    return ticket_service.create_ticket(
        session, company.id, TicketCreate(**payload)
    )


def test_classify_requires_authentication(client, session, make_company) -> None:
    company = make_company("acme")
    ticket = _make_ticket(session, company, None)

    response = client.post(f"{TICKETS_URL}/{ticket.id}/classify")

    assert response.status_code == 401


def test_classify_rejects_invalid_token(client, session, make_company) -> None:
    company = make_company("acme")
    ticket = _make_ticket(session, company, None)

    response = client.get(
        f"{TICKETS_URL}/{ticket.id}/classify",
        headers={"Authorization": "Bearer not-a-valid-token"},
    )

    assert response.status_code == 401


def test_classify_returns_expected_structure_for_english(
    client, session, make_company, make_user
) -> None:
    company = make_company("acme")
    owner = make_user(company, email="owner@acme.test", role="owner")
    ticket = _make_ticket(
        session,
        company,
        owner,
        subject="Refund for duplicate charge",
        description="The customer was charged twice and wants a refund.",
    )

    response = client.post(
        f"{TICKETS_URL}/{ticket.id}/classify",
        headers=_headers(owner),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["ticket_id"] == str(ticket.id)
    assert body["category"] == "refund"
    assert body["intent"] == "refund"
    assert body["priority"] in {"high", "urgent"}
    assert body["suggested_priority"] == body["priority"]
    assert body["language"] == "en"
    assert body["language_variant"] == "english"
    assert 0.0 <= body["confidence"] <= 1.0
    assert body["confidence"] >= 0.55
    assert isinstance(body["reasoning"], str) and body["reasoning"]
    assert body["needs_human_review"] is False
    assert body["requires_human_review"] is False
    assert body["human_review_required"] is False
    assert body["assigned_to_user_id"] is None


def test_classify_supports_viewer_read_access(
    client, session, make_company, make_user
) -> None:
    company = make_company("acme")
    viewer = make_user(company, email="viewer@acme.test", role="viewer")
    ticket = _make_ticket(
        session,
        company,
        viewer,
        subject="Cannot log in",
        description="The password reset code never arrives.",
    )

    response = client.get(
        f"{TICKETS_URL}/{ticket.id}/classify",
        headers=_headers(viewer),
    )

    assert response.status_code == 200
    assert response.json()["category"] == "account_access"


def test_classify_multilingual_urdu_and_roman_urdu(
    client, session, make_company, make_user
) -> None:
    company = make_company("acme")
    owner = make_user(company, email="owner@acme.test", role="owner")
    urdu = _make_ticket(
        session,
        company,
        owner,
        subject="مدد",
        description="مجھے ریفنڈ چاہیے",
    )
    roman = _make_ticket(
        session,
        company,
        owner,
        subject="Help",
        description="Mujhe paisa wapas chahiye, refund do",
    )

    urdu_body = client.post(
        f"{TICKETS_URL}/{urdu.id}/classify", headers=_headers(owner)
    ).json()
    roman_body = client.post(
        f"{TICKETS_URL}/{roman.id}/classify", headers=_headers(owner)
    ).json()

    assert urdu_body["category"] == "refund"
    assert urdu_body["language"] == "ur"
    assert urdu_body["language_variant"] == "urdu"
    assert roman_body["category"] == "refund"
    assert roman_body["language"] == "ur"
    assert roman_body["language_variant"] == "roman_urdu"


def test_low_confidence_result_requires_human_review_and_stays_unassigned(
    client, session, make_company, make_user
) -> None:
    company = make_company("acme")
    owner = make_user(company, email="owner@acme.test", role="owner")
    ticket = _make_ticket(
        session,
        company,
        owner,
        subject="maybe something",
        description="not sure",
    )

    response = client.post(
        f"{TICKETS_URL}/{ticket.id}/classify",
        headers=_headers(owner),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["category"] == "general_inquiry"
    assert body["confidence"] < 0.55
    assert body["needs_human_review"] is True
    assert body["requires_human_review"] is True
    assert body["human_review_required"] is True
    assert body["assigned_to_user_id"] is None


def test_classify_does_not_mutate_ticket_or_persist_result(
    client, session, make_company, make_user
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
        ticket.subject,
        ticket.description,
        ticket.status,
        ticket.priority,
        ticket.assigned_to_user_id,
    )

    response = client.post(
        f"{TICKETS_URL}/{ticket.id}/classify",
        headers=_headers(agent),
    )

    assert response.status_code == 200
    session.expire_all()
    stored = session.get(Ticket, ticket.id)
    assert stored is not None
    assert (
        stored.subject,
        stored.description,
        stored.status,
        stored.priority,
        stored.assigned_to_user_id,
    ) == before
    assert stored.status == "pending"
    assert stored.priority == "normal"
    assert stored.assigned_to_user_id == agent.id


def test_cross_tenant_ticket_returns_not_found(
    client, session, make_company, make_user
) -> None:
    acme = make_company("acme")
    globex = make_company("globex")
    owner = make_user(acme, email="owner@acme.test", role="owner")
    ticket = _make_ticket(
        session,
        acme,
        owner,
        subject="Refund",
        description="Please refund the duplicate charge.",
    )

    response = client.post(
        f"{TICKETS_URL}/{ticket.id}/classify",
        headers=_headers(owner),
    )
    assert response.status_code == 200

    globex_owner = make_user(globex, email="owner@globex.test", role="owner")
    foreign = client.post(
        f"{TICKETS_URL}/{ticket.id}/classify",
        headers=_headers(globex_owner),
    )

    assert foreign.status_code == 404


def test_missing_ticket_returns_not_found(client, make_company, make_user) -> None:
    company = make_company("acme")
    owner = make_user(company, email="owner@acme.test", role="owner")

    response = client.get(
        f"{TICKETS_URL}/{uuid4()}/classify",
        headers=_headers(owner),
    )

    assert response.status_code == 404


def test_invalid_ticket_id_returns_validation_error(
    client, make_company, make_user
) -> None:
    company = make_company("acme")
    owner = make_user(company, email="owner@acme.test", role="owner")

    response = client.post(
        f"{TICKETS_URL}/not-a-uuid/classify",
        headers=_headers(owner),
    )

    assert response.status_code == 422
