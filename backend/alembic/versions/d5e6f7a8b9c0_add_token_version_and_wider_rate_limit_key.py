"""Add token version and widen login rate-limit keys.

Revision ID: d5e6f7a8b9c0
Revises: c3d4e5f6a7b8
"""

from alembic import op
import sqlalchemy as sa

revision = "d5e6f7a8b9c0"
down_revision = "c3d4e5f6a7b8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "token_version",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.alter_column(
        "login_rate_limits",
        "key",
        type_=sa.String(length=600),
        existing_type=sa.String(length=400),
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "login_rate_limits",
        "key",
        type_=sa.String(length=400),
        existing_type=sa.String(length=600),
        existing_nullable=False,
    )
    op.drop_column("users", "token_version")
