"""HTTP tests for stale AI ticket priority approval handling."""

from app.core.security import create_access_token
from app.schemas.ticket import TicketCreate, TicketPriority, TicketStatus
from app.services import ticket as ticket_service


def _headers(user):
    token, _ = create_access_token(user_id=user.id, company_id=user.company_id, role=user.role)
    return {"Authorization": f"Bearer {token}"}


def _make_ticket(session, company, **kwargs):
    payload = {"subject": "Approval test", "description": "Please check this request."}
    payload.update(kwargs)
    return ticket_service.create_ticket(session, company.id, TicketCreate(**payload))


def test_valid_priority_approval_updates_only_priority(client, session, make_company, make_user):
    company = make_company("acme")
    owner = make_user(company, email="owner@acme.test", role="owner")
    ticket = _make_ticket(session, company, priority=TicketPriority.URGENT, status=TicketStatus.PENDING)

    response = client.patch(
        f"/api/v1/tickets/{ticket.id}",
        headers=_headers(owner),
        json={"priority": "normal", "expected_priority": "urgent"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["priority"] == "normal"
    assert body["status"] == "pending"
    assert body["subject"] == "Approval test"
    assert body["description"] == "Please check this request."


def test_stale_priority_approval_returns_conflict(client, session, make_company, make_user):
    company = make_company("acme")
    owner = make_user(company, email="owner@acme.test", role="owner")
    ticket = _make_ticket(session, company, priority=TicketPriority.URGENT)

    # Simulate a ticket change after the AI suggestion was created.
    client.patch(
        f"/api/v1/tickets/{ticket.id}",
        headers=_headers(owner),
        json={"priority": "high"},
    )

    response = client.patch(
        f"/api/v1/tickets/{ticket.id}",
        headers=_headers(owner),
        json={"priority": "normal", "expected_priority": "urgent"},
    )

    assert response.status_code == 409
    assert "classify again" in response.json()["detail"].lower()


def test_repeated_priority_approval_is_idempotent(client, session, make_company, make_user):
    company = make_company("acme")
    owner = make_user(company, email="owner@acme.test", role="owner")
    ticket = _make_ticket(session, company, priority=TicketPriority.URGENT)

    first = client.patch(
        f"/api/v1/tickets/{ticket.id}",
        headers=_headers(owner),
        json={"priority": "normal", "expected_priority": "urgent"},
    )
    assert first.status_code == 200

    second = client.patch(
        f"/api/v1/tickets/{ticket.id}",
        headers=_headers(owner),
        json={"priority": "normal", "expected_priority": "urgent"},
    )
    assert second.status_code == 200
    assert second.json()["priority"] == "normal"


def test_unauthorized_viewer_cannot_approve_priority(client, session, make_company, make_user):
    company = make_company("acme")
    owner = make_user(company, email="owner@acme.test", role="owner")
    viewer = make_user(company, email="viewer@acme.test", role="viewer")
    ticket = _make_ticket(session, company, priority=TicketPriority.URGENT)

    response = client.patch(
        f"/api/v1/tickets/{ticket.id}",
        headers=_headers(viewer),
        json={"priority": "normal", "expected_priority": "urgent"},
    )

    assert response.status_code == 403
