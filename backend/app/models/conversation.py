"""Conversation model: a support thread owned by one company."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.company import Company
    from app.models.message import Message
    from app.models.ticket import Ticket
    from app.models.user import User

CONVERSATION_STATUSES = ("open", "pending", "closed")


class Conversation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A support conversation between a customer and the tenant's team."""

    __tablename__ = "conversations"

    company_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    assigned_to_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="open"
    )

    company: Mapped[Company] = relationship(back_populates="conversations")
    user: Mapped[User] = relationship(
        back_populates="conversations",
        foreign_keys="[Conversation.user_id, Conversation.company_id]",
        overlaps="company,assigned_to",
    )
    assigned_to: Mapped[User | None] = relationship(
        back_populates="conversations_assigned",
        foreign_keys="[Conversation.assigned_to_user_id, Conversation.company_id]",
        overlaps="company,user",
    )
    messages: Mapped[list[Message]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    tickets: Mapped[list[Ticket]] = relationship(
        back_populates="conversation",
        viewonly=True,
        primaryjoin=(
            "and_(Conversation.id == Ticket.conversation_id, "
            "Conversation.company_id == Ticket.company_id)"
        ),
    )

    __table_args__ = (
        # The user must belong to the same company as the conversation.
        ForeignKeyConstraint(
            ["user_id", "company_id"],
            ["users.id", "users.company_id"],
            name="fk_conversations_user_id_users",
            ondelete="CASCADE",
        ),
        # An assigned agent, when present, must belong to the same company.
        ForeignKeyConstraint(
            ["assigned_to_user_id", "company_id"],
            ["users.id", "users.company_id"],
            name="fk_conversations_assigned_to_user_id_users",
        ),
        UniqueConstraint("id", "company_id", name="uq_conversations_id_company_id"),
        CheckConstraint(
            "status in ('open', 'pending', 'closed')", name="status_valid"
        ),
        CheckConstraint("length(trim(title)) > 0", name="title_not_blank"),
        Index("ix_conversations_company_id_created_at", "company_id", "created_at"),
        Index("ix_conversations_user_id", "user_id"),
        Index("ix_conversations_assigned_to_user_id", "assigned_to_user_id"),
    )
