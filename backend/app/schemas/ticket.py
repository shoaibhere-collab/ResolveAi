"""Ticket request and response schemas."""

from enum import StrEnum
from uuid import UUID

from pydantic import Field

from app.schemas.common import Body, Name, ORMModel, TimestampedRead


class TicketStatus(StrEnum):
    """Statuses allowed by the tickets table check constraint."""

    OPEN = "open"
    PENDING = "pending"
    RESOLVED = "resolved"
    CLOSED = "closed"


class TicketPriority(StrEnum):
    """Priorities allowed by the tickets table check constraint."""

    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class TicketCreate(ORMModel):
    """Payload to create a ticket for one company."""

    conversation_id: UUID | None = None
    created_by_user_id: UUID | None = None
    assigned_to_user_id: UUID | None = None
    subject: Name
    description: Body
    status: TicketStatus = TicketStatus.OPEN
    priority: TicketPriority = TicketPriority.NORMAL


class TicketUpdate(ORMModel):
    """Payload to change a ticket. Omitted fields stay unchanged."""

    conversation_id: UUID | None = None
    assigned_to_user_id: UUID | None = None
    subject: Name | None = None
    description: Body | None = None
    status: TicketStatus | None = None
    priority: TicketPriority | None = None
    expected_priority: TicketPriority | None = None
    base_priority: TicketPriority | None = None
    current_priority: TicketPriority | None = None
    ticket_priority: TicketPriority | None = None
    classified_priority: TicketPriority | None = None
    from_priority: TicketPriority | None = None
    source_priority: TicketPriority | None = None
    original_priority: TicketPriority | None = None


class TicketRead(TimestampedRead):
    """A stored ticket."""

    company_id: UUID
    conversation_id: UUID | None
    created_by_user_id: UUID | None
    assigned_to_user_id: UUID | None
    subject: str
    description: str
    status: TicketStatus
    priority: TicketPriority
