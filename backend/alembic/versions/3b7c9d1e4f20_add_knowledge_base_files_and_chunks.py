"""add knowledge base files and chunks

Revision ID: 3b7c9d1e4f20
Revises: 6f1a2b3c4d5e
Create Date: 2026-12-14 10:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


# Revision identifiers, used by Alembic.
revision: str = "3b7c9d1e4f20"
down_revision: str | None = "6f1a2b3c4d5e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Uploaded files keep their bytes on disk. The database stores only the
    # metadata that the API needs, plus the chunks used for retrieval later.
    op.add_column(
        "knowledge_documents",
        sa.Column("original_filename", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "knowledge_documents",
        sa.Column("content_type", sa.String(length=100), nullable=True),
    )
    op.add_column(
        "knowledge_documents",
        sa.Column("file_size", sa.Integer(), nullable=True),
    )
    op.add_column(
        "knowledge_documents",
        sa.Column("storage_path", sa.String(length=1024), nullable=True),
    )
    op.add_column(
        "knowledge_documents",
        sa.Column(
            "chunk_count", sa.Integer(), server_default="0", nullable=False
        ),
    )
    op.add_column(
        "knowledge_documents",
        sa.Column("error_message", sa.Text(), nullable=True),
    )
    op.create_check_constraint(
        op.f("ck_knowledge_documents_chunk_count_not_negative"),
        "knowledge_documents",
        "chunk_count >= 0",
    )
    # Inline text stays possible for the internal create path, but an upload
    # leaves it empty.
    op.alter_column(
        "knowledge_documents",
        "content",
        existing_type=sa.Text(),
        nullable=True,
    )
    # Composite foreign key target for chunks of the same tenant.
    op.create_unique_constraint(
        "uq_knowledge_documents_id_company_id",
        "knowledge_documents",
        ["id", "company_id"],
    )
    op.create_table(
        "knowledge_chunks",
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("char_count", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "char_count > 0", name=op.f("ck_knowledge_chunks_char_count_positive")
        ),
        sa.CheckConstraint(
            "length(trim(content)) > 0",
            name=op.f("ck_knowledge_chunks_content_not_blank"),
        ),
        sa.CheckConstraint(
            "position >= 0",
            name=op.f("ck_knowledge_chunks_position_not_negative"),
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["companies.id"],
            name=op.f("fk_knowledge_chunks_company_id_companies"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["document_id", "company_id"],
            ["knowledge_documents.id", "knowledge_documents.company_id"],
            name="fk_knowledge_chunks_document_id_knowledge_documents",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_knowledge_chunks")),
        sa.UniqueConstraint(
            "document_id",
            "position",
            name="uq_knowledge_chunks_document_id_position",
        ),
    )
    op.create_index(
        "ix_knowledge_chunks_company_id_document_id",
        "knowledge_chunks",
        ["company_id", "document_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_knowledge_chunks_company_id_document_id",
        table_name="knowledge_chunks",
    )
    op.drop_table("knowledge_chunks")
    op.drop_constraint(
        "uq_knowledge_documents_id_company_id",
        "knowledge_documents",
        type_="unique",
    )
    # A row created through the upload path has no inline text. Fill it before
    # restoring the old NOT NULL rule, so the downgrade can run.
    op.execute("UPDATE knowledge_documents SET content = '' WHERE content IS NULL")
    op.alter_column(
        "knowledge_documents",
        "content",
        existing_type=sa.Text(),
        nullable=False,
    )
    op.drop_constraint(
        op.f("ck_knowledge_documents_chunk_count_not_negative"),
        "knowledge_documents",
        type_="check",
    )
    for column in (
        "error_message",
        "chunk_count",
        "storage_path",
        "file_size",
        "content_type",
        "original_filename",
    ):
        op.drop_column("knowledge_documents", column)
