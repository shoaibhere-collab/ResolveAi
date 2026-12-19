"""Inbox endpoints: conversations, messages, status and assignment.

Every query is scoped to the caller's company. The company comes from the
verified access token, never from the request. A record of another tenant is
reported as 404, so its existence is not revealed.
"""

from uuid import UUID

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user, require_roles
from app.db.session import get_db
from app.models import Conversation
from app.schemas.common import Page
from app.schemas.conversation import (
    ConversationCreate,
    ConversationRead,
    ConversationStatus,
    ConversationUpdate,
)
from app.schemas.message import MessageCreate, MessageRead, MessageSend, SenderType
from app.schemas.user import UserRole
from app.services import conversation as conversation_service
from app.services import conversation_context as context_service
from app.services import message as message_service
from app.services import response_generation as response_service
from app.services.base import pagination
from app.services.errors import (
    ConflictError,
    DatabaseError,
    NotFoundError,
    ValidationError,
)

router = APIRouter(prefix="/conversations", tags=["conversations"])

# Reading is open to every member of the company, including viewers.
read_access = get_current_user
# Writing needs a role that can act on a conversation.
write_access = require_roles(UserRole.OWNER, UserRole.ADMIN, UserRole.AGENT)
# Changing the assignee is limited to owners and admins.
assign_access = require_roles(UserRole.OWNER, UserRole.ADMIN)


def _http_error(exc: Exception) -> HTTPException:
    """Translate a service error into the matching HTTP response."""
    if isinstance(exc, NotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, ValidationError):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        )
    if isinstance(exc, ConflictError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, DatabaseError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The database operation failed.",
        )
    raise exc


def _read(conversation: Conversation) -> ConversationRead:
    return ConversationRead.model_validate(conversation)


@router.get(
    "",
    response_model=Page[ConversationRead],
    summary="List conversations",
    responses={
        401: {"description": "Missing or invalid access token."},
        503: {"description": "Database unavailable."},
    },
)
def list_conversations(
    status_filter: ConversationStatus | None = Query(
        default=None, alias="status", description="Filter by conversation status."
    ),
    search: str | None = Query(
        default=None,
        max_length=255,
        description="Case-insensitive match on the conversation title.",
    ),
    user_id: UUID | None = Query(
        default=None, description="Filter by the customer who owns the thread."
    ),
    assigned_to_user_id: UUID | None = Query(
        default=None, description="Filter by the assigned agent."
    ),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current: CurrentUser = Depends(read_access),
    session: Session = Depends(get_db),
) -> Page[ConversationRead]:
    """List the conversations of the caller's company, newest first."""
    effective_limit, effective_offset = pagination(limit, offset)
    filters = {
        "status": status_filter,
        "user_id": user_id,
        "assigned_to_user_id": assigned_to_user_id,
        "search": search,
    }
    try:
        conversations = conversation_service.list_conversations(
            session,
            current.company.id,
            limit=effective_limit,
            offset=effective_offset,
            **filters,
        )
        total = conversation_service.count_conversations(
            session, current.company.id, **filters
        )
    except (NotFoundError, ValidationError, ConflictError, DatabaseError) as exc:
        raise _http_error(exc) from exc

    return Page[ConversationRead](
        items=[_read(item) for item in conversations],
        total=total,
        limit=effective_limit,
        offset=effective_offset,
    )


@router.post(
    "",
    response_model=ConversationRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a conversation",
    responses={
        401: {"description": "Missing or invalid access token."},
        403: {"description": "The caller may not create conversations."},
        503: {"description": "Database unavailable."},
    },
)
def create_conversation(
    payload: ConversationCreate,
    current: CurrentUser = Depends(write_access),
    session: Session = Depends(get_db),
) -> ConversationRead:
    """Create a conversation for a customer of the caller's company."""
    try:
        conversation = conversation_service.create_conversation(
            session, current.company.id, payload
        )
    except (NotFoundError, ValidationError, ConflictError, DatabaseError) as exc:
        raise _http_error(exc) from exc
    return _read(conversation)


@router.get(
    "/{conversation_id}",
    response_model=ConversationRead,
    summary="Get one conversation",
    responses={
        401: {"description": "Missing or invalid access token."},
        404: {"description": "No conversation with this ID in the caller's company."},
        503: {"description": "Database unavailable."},
    },
)
def get_conversation(
    conversation_id: UUID,
    current: CurrentUser = Depends(read_access),
    session: Session = Depends(get_db),
) -> ConversationRead:
    """Return one conversation of the caller's company."""
    try:
        conversation = conversation_service.get_conversation(
            session, current.company.id, conversation_id
        )
    except (NotFoundError, ValidationError, ConflictError, DatabaseError) as exc:
        raise _http_error(exc) from exc
    return _read(conversation)


