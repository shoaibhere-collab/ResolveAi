"""User request and response schemas."""

from enum import StrEnum
from typing import Annotated
from uuid import UUID

from pydantic import Field, StringConstraints

from app.schemas.common import Email, Name, ORMModel, TimestampedRead

HashedPassword = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)
]


class UserRole(StrEnum):
    """Roles allowed by the users table check constraint."""

    OWNER = "owner"
    ADMIN = "admin"
    AGENT = "agent"
    VIEWER = "viewer"


class UserCreate(ORMModel):
    """Payload to create a user inside a company.

    The company comes from the service call, never from this payload. The
    password is already hashed; authentication is not implemented yet.
    """

    email: Email
    full_name: Name
    hashed_password: HashedPassword
    role: UserRole = UserRole.AGENT
    is_active: bool = True


class UserUpdate(ORMModel):
    """Payload to change a user. Omitted fields stay unchanged."""

    email: Email | None = None
    full_name: Name | None = None
    hashed_password: HashedPassword | None = None
    role: UserRole | None = None
    is_active: bool | None = None


class UserRead(TimestampedRead):
    """A stored user. The password hash is never returned."""

    company_id: UUID
    email: str
    full_name: str
    role: UserRole
    is_active: bool
    must_change_password: bool = False
