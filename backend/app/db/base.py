"""Declarative base for all ORM models.

Models are not defined yet. Alembic reads ``Base.metadata`` from here, so a
model module only needs to be imported before autogenerate runs.
"""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

# An explicit naming convention keeps constraint names stable across databases
# and makes Alembic-generated migrations predictable.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Base class every ORM model inherits from."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
