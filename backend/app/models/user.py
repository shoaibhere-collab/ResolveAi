"""User model: a person who logs in for a single company."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.company import Company
    from app.models.conversation import Conversation
    from app.models.message import Message
    from app.models.ticket import Ticket

USER_ROLES = ("owner", "admin", "agent", "viewer")


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A member of exactly one company."""

    __tablename__ = "users"

    company_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
    )
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="agent"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=true()
    )
    must_change_password: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    token_version: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0", default=0
    )

    company: Mapped[Company] = relationship(back_populates="users")
    conversations: Mapped[list[Conversation]] = relationship(
        back_populates="user",
        foreign_keys="[Conversation.user_id, Conversation.company_id]",
        overlaps="company,assigned_to,conversations_assigned",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    conversations_assigned: Mapped[list[Conversation]] = relationship(
        back_populates="assigned_to",
        foreign_keys="[Conversation.assigned_to_user_id, Conversation.company_id]",
        overlaps="company,user,conversations",
        passive_deletes=True,
    )
    messages: Mapped[list[Message]] = relationship(
        back_populates="sender",
        foreign_keys="[Message.sender_user_id, Message.company_id]",
        overlaps="company,conversation,messages",
        passive_deletes=True,
    )
    tickets_created: Mapped[list[Ticket]] = relationship(
        back_populates="created_by",
        foreign_keys="[Ticket.created_by_user_id, Ticket.company_id]",
        overlaps="conversation,company,created_by,assigned_to",
        passive_deletes=True,
    )
    tickets_assigned: Mapped[list[Ticket]] = relationship(
        back_populates="assigned_to",
        foreign_keys="[Ticket.assigned_to_user_id, Ticket.company_id]",
        overlaps="assigned_to,company,conversation,created_by,tickets_created",
        passive_deletes=True,
    )

    __table_args__ = (
        # Emails are unique inside a tenant, not globally.
        UniqueConstraint("company_id", "email", name="uq_users_company_id_email"),
        # Target for composite foreign keys from tenant-owned child tables.
        UniqueConstraint("id", "company_id", name="uq_users_id_company_id"),
        CheckConstraint(
            "role in ('owner', 'admin', 'agent', 'viewer')", name="role_valid"
        ),
        CheckConstraint("length(trim(email)) > 0", name="email_not_blank"),
        Index("ix_users_company_id", "company_id"),
    )
