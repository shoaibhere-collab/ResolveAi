"""add conversation assignee

Revision ID: 6f1a2b3c4d5e
Revises: ca71662a7224
Create Date: 2026-12-13 10:00:00.000000
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


# Revision identifiers, used by Alembic.
revision: str = "6f1a2b3c4d5e"
down_revision: str | None = "ca71662a7224"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "conversations",
        sa.Column("assigned_to_user_id", sa.Uuid(), nullable=True),
    )
    op.create_foreign_key(
        "fk_conversations_assigned_to_user_id_users",
        "conversations",
        "users",
        ["assigned_to_user_id", "company_id"],
        ["id", "company_id"],
    )
    op.create_index(
        "ix_conversations_assigned_to_user_id",
        "conversations",
        ["assigned_to_user_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_conversations_assigned_to_user_id", table_name="conversations"
    )
    op.drop_constraint(
        "fk_conversations_assigned_to_user_id_users",
        "conversations",
        type_="foreignkey",
    )
    op.drop_column("conversations", "assigned_to_user_id")
