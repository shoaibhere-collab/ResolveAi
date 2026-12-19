"""HTTP tests for the Inbox and Conversations endpoints.

Covers listing, pagination, search, status filters, message retrieval, sending
messages, status changes, assignment, validation, role permissions and tenant
isolation.
"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import update

from app.core.security import create_access_token
from app.models import Conversation, Message
from app.schemas.conversation import (
    ConversationCreate,
    ConversationStatus,
    ConversationUpdate,
)
from app.schemas.message import MessageCreate, SenderType
from app.schemas.user import UserCreate, UserUpdate
from app.services import conversation as conversation_service
from app.services import message as message_service
from app.services import user as user_service

CONVERSATIONS_URL = "/api/v1/conversations"


def _headers(user) -> dict[str, str]:
    token, _ = create_access_token(
        user_id=user.id, company_id=user.company_id, role=user.role
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def acme(session, make_company, make_user):
    """Company A with an owner, an agent and a viewer, and their tokens."""
    company = make_company("acme")
    owner = make_user(company, email="owner@acme.test", role="owner")
    agent = make_user(company, email="agent@acme.test", role="agent")
    viewer = make_user(company, email="viewer@acme.test", role="viewer")
    return {
        "company": company,
        "owner": owner,
        "agent": agent,
        "viewer": viewer,
        "owner_headers": _headers(owner),
        "agent_headers": _headers(agent),
        "viewer_headers": _headers(viewer),
    }


@pytest.fixture
def globex(make_company, make_user):
    """A second tenant with its own user, conversation and message."""
    company = make_company("globex")
    user = make_user(company, email="owner@globex.test", role="owner")
    return {"company": company, "user": user, "headers": _headers(user)}


def _make_conversation(session, company, user, title="Login help", status=None):
    return conversation_service.create_conversation(
        session,
        company.id,
        ConversationCreate(
            user_id=user.id,
            title=title,
            **({"status": status} if status else {}),
        ),
    )


def _backdate(session, model, record_id, minutes: int) -> None:
    """Give a row a distinct creation time inside the test transaction."""
    session.execute(
        update(model)
        .where(model.id == record_id)
        .values(created_at=datetime.now(timezone.utc) - timedelta(minutes=minutes))
    )
    session.commit()


def _make_message(session, company, conversation, content, sender=None):
    return message_service.create_message(
        session,
        company.id,
        MessageCreate(
            conversation_id=conversation.id,
            sender_type=SenderType.USER,
            sender_user_id=sender.id if sender else None,
            content=content,
        ),
    )


def test_list_requires_authentication(client) -> None:
    assert client.get(CONVERSATIONS_URL).status_code == 401


def test_list_is_company_scoped(client, session, acme, globex) -> None:
    own = _make_conversation(session, acme["company"], acme["owner"], "Mine")
    _make_conversation(session, globex["company"], globex["user"], "Theirs")

    response = client.get(CONVERSATIONS_URL, headers=acme["owner_headers"])

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert [item["id"] for item in body["items"]] == [str(own.id)]
    assert body["items"][0]["company_id"] == str(acme["company"].id)


def test_list_paginates_and_reports_total(client, session, acme) -> None:
    first = _make_conversation(session, acme["company"], acme["owner"], "First")
    second = _make_conversation(session, acme["company"], acme["owner"], "Second")
    _backdate(session, Conversation, first.id, minutes=2)
    _backdate(session, Conversation, second.id, minutes=1)

    response = client.get(
        CONVERSATIONS_URL,
        params={"limit": 1, "offset": 1},
        headers=acme["owner_headers"],
    )

    assert response.status_code == 200
    body = response.json()
    assert body["limit"] == 1
    assert body["offset"] == 1
    assert body["total"] == 2
    # Newest first with offset 1 skips the newer row.
    assert [item["id"] for item in body["items"]] == [str(first.id)]


def test_list_search_matches_title_case_insensitively(
    client, session, acme
) -> None:
    _make_conversation(session, acme["company"], acme["owner"], "Billing issue")
    match = _make_conversation(
        session, acme["company"], acme["owner"], "Login help"
    )

    response = client.get(
        CONVERSATIONS_URL,
        params={"search": "LOGIN"},
        headers=acme["owner_headers"],
    )

    assert response.status_code == 200
    assert [item["id"] for item in response.json()["items"]] == [str(match.id)]


def test_list_filters_by_status(client, session, acme) -> None:
    open_one = _make_conversation(session, acme["company"], acme["owner"], "Open")
    closed = _make_conversation(session, acme["company"], acme["owner"], "Closed")
    conversation_service.update_conversation(
        session,
        acme["company"].id,
        closed.id,
        ConversationUpdate(status=ConversationStatus.CLOSED),
    )

    response = client.get(
        CONVERSATIONS_URL,
        params={"status": "closed"},
        headers=acme["owner_headers"],
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert [item["id"] for item in body["items"]] == [str(closed.id)]
    assert str(open_one.id) not in [item["id"] for item in body["items"]]


def test_list_filters_by_assignee(client, session, acme) -> None:
    assigned = _make_conversation(session, acme["company"], acme["owner"], "Assigned")
    _make_conversation(session, acme["company"], acme["owner"], "Unassigned")
    conversation_service.update_conversation(
        session,
        acme["company"].id,
        assigned.id,
        ConversationUpdate(assigned_to_user_id=acme["agent"].id),
    )

    response = client.get(
        CONVERSATIONS_URL,
        params={"assigned_to_user_id": str(acme["agent"].id)},
        headers=acme["owner_headers"],
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["assigned_to_user_id"] == str(
        acme["agent"].id
    )


def test_list_rejects_invalid_status_filter(client, acme) -> None:
    response = client.get(
        CONVERSATIONS_URL,
        params={"status": "deleted"},
        headers=acme["owner_headers"],
    )

    assert response.status_code == 422


def test_viewer_can_read_conversation(client, session, acme) -> None:
    conversation = _make_conversation(session, acme["company"], acme["owner"])

    response = client.get(
        f"{CONVERSATIONS_URL}/{conversation.id}",
        headers=acme["viewer_headers"],
    )

    assert response.status_code == 200
    assert response.json()["id"] == str(conversation.id)
    assert response.json()["status"] == "open"
    assert response.json()["assigned_to_user_id"] is None


def test_get_unknown_conversation_returns_404(client, acme) -> None:
    response = client.get(
        f"{CONVERSATIONS_URL}/{uuid4()}", headers=acme["owner_headers"]
    )

    assert response.status_code == 404


def test_cross_tenant_conversation_is_not_visible(
    client, session, acme, globex
) -> None:
    foreign = _make_conversation(session, globex["company"], globex["user"])

    detail = client.get(
        f"{CONVERSATIONS_URL}/{foreign.id}", headers=acme["owner_headers"]
    )
    messages = client.get(
        f"{CONVERSATIONS_URL}/{foreign.id}/messages", headers=acme["owner_headers"]
    )
    patched = client.patch(
        f"{CONVERSATIONS_URL}/{foreign.id}",
        json={"status": "closed"},
        headers=acme["owner_headers"],
    )
    reply = client.post(
        f"{CONVERSATIONS_URL}/{foreign.id}/messages",
        json={"content": "Hijacked"},
        headers=acme["owner_headers"],
    )

    assert detail.status_code == 404
    assert messages.status_code == 404
    assert patched.status_code == 404
    assert reply.status_code == 404


def test_create_conversation(client, session, acme) -> None:
    response = client.post(
        CONVERSATIONS_URL,
        json={"user_id": str(acme["agent"].id), "title": "  New thread  "},
        headers=acme["agent_headers"],
    )

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "New thread"
    assert body["status"] == "open"
    assert body["company_id"] == str(acme["company"].id)
    assert body["user_id"] == str(acme["agent"].id)


def test_create_conversation_rejects_user_of_another_tenant(
    client, acme, globex
) -> None:
    response = client.post(
        CONVERSATIONS_URL,
        json={"user_id": str(globex["user"].id), "title": "Cross tenant"},
        headers=acme["owner_headers"],
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        {"user_id": str(uuid4()), "title": "   "},
        {"user_id": "not-a-uuid", "title": "Valid"},
        {"title": "Missing user"},
    ],
)
def test_create_conversation_validates_input(client, acme, payload) -> None:
    response = client.post(
        CONVERSATIONS_URL, json=payload, headers=acme["owner_headers"]
    )

    assert response.status_code == 422


def test_viewer_cannot_create_conversation(client, acme) -> None:
    response = client.post(
        CONVERSATIONS_URL,
        json={"user_id": str(acme["owner"].id), "title": "Nope"},
        headers=acme["viewer_headers"],
    )

    assert response.status_code == 403


def test_agent_can_change_status(client, session, acme) -> None:
    conversation = _make_conversation(session, acme["company"], acme["owner"])

    response = client.patch(
        f"{CONVERSATIONS_URL}/{conversation.id}",
        json={"status": "pending"},
        headers=acme["agent_headers"],
    )

    assert response.status_code == 200
    assert response.json()["status"] == "pending"


def test_viewer_cannot_change_status(client, session, acme) -> None:
    conversation = _make_conversation(session, acme["company"], acme["owner"])

    response = client.patch(
        f"{CONVERSATIONS_URL}/{conversation.id}",
        json={"status": "closed"},
        headers=acme["viewer_headers"],
    )

    assert response.status_code == 403


def test_invalid_status_is_rejected(client, session, acme) -> None:
    conversation = _make_conversation(session, acme["company"], acme["owner"])

    response = client.patch(
        f"{CONVERSATIONS_URL}/{conversation.id}",
        json={"status": "archived"},
        headers=acme["owner_headers"],
    )

    assert response.status_code == 422


def test_owner_can_assign_and_unassign_agent(client, session, acme) -> None:
    conversation = _make_conversation(session, acme["company"], acme["owner"])

    assigned = client.patch(
        f"{CONVERSATIONS_URL}/{conversation.id}",
        json={"assigned_to_user_id": str(acme["agent"].id)},
        headers=acme["owner_headers"],
    )
    cleared = client.patch(
        f"{CONVERSATIONS_URL}/{conversation.id}",
        json={"assigned_to_user_id": None},
        headers=acme["owner_headers"],
    )

    assert assigned.status_code == 200
    assert assigned.json()["assigned_to_user_id"] == str(acme["agent"].id)
    assert cleared.status_code == 200
    assert cleared.json()["assigned_to_user_id"] is None


def test_agent_cannot_assign_conversation(client, session, acme) -> None:
    conversation = _make_conversation(session, acme["company"], acme["owner"])

    response = client.patch(
        f"{CONVERSATIONS_URL}/{conversation.id}",
        json={"assigned_to_user_id": str(acme["agent"].id)},
        headers=acme["agent_headers"],
    )

    assert response.status_code == 403


def test_cannot_assign_user_of_another_tenant(client, session, acme, globex) -> None:
    conversation = _make_conversation(session, acme["company"], acme["owner"])

    response = client.patch(
        f"{CONVERSATIONS_URL}/{conversation.id}",
        json={"assigned_to_user_id": str(globex["user"].id)},
        headers=acme["owner_headers"],
    )

    assert response.status_code == 404


def test_list_messages_oldest_first_with_pagination(
    client, session, acme
) -> None:
    conversation = _make_conversation(session, acme["company"], acme["owner"])
    first = _make_message(session, acme["company"], conversation, "First message")
    _make_message(session, acme["company"], conversation, "Second message")
    _backdate(session, Message, first.id, minutes=1)

    response = client.get(
        f"{CONVERSATIONS_URL}/{conversation.id}/messages",
        headers=acme["viewer_headers"],
    )
    page = client.get(
        f"{CONVERSATIONS_URL}/{conversation.id}/messages",
        params={"limit": 1, "offset": 1},
        headers=acme["viewer_headers"],
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert [item["content"] for item in body["items"]] == [
        "First message",
        "Second message",
    ]
    assert body["items"][0]["company_id"] == str(acme["company"].id)

    assert page.status_code == 200
    assert page.json()["total"] == 2
    assert page.json()["limit"] == 1
    assert [item["content"] for item in page.json()["items"]] == ["Second message"]


def test_list_messages_for_unknown_conversation_returns_404(
    client, acme
) -> None:
    response = client.get(
        f"{CONVERSATIONS_URL}/{uuid4()}/messages", headers=acme["owner_headers"]
    )

    assert response.status_code == 404


def test_agent_can_send_message(client, session, acme) -> None:
    conversation = _make_conversation(session, acme["company"], acme["owner"])

    response = client.post(
        f"{CONVERSATIONS_URL}/{conversation.id}/messages",
        json={"content": "  We are on it.  "},
        headers=acme["agent_headers"],
    )

    assert response.status_code == 201
    body = response.json()
    assert body["content"] == "We are on it."
    assert body["sender_type"] == "agent"
    assert body["sender_user_id"] == str(acme["agent"].id)
    assert body["conversation_id"] == str(conversation.id)
    assert body["company_id"] == str(acme["company"].id)


def test_sender_fields_cannot_be_spoofed(client, session, acme) -> None:
    conversation = _make_conversation(session, acme["company"], acme["owner"])

    response = client.post(
        f"{CONVERSATIONS_URL}/{conversation.id}/messages",
        json={
            "content": "Fake customer",
            "sender_type": "user",
            "sender_user_id": str(acme["owner"].id),
        },
        headers=acme["agent_headers"],
    )

    assert response.status_code == 201
    assert response.json()["sender_type"] == "agent"
    assert response.json()["sender_user_id"] == str(acme["agent"].id)


@pytest.mark.parametrize("content", ["", "   ", None])
def test_send_message_validates_content(client, session, acme, content) -> None:
    conversation = _make_conversation(session, acme["company"], acme["owner"])

    response = client.post(
        f"{CONVERSATIONS_URL}/{conversation.id}/messages",
        json={"content": content},
        headers=acme["owner_headers"],
    )

    assert response.status_code == 422


def test_viewer_cannot_send_message(client, session, acme) -> None:
    conversation = _make_conversation(session, acme["company"], acme["owner"])

    response = client.post(
        f"{CONVERSATIONS_URL}/{conversation.id}/messages",
        json={"content": "Should fail"},
        headers=acme["viewer_headers"],
    )

    assert response.status_code == 403


def test_message_isolation_between_tenants(client, session, acme, globex) -> None:
    foreign = _make_conversation(session, globex["company"], globex["user"])
    _make_message(session, globex["company"], foreign, "Private")

    response = client.get(
        f"{CONVERSATIONS_URL}/{foreign.id}/messages",
        headers=globex["headers"],
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["content"] == "Private"


def _messages_page(client, conversation_id, headers, **params):
    return client.get(
        f"{CONVERSATIONS_URL}/{conversation_id}/messages",
        params=params,
        headers=headers,
    )


def test_message_pagination_is_deterministic_with_tied_timestamps(
    client, session, acme
) -> None:
    conversation = _make_conversation(session, acme["company"], acme["owner"])
    for index in range(5):
        _make_message(
            session, acme["company"], conversation, f"Message {index}"
        )
    tied = datetime.now(timezone.utc) - timedelta(minutes=5)
    session.execute(
        update(Message)
        .where(Message.conversation_id == conversation.id)
        .values(created_at=tied)
    )
    session.commit()

    pages = [
        _messages_page(
            client,
            conversation.id,
            acme["owner_headers"],
            limit=2,
            offset=offset,
        ).json()["items"]
        for offset in (0, 2, 4)
    ]
    ids = [item["id"] for page in pages for item in page]

    assert len(ids) == 5
    assert len(set(ids)) == 5
    assert pages[2] and len(pages[2]) == 1

    # The same request must return the same order, every time.
    repeated = _messages_page(
        client, conversation.id, acme["owner_headers"], limit=2, offset=0
    ).json()["items"]
    assert [item["id"] for item in repeated] == [item["id"] for item in pages[0]]


def test_new_message_does_not_shift_later_pages(client, session, acme) -> None:
    conversation = _make_conversation(session, acme["company"], acme["owner"])
    created = [
        _make_message(
            session, acme["company"], conversation, f"Message {index}"
        )
        for index in range(4)
    ]
    for index, message in enumerate(created):
        _backdate(session, Message, message.id, minutes=10 - index * 2)

    first_page = _messages_page(
        client, conversation.id, acme["owner_headers"], limit=2, offset=0
    ).json()

    # A reply arrives while the client is between pages.
    added = client.post(
        f"{CONVERSATIONS_URL}/{conversation.id}/messages",
        json={"content": "New message"},
        headers=acme["agent_headers"],
    )
    assert added.status_code == 201

    second_page = _messages_page(
        client, conversation.id, acme["owner_headers"], limit=2, offset=2
    ).json()
    third_page = _messages_page(
        client, conversation.id, acme["owner_headers"], limit=2, offset=4
    ).json()

    first_ids = [item["id"] for item in first_page["items"]]
    second_ids = [item["id"] for item in second_page["items"]]
    third_ids = [item["id"] for item in third_page["items"]]

    # The new message is appended, so earlier pages keep the same rows.
    assert first_ids == [str(created[0].id), str(created[1].id)]
    assert second_ids == [str(created[2].id), str(created[3].id)]
    assert third_ids == [added.json()["id"]]
    assert not set(first_ids) & set(second_ids)
    assert not set(first_ids) & set(third_ids)
    assert not set(second_ids) & set(third_ids)
    assert second_page["total"] == 5


def test_message_pagination_handles_edges(client, session, acme) -> None:
    conversation = _make_conversation(session, acme["company"], acme["owner"])
    for index in range(3):
        _make_message(session, acme["company"], conversation, f"Message {index}")

    last_partial = _messages_page(
        client, conversation.id, acme["owner_headers"], limit=2, offset=2
    ).json()
    past_end = _messages_page(
        client, conversation.id, acme["owner_headers"], limit=2, offset=3
    ).json()

    assert last_partial["total"] == 3
    assert len(last_partial["items"]) == 1
    assert past_end["total"] == 3
    assert past_end["items"] == []


@pytest.mark.parametrize(
    "params",
    [{"limit": 0}, {"limit": -1}, {"limit": 501}, {"offset": -1}],
)
def test_message_pagination_rejects_invalid_params(
    client, session, acme, params
) -> None:
    conversation = _make_conversation(session, acme["company"], acme["owner"])

    response = _messages_page(
        client, conversation.id, acme["owner_headers"], **params
    )

    assert response.status_code == 422


def test_cannot_assign_viewer(client, session, acme) -> None:
    conversation = _make_conversation(session, acme["company"], acme["owner"])

    response = client.patch(
        f"{CONVERSATIONS_URL}/{conversation.id}",
        json={"assigned_to_user_id": str(acme["viewer"].id)},
        headers=acme["owner_headers"],
    )

    assert response.status_code == 422
    assert "assigned" in response.json()["detail"]

    unchanged = client.get(
        f"{CONVERSATIONS_URL}/{conversation.id}",
        headers=acme["owner_headers"],
    )
    assert unchanged.json()["assigned_to_user_id"] is None


@pytest.mark.parametrize("role", ["agent", "owner"])
def test_cannot_assign_inactive_user(client, session, acme, role) -> None:
    # An inactive caller cannot authenticate, so an active admin sends it.
    actor = user_service.create_user(
        session,
        acme["company"].id,
        UserCreate(
            email="actor@acme.test",
            full_name="Active Admin",
            hashed_password="hashed",
            role="admin",
        ),
    )
    conversation = _make_conversation(session, acme["company"], acme["owner"])
    target = acme["agent"] if role == "agent" else acme["owner"]
    user_service.update_user(
        session,
        acme["company"].id,
        target.id,
        UserUpdate(is_active=False),
    )

    response = client.patch(
        f"{CONVERSATIONS_URL}/{conversation.id}",
        json={"assigned_to_user_id": str(target.id)},
        headers=_headers(actor),
    )

    assert response.status_code == 422
    assert "inactive" in response.json()["detail"]


def test_owner_can_assign_active_admin(client, session, acme) -> None:
    admin = user_service.create_user(
        session,
        acme["company"].id,
        UserCreate(
            email="admin@acme.test",
            full_name="Admin User",
            hashed_password="hashed",
            role="admin",
        ),
    )
    conversation = _make_conversation(session, acme["company"], acme["owner"])

    response = client.patch(
        f"{CONVERSATIONS_URL}/{conversation.id}",
        json={"assigned_to_user_id": str(admin.id)},
        headers=acme["owner_headers"],
    )

    assert response.status_code == 200
    assert response.json()["assigned_to_user_id"] == str(admin.id)
