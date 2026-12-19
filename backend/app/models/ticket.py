"""Ticket model: an issue tracked for one company."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.company import Company
    from app.models.conversation import Conversation
    from app.models.user import User

TICKET_STATUSES = ("open", "pending", "resolved", "closed")
TICKET_PRIORITIES = ("low", "normal", "high", "urgent")


class Ticket(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A support ticket scoped to one company."""

    __tablename__ = "tickets"

    company_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
    )
    conversation_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    assigned_to_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="open"
    )
    priority: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="normal"
    )

    company: Mapped[Company] = relationship(back_populates="tickets")
    conversation: Mapped[Conversation | None] = relationship(
        back_populates="tickets",
        foreign_keys="[Ticket.conversation_id, Ticket.company_id]",
        overlaps="company",
    )
    created_by: Mapped[User | None] = relationship(
        back_populates="tickets_created",
        foreign_keys="[Ticket.created_by_user_id, Ticket.company_id]",
        overlaps="assigned_to,company,conversation",
    )
    assigned_to: Mapped[User | None] = relationship(
        back_populates="tickets_assigned",
        foreign_keys="[Ticket.assigned_to_user_id, Ticket.company_id]",
        overlaps="company,conversation,created_by",
    )

    __table_args__ = (
        # Linked conversation, when present, must belong to the same company.
        ForeignKeyConstraint(
            ["conversation_id", "company_id"],
            ["conversations.id", "conversations.company_id"],
            name="fk_tickets_conversation_id_conversations",
        ),
        # Creator and assignee, when present, must belong to the same company.
        ForeignKeyConstraint(
            ["created_by_user_id", "company_id"],
            ["users.id", "users.company_id"],
            name="fk_tickets_created_by_user_id_users",
        ),
        ForeignKeyConstraint(
            ["assigned_to_user_id", "company_id"],
            ["users.id", "users.company_id"],
            name="fk_tickets_assigned_to_user_id_users",
        ),
        CheckConstraint(
            "status in ('open', 'pending', 'resolved', 'closed')",
            name="status_valid",
        ),
        CheckConstraint(
            "priority in ('low', 'normal', 'high', 'urgent')",
            name="priority_valid",
        ),
        CheckConstraint("length(trim(subject)) > 0", name="subject_not_blank"),
        Index("ix_tickets_company_id_created_at", "company_id", "created_at"),
        Index("ix_tickets_company_id_status", "company_id", "status"),
        Index("ix_tickets_assigned_to_user_id", "assigned_to_user_id"),
    )
