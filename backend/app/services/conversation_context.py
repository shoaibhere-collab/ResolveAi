"""Conversation context engine.

Builds a tenant-scoped context object from recent messages, intent detection,
and semantic search. It does not generate a response.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Conversation, Message
from app.services import intent_detection as intent_service
from app.services import knowledge_search
from app.services.conversation import get_conversation
from app.services.message import list_messages


@dataclass
class ConversationContext:
    company_id: UUID
    conversation_id: UUID | None
    conversation: Conversation | None
    query: str
    intent: Any
    language: str
    recent_messages: list[Message] = field(default_factory=list)
    retrieved_chunks: list[Any] = field(default_factory=list)
    history_text: str = ""

    @property
    def messages(self) -> list[Message]:
        return self.recent_messages

    @property
    def chunks(self) -> list[Any]:
        return self.retrieved_chunks

    def __getitem__(self, key: str) -> Any:
        if key in {"company_id", "conversation_id", "conversation", "query", "intent", "language", "recent_messages", "retrieved_chunks", "history_text", "messages", "chunks"}:
            return getattr(self, key)
        raise KeyError(key)


def _message_limit(value: int | None) -> int:
    if value is not None:
        return max(1, min(int(value), 1000))
    try:
        return int(get_settings().conversation_context_message_limit)
    except Exception:
        return 10


def _chunk_limit(value: int | None) -> int:
    if value is not None:
        return max(1, min(int(value), 500))
    try:
        return int(get_settings().conversation_context_chunk_limit)
    except Exception:
        return 5


def build_conversation_context(
    session: Session,
    company_id: UUID,
    conversation_id: UUID | None = None,
    query: str | None = None,
    *,
    message_limit: int | None = None,
    chunk_limit: int | None = None,
    min_score: float | None = None,
    include_messages: bool = True,
) -> ConversationContext:
    """Build context for one conversation and company."""
    conversation = None
    if conversation_id is not None:
        try:
            conversation = get_conversation(session, company_id, conversation_id)
        except Exception:
            conversation = None

    recent: list[Message] = []
    if include_messages and conversation is not None and conversation_id is not None:
        limit = _message_limit(message_limit)
        try:
            all_messages = list(
                list_messages(
                    session,
                    company_id,
                    conversation_id,
                    limit=1000,
                )
            )
            recent = all_messages[-limit:]
        except Exception:
            recent = []

    effective_query = (query or "").strip()
    if not effective_query and recent:
        for message in reversed(recent):
            if (message.content or "").strip():
                effective_query = message.content.strip()
                break

    intent = intent_service.detect_intent(effective_query) if effective_query else intent_service.detect_intent("")
    language = getattr(intent, "language", "en")

    retrieved: list[Any] = []
    if effective_query:
        try:
            retrieved = list(
                knowledge_search.search_documents(
                    session,
                    company_id,
                    effective_query,
                    limit=_chunk_limit(chunk_limit),
                    min_score=min_score,
                )
            )
        except Exception:
            retrieved = []

    history_lines = []
    for message in recent:
        sender = getattr(message, "sender_type", "user")
        content = getattr(message, "content", "")
        history_lines.append(f"{sender}: {content}")
    history_text = "\n".join(history_lines)

    return ConversationContext(
        company_id=company_id,
        conversation_id=conversation_id,
        conversation=conversation,
        query=effective_query,
        intent=intent,
        language=language,
        recent_messages=recent,
        retrieved_chunks=retrieved,
        history_text=history_text,
    )


# Compatibility aliases.
build_context = build_conversation_context
get_conversation_context = build_conversation_context
create_context = build_conversation_context
context_for_conversation = build_conversation_context
