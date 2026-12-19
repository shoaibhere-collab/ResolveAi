"""Shared schema building blocks.

Every request schema strips surrounding whitespace and rejects blank text, so
invalid values fail validation before they reach the database. Response schemas
read attributes from ORM objects.
"""

from datetime import datetime
from typing import Annotated, Generic, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints

# A trimmed string that must contain at least one visible character.
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Body = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        min_length=3,
        max_length=320,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    ),
]
Slug = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=120,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
    ),
]


class ORMModel(BaseModel):
    """Base for schemas that can be built from ORM instances."""

    model_config = ConfigDict(from_attributes=True)


class TimestampedRead(ORMModel):
    """Common columns every stored record returns."""

    id: UUID
    created_at: datetime
    updated_at: datetime


ItemT = TypeVar("ItemT")


class Page(BaseModel, Generic[ItemT]):
    """One slice of a larger collection.

    ``total`` is the count of matching rows in the caller's company, so a
    client can page without guessing. ``limit`` and ``offset`` echo the
    effective request, after clamping.
    """

    items: list[ItemT]
    total: int
    limit: int
    offset: int
