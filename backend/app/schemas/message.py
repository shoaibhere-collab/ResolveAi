"""Message request and response schemas."""

from enum import StrEnum
from uuid import UUID

from pydantic import Field

from app.schemas.common import Body, ORMModel, TimestampedRead


class SenderType(StrEnum):
    """Sender kinds allowed by the messages table check constraint."""

    USER = "user"
    AGENT = "agent"
    SYSTEM = "system"


class MessageCreate(ORMModel):
    """Payload to create a message in a conversation of the same company."""

    conversation_id: UUID = Field(description="Conversation that holds the message.")
    sender_type: SenderType
    sender_user_id: UUID | None = Field(
        default=None,
        description="User who sent it, when the sender is a person.",
    )
    content: Body


class MessageSend(ORMModel):
    """Payload for an agent to reply in a conversation.

    The sender is taken from the verified token, never from the request.
    """

    content: Body


class MessageUpdate(ORMModel):
    """Payload to edit a message body."""

    content: Body | None = None


class MessageRead(TimestampedRead):
    """A stored message."""

    company_id: UUID
    conversation_id: UUID
    sender_type: SenderType
    sender_user_id: UUID | None
    content: str
