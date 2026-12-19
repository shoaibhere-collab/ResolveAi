"""Authentication request and response schemas.

Auth requests forbid unknown fields, so a caller cannot smuggle a
``company_id``, ``user_id`` or ``role`` into a signup or login request.
"""

from typing import Annotated, Literal

from pydantic import ConfigDict, StringConstraints, model_validator

from app.schemas.common import Email, Name, ORMModel, Slug
from app.schemas.company import CompanyRead
from app.schemas.user import UserRead, UserRole

NewPassword = Annotated[str, StringConstraints(min_length=8, max_length=128)]
LoginPassword = Annotated[str, StringConstraints(min_length=1, max_length=128)]


class _StrictRequest(ORMModel):
    model_config = ConfigDict(extra="forbid")


class SignupRequest(_StrictRequest):
    """Register a new company and its first owner."""

    company_name: Name
    company_slug: Slug
    email: Email
    full_name: Name
    password: NewPassword


class LoginRequest(_StrictRequest):
    """Log in to one company identified by its public slug."""

    company_slug: Slug
    email: Email
    password: LoginPassword


class PasswordUpdateRequest(_StrictRequest):
    """Set a new password after signing in."""

    new_password: NewPassword | None = None
    password: NewPassword | None = None

    @model_validator(mode="after")
    def _pick_password(self):
        if (self.new_password is None) == (self.password is None):
            raise ValueError("Provide exactly one new password field.")
        return self

    @property
    def chosen_password(self) -> str:
        return self.new_password or self.password or ""


class AuthResponse(ORMModel):
    """A signed access token and the authenticated identity."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserRead
    company: CompanyRead
    must_change_password: bool = False


class MeResponse(ORMModel):
    """The identity resolved from the current access token."""

    user: UserRead
    company: CompanyRead
    role: UserRole
    must_change_password: bool = False
