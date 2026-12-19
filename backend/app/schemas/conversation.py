"""Conversation request and response schemas."""

from enum import StrEnum
from uuid import UUID

from pydantic import Field

from app.schemas.common import Name, ORMModel, TimestampedRead


class ConversationStatus(StrEnum):
    """Statuses allowed by the conversations table check constraint."""

    OPEN = "open"
    PENDING = "pending"
    CLOSED = "closed"


class ConversationCreate(ORMModel):
    """Payload to create a conversation for one user in the same company."""

    user_id: UUID = Field(description="Owner of the conversation.")
    title: Name = Field(description="Short conversation title.")
    status: ConversationStatus = ConversationStatus.OPEN


class ConversationUpdate(ORMModel):
    """Payload to change a conversation. Omitted fields stay unchanged."""

    user_id: UUID | None = None
    assigned_to_user_id: UUID | None = Field(
        default=None,
        description="Agent who owns the conversation. Null unassigns.",
    )
    title: Name | None = None
    status: ConversationStatus | None = None


class ConversationRead(TimestampedRead):
    """A stored conversation."""

    company_id: UUID
    user_id: UUID
    assigned_to_user_id: UUID | None
    title: str
    status: ConversationStatus
