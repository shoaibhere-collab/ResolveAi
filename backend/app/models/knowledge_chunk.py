"""Knowledge chunk model: a reusable text piece of one document.

Chunks belong to the same company as their document. The composite foreign key
enforces that rule in the database, not only in application code.
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from pgvector.sqlalchemy import Vector

if TYPE_CHECKING:
    from app.models.knowledge_document import KnowledgeDocument


class KnowledgeChunk(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One ordered piece of extracted document text."""

    __tablename__ = "knowledge_chunks"

    company_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
    )
    document_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    char_count: Mapped[int] = mapped_column(Integer, nullable=False)

    # Optional 384-dimensional embedding of ``content``. Nullable: embeddings
    # are generated later, not during chunk creation.
    embedding: Mapped[list[float] | None] = mapped_column(
        Vector(384), nullable=True
    )
    embedding_model: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    content_hash: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )

    document: Mapped[KnowledgeDocument] = relationship(back_populates="chunks")

    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id", "company_id"],
            [
                "knowledge_documents.id",
                "knowledge_documents.company_id",
            ],
            name="fk_knowledge_chunks_document_id_knowledge_documents",
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "document_id", "position", name="uq_knowledge_chunks_document_id_position"
        ),
        CheckConstraint("position >= 0", name="position_not_negative"),
        CheckConstraint("length(trim(content)) > 0", name="content_not_blank"),
        CheckConstraint("char_count > 0", name="char_count_positive"),
        Index(
            "ix_knowledge_chunks_company_id_document_id",
            "company_id",
            "document_id",
        ),
    )
