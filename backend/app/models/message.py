"""Message model: one entry in a conversation."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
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
    from app.models.conversation import Conversation
    from app.models.user import User

SENDER_TYPES = ("user", "agent", "system")


class Message(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A single message inside one conversation and one company."""

    __tablename__ = "messages"

    company_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    conversation_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    sender_type: Mapped[str] = mapped_column(String(20), nullable=False)
    sender_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)

    conversation: Mapped[Conversation] = relationship(back_populates="messages")
    sender: Mapped[User | None] = relationship(
        back_populates="messages",
        foreign_keys="[Message.sender_user_id, Message.company_id]",
        overlaps="company,conversation,messages",
    )

    __table_args__ = (
        # A message can only join a conversation of the same company.
        ForeignKeyConstraint(
            ["conversation_id", "company_id"],
            ["conversations.id", "conversations.company_id"],
            name="fk_messages_conversation_id_conversations",
            ondelete="CASCADE",
        ),
        # A sender, when present, must belong to the same company.
        ForeignKeyConstraint(
            ["sender_user_id", "company_id"],
            ["users.id", "users.company_id"],
            name="fk_messages_sender_user_id_users",
        ),
        CheckConstraint(
            "sender_type in ('user', 'agent', 'system')", name="sender_type_valid"
        ),
        CheckConstraint("length(trim(content)) > 0", name="content_not_blank"),
        Index("ix_messages_conversation_id_created_at", "conversation_id", "created_at"),
        Index("ix_messages_company_id", "company_id"),
        Index("ix_messages_sender_user_id", "sender_user_id"),
    )
