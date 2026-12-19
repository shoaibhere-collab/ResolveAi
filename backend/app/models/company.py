"""Company (tenant) model.

Every other tenant-owned row carries a ``company_id`` that either references
``companies.id`` directly or is part of a composite foreign key that includes
the owning row's ``company_id``. That makes a cross-tenant link impossible to
store, even if application code has a bug.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, Index, String, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.conversation import Conversation
    from app.models.knowledge_document import KnowledgeDocument
    from app.models.ticket import Ticket
    from app.models.user import User


class Company(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A customer organization. The tenant boundary for all data."""

    __tablename__ = "companies"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=true()
    )

    # Rows are removed by the database's ON DELETE CASCADE, in one statement,
    # so child foreign keys are never left dangling mid-delete.
    users: Mapped[list[User]] = relationship(
        back_populates="company",
        passive_deletes="all",
    )
    conversations: Mapped[list[Conversation]] = relationship(
        back_populates="company",
        viewonly=True,
        primaryjoin="Company.id == Conversation.company_id",
    )
    knowledge_documents: Mapped[list[KnowledgeDocument]] = relationship(
        back_populates="company",
        passive_deletes="all",
    )
    tickets: Mapped[list[Ticket]] = relationship(
        back_populates="company",
        viewonly=True,
        primaryjoin="Company.id == Ticket.company_id",
    )

    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0", name="name_not_blank"),
        CheckConstraint("length(trim(slug)) > 0", name="slug_not_blank"),
        Index("ix_companies_is_active", "is_active"),
    )
