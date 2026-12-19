from uuid import uuid4

import pytest
from sqlalchemy import select

from app.core.security import create_access_token
from app.models import Message
from app.schemas.conversation import ConversationCreate
from app.schemas.message import MessageCreate, SenderType
from app.services import conversation as conversation_service
from app.services import message as message_service

CONVERSATIONS_URL = "/api/v1/conversations"


def _headers(user):
    token, _ = create_access_token(user_id=user.id, company_id=user.company_id, role=user.role)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def acme(session, make_company, make_user):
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
    company = make_company("globex")
    user = make_user(company, email="owner@globex.test", role="owner")
    return {"company": company, "user": user, "headers": _headers(user)}


def _make_conversation(session, company, user):
    return conversation_service.create_conversation(
        session, company.id, ConversationCreate(title="Help", user_id=user.id)
    )


def _fake_context(company, conversation, retrieved=None, query="refund please"):
    class FakeIntent:
        intent = "refund"
        confidence = 0.9

    class FakeChunk:
        id = "chunk-1"
        document_id = "doc-1"
        content = "Refunds within 30 days."

    class FakeDoc:
        id = "doc-1"
        title = "Refund policy"

    class FakeResult:
        chunk = FakeChunk()
        document = FakeDoc()
        score = 0.9

    ctx = type("Ctx", (), {})()
    ctx.company_id = company.id
    ctx.conversation_id = conversation.id
    ctx.conversation = conversation
    ctx.query = query
    ctx.intent = FakeIntent()
    ctx.language = "en"
    ctx.recent_messages = []
    ctx.retrieved_chunks = [FakeResult()] if retrieved is None else retrieved
    ctx.history_text = ""
    return ctx


def test_ai_reply_requires_auth(client):
    response = client.post(f"{CONVERSATIONS_URL}/{uuid4()}/ai-reply")
    assert response.status_code == 401


def test_ai_reply_viewer_forbidden(client, session, acme):
    conversation = _make_conversation(session, acme["company"], acme["owner"])
    response = client.post(
        f"{CONVERSATIONS_URL}/{conversation.id}/ai-reply",
        headers=acme["viewer_headers"],
    )
    assert response.status_code == 403


def test_ai_reply_cross_tenant_404(client, session, acme, globex):
    foreign = _make_conversation(session, globex["company"], globex["user"])
    response = client.post(
        f"{CONVERSATIONS_URL}/{foreign.id}/ai-reply",
        headers=acme["owner_headers"],
    )
    assert response.status_code == 404


def test_ai_reply_grounded(client, session, acme, monkeypatch):
    conversation = _make_conversation(session, acme["company"], acme["owner"])
    message_service.create_message(
        session,
        acme["company"].id,
        MessageCreate(conversation_id=conversation.id, sender_type="user", content="refund"),
    )
    ctx = _fake_context(acme["company"], conversation)
    monkeypatch.setattr(
        "app.services.conversation_context.build_conversation_context",
        lambda *a, **k: ctx,
    )
    monkeypatch.setattr(
        "app.services.response_generation._call_provider",
        lambda prompt: "Refunds are available within 30 days.",
    )

    before = session.scalar(select(Message).where(Message.conversation_id == conversation.id).__class__ and __import__("sqlalchemy").func.count() or 0) if False else None
    count_before = len(session.scalars(select(Message).where(Message.conversation_id == conversation.id)).all())

    response = client.post(
        f"{CONVERSATIONS_URL}/{conversation.id}/ai-reply",
        headers=acme["agent_headers"],
    )
    assert response.status_code == 200
    body = response.json()
    assert body["suggested_reply"] == "Refunds are available within 30 days."
    assert body["answer"] == body["suggested_reply"]
    assert body["sources"] and body["sources"][0]["title"] == "Refund policy"
    assert body["intent"] == "refund"
    assert body["confidence"] == 0.9
    assert body["handoff_recommended"] is False

    count_after = len(session.scalars(select(Message).where(Message.conversation_id == conversation.id)).all())
    assert count_after == count_before


def test_ai_reply_fallback(client, session, acme, monkeypatch):
    conversation = _make_conversation(session, acme["company"], acme["owner"])
    ctx = _fake_context(acme["company"], conversation, retrieved=[])
    monkeypatch.setattr(
        "app.services.conversation_context.build_conversation_context",
        lambda *a, **k: ctx,
    )

    response = client.post(
        f"{CONVERSATIONS_URL}/{conversation.id}/ai-reply",
        headers=acme["agent_headers"],
    )
    assert response.status_code == 200
    body = response.json()
    assert body["handoff_recommended"] is True
    assert "knowledge base" in body["suggested_reply"].lower() or "human agent" in body["suggested_reply"].lower()


def test_ai_reply_provider_error(client, session, acme, monkeypatch):
    conversation = _make_conversation(session, acme["company"], acme["owner"])
    ctx = _fake_context(acme["company"], conversation)
    monkeypatch.setattr(
        "app.services.conversation_context.build_conversation_context",
        lambda *a, **k: ctx,
    )

    def boom(prompt):
        raise RuntimeError("provider down")

    monkeypatch.setattr("app.services.response_generation._call_provider", boom)

    response = client.post(
        f"{CONVERSATIONS_URL}/{conversation.id}/ai-reply",
        headers=acme["agent_headers"],
    )
    assert response.status_code == 200
    body = response.json()
    assert body["handoff_recommended"] is True
    assert "provider down" in (body["metadata"].get("error") or "")


def test_ai_reply_alias_paths(client, session, acme, monkeypatch):
    conversation = _make_conversation(session, acme["company"], acme["owner"])
    ctx = _fake_context(acme["company"], conversation)
    monkeypatch.setattr(
        "app.services.conversation_context.build_conversation_context",
        lambda *a, **k: ctx,
    )
    monkeypatch.setattr(
        "app.services.response_generation._call_provider",
        lambda prompt: "ok",
    )
    for path in ("suggest-reply", "ai-suggestion", "generate-reply"):
        response = client.post(
            f"{CONVERSATIONS_URL}/{conversation.id}/{path}",
            headers=acme["agent_headers"],
        )
        assert response.status_code == 200, path
        assert response.json()["suggested_reply"] == "ok"