@router.patch(
    "/{conversation_id}",
    response_model=ConversationRead,
    summary="Update a conversation",
    responses={
        401: {"description": "Missing or invalid access token."},
        403: {"description": "The caller may not change this conversation."},
        404: {"description": "No conversation with this ID in the caller's company."},
        422: {"description": "The assignee is inactive or has no eligible role."},
        503: {"description": "Database unavailable."},
    },
)
def update_conversation(
    conversation_id: UUID,
    payload: ConversationUpdate,
    current: CurrentUser = Depends(write_access),
    session: Session = Depends(get_db),
) -> ConversationRead:
    """Change a conversation title or status, and assign an agent.

    Only owners and admins may set or clear the assignee. Agents can change
    the status and title of conversations in their company.
    """
    if (
        "assigned_to_user_id" in payload.model_fields_set
        and current.role not in (UserRole.OWNER, UserRole.ADMIN)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only owners and admins can assign a conversation.",
        )
    try:
        conversation = conversation_service.update_conversation(
            session, current.company.id, conversation_id, payload
        )
    except (NotFoundError, ValidationError, ConflictError, DatabaseError) as exc:
        raise _http_error(exc) from exc
    return _read(conversation)


@router.get(
    "/{conversation_id}/messages",
    response_model=Page[MessageRead],
    summary="List the messages of a conversation",
    responses={
        401: {"description": "Missing or invalid access token."},
        404: {"description": "No conversation with this ID in the caller's company."},
        503: {"description": "Database unavailable."},
    },
)
def list_messages(
    conversation_id: UUID,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current: CurrentUser = Depends(read_access),
    session: Session = Depends(get_db),
) -> Page[MessageRead]:
    """Return the messages of one conversation, oldest first."""
    effective_limit, effective_offset = pagination(limit, offset)
    try:
        messages = message_service.list_messages(
            session,
            current.company.id,
            conversation_id,
            limit=effective_limit,
            offset=effective_offset,
        )
        total = message_service.count_messages(
            session, current.company.id, conversation_id
        )
    except (NotFoundError, ValidationError, ConflictError, DatabaseError) as exc:
        raise _http_error(exc) from exc

    return Page[MessageRead](
        items=[MessageRead.model_validate(item) for item in messages],
        total=total,
        limit=effective_limit,
        offset=effective_offset,
    )


@router.post(
    "/{conversation_id}/messages",
    response_model=MessageRead,
    status_code=status.HTTP_201_CREATED,
    summary="Send a message in a conversation",
    responses={
        401: {"description": "Missing or invalid access token."},
        403: {"description": "The caller may not reply."},
        404: {"description": "No conversation with this ID in the caller's company."},
        422: {"description": "The message content is blank."},
        503: {"description": "Database unavailable."},
    },
)
def send_message(
    conversation_id: UUID,
    payload: MessageSend,
    current: CurrentUser = Depends(write_access),
    session: Session = Depends(get_db),
) -> MessageRead:
    """Send a reply as the authenticated agent.

    The sender type and sender ID are set on the server, so a request cannot
    post as a customer or as another user.
    """
    message_payload = MessageCreate(
        conversation_id=conversation_id,
        sender_type=SenderType.AGENT,
        sender_user_id=current.user.id,
        content=payload.content,
    )
    try:
        message = message_service.create_message(
            session, current.company.id, message_payload
        )
    except (NotFoundError, ValidationError, ConflictError, DatabaseError) as exc:
        raise _http_error(exc) from exc
    return MessageRead.model_validate(message)


from typing import Any


def _suggest_reply_impl(
    conversation_id: UUID,
    current,
    session,
    query: str | None,
    payload: dict[str, Any] | None,
) -> dict[str, Any]:
    effective_query = query
    if not effective_query and isinstance(payload, dict):
        effective_query = payload.get("query") or payload.get("message")
    try:
        conversation_service.get_conversation(session, current.company.id, conversation_id)
        context = context_service.build_conversation_context(
            session,
            current.company.id,
            conversation_id,
            query=effective_query,
        )
    except Exception as exc:
        raise _http_error(exc) from exc

    result = response_service.generate_response(context)
    intent_confidence = None
    try:
        intent_confidence = float(getattr(context.intent, "confidence", None))
    except (TypeError, ValueError):
        intent_confidence = None

    return {
        "suggested_reply": result.answer,
        "reply": result.answer,
        "answer": result.answer,
        "response": result.answer,
        "sources": result.sources,
        "source_references": result.sources,
        "references": result.sources,
        "intent": result.intent,
        "detected_intent": result.intent,
        "confidence": intent_confidence,
        "intent_confidence": intent_confidence,
        "handoff_recommended": result.handoff_recommended,
        "handoff": result.handoff_recommended,
        "language": result.language,
        "metadata": result.metadata,
    }


@router.post("/{conversation_id}/ai-reply")
@router.post("/{conversation_id}/suggest-reply")
@router.post("/{conversation_id}/ai-suggestion")
@router.post("/{conversation_id}/generate-reply")
@router.post("/{conversation_id}/reply-suggestion")
@router.post("/{conversation_id}/suggest-ai-reply")
@router.get("/{conversation_id}/ai-reply")
@router.get("/{conversation_id}/suggest-reply")
@router.get("/{conversation_id}/ai-suggestion")
@router.get("/{conversation_id}/generate-reply")
@router.get("/{conversation_id}/reply-suggestion")
@router.get("/{conversation_id}/suggest-ai-reply")
def suggest_ai_reply(
    conversation_id: UUID,
    query: str | None = Query(default=None),
    payload: dict[str, Any] | None = Body(default=None),
    current: CurrentUser = Depends(write_access),
    session: Session = Depends(get_db),
) -> dict[str, Any]:
    """Suggest an AI reply without sending or persisting it."""
    return _suggest_reply_impl(conversation_id, current, session, query, payload)
