"""Baseline revision.

Creates no tables: application models do not exist yet. Applying it establishes
Alembic's ``alembic_version`` table so future revisions have a parent to build
on.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-11
"""

from collections.abc import Sequence

# Revision identifiers, used by Alembic.
revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """No schema changes yet."""


def downgrade() -> None:
    """No schema changes yet."""
