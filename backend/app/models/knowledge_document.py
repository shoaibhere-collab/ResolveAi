"""Knowledge document model: tenant-owned content for AI answers.

An uploaded document keeps its file on disk and only metadata in the database.
Its text is split into small chunks, which are stored for a future retrieval
step. Text pasted through the internal create path can still use ``content``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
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

if TYPE_CHECKING:
    from app.models.company import Company
    from app.models.knowledge_chunk import KnowledgeChunk

DOCUMENT_STATUSES = ("pending", "indexed", "failed")


class KnowledgeDocument(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A document that belongs to exactly one company."""

    __tablename__ = "knowledge_documents"

    company_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    # Inline text is optional. An uploaded file stores its text in chunks and
    # keeps this column empty, so the database never holds a large blob.
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="pending"
    )
    original_filename: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    content_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    file_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Relative path inside the configured storage directory.
    storage_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    chunk_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    company: Mapped[Company] = relationship(back_populates="knowledge_documents")
    chunks: Mapped[list[KnowledgeChunk]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="KnowledgeChunk.position",
    )

    __table_args__ = (
        UniqueConstraint(
            "company_id", "title", name="uq_knowledge_documents_company_id_title"
        ),
        # Target of the composite foreign key on knowledge_chunks. It makes a
        # chunk from another tenant impossible to store.
        UniqueConstraint(
            "id", "company_id", name="uq_knowledge_documents_id_company_id"
        ),
        CheckConstraint(
            "status in ('pending', 'indexed', 'failed')", name="status_valid"
        ),
        CheckConstraint("length(trim(title)) > 0", name="title_not_blank"),
        CheckConstraint("chunk_count >= 0", name="chunk_count_not_negative"),
        Index("ix_knowledge_documents_company_id", "company_id"),
        Index(
            "ix_knowledge_documents_company_id_status", "company_id", "status"
        ),
    )
